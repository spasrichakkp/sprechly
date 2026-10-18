"""Ending a practice round: the learner's last sentence is finished and saved before the call closes.

The browser sends ``{"type": "finish"}`` and keeps streaming silence. The open learner turn then
ends as soon as speech recognition is final (without the usual pause), its transcript is saved
and sent as ``user_speech_stop``, Mira does not answer it, and ``round_finished`` tells the
browser that it may close the socket and evaluate.
"""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from pipecat.frames.frames import Frame, LLMContextFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.turns.user_stop.speech_timeout_user_turn_stop_strategy import (
    SpeechTimeoutUserTurnStopStrategy,
)

from app.services.live.pipecat import diagnostics

# With no turn open yet, words may still be on their way: VAD notices the silence after
# 0.6 s, then Deepgram finalizes and the turn starts and ends at once.
FINISH_GRACE_SECS = 1.2
# Upper bound for a turn that never ends (speech recognition stalled).
FINISH_TIMEOUT_SECS = 8.0

SendEvent = Callable[[dict[str, Any]], Awaitable[None]]


class MiraTurnStopStrategy(SpeechTimeoutUserTurnStopStrategy):
    """Pause-based turn end that can skip the pause when the learner ends the round."""

    async def end_turn_without_pause(self) -> None:
        # Pipecat has no public switch for this: a zero pause still waits for the final
        # transcript (and for VAD to hear silence), just not for the learner to go on.
        self._user_speech_timeout = 0.0
        if self._user_speech_timeout_task:
            await self._restart_user_speech_timer()


class RoundEnd(FrameProcessor):
    """Sits before the LLM: holds Mira's reply once the round is ending, reports when it ended."""

    def __init__(
        self,
        session_id: str,
        send_event: SendEvent,
        stop_strategy: MiraTurnStopStrategy | None,
        current_turn_id: Callable[[], int],
    ) -> None:
        super().__init__()
        self.session_id = session_id
        self.send_event = send_event
        self.stop_strategy = stop_strategy
        self.current_turn_id = current_turn_id
        self.closing = False
        self._turn_open = False
        self._turn_closed = asyncio.Event()
        self._turn_closed.set()
        self._task: asyncio.Task[None] | None = None

    def learner_turn_started(self) -> None:
        self._turn_open = True
        self._turn_closed.clear()

    def learner_turn_stopped(self) -> None:
        self._turn_open = False
        self._turn_closed.set()

    def request(self) -> None:
        """The browser asked to end the round (runs beside the pipeline, which keeps flowing)."""
        if self.closing:
            return
        self.closing = True
        self._task = asyncio.create_task(self._finish())

    def stop(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()

    async def _finish(self) -> None:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + FINISH_TIMEOUT_SECS
        if self.stop_strategy:
            await self.stop_strategy.end_turn_without_pause()
        if not self._turn_open:
            await asyncio.sleep(FINISH_GRACE_SECS)
        try:
            await asyncio.wait_for(self._turn_closed.wait(), max(0.0, deadline - loop.time()))
            complete = True
        except TimeoutError:
            complete = False
        diagnostics.log_event(
            "round_finished",
            session_id=self.session_id,
            turn_id=self.current_turn_id(),
            last_turn_complete=complete,
            level="info" if complete else "warning",
        )
        await self.send_event(
            {"type": "round_finished", "turn_id": self.current_turn_id(), "complete": complete}
        )

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        # The round is over: the last sentence is kept, but Mira does not answer it.
        if self.closing and isinstance(frame, LLMContextFrame) and direction == FrameDirection.DOWNSTREAM:
            return
        await self.push_frame(frame, direction)
