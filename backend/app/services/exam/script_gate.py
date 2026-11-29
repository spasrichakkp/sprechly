"""Pipecat stage between the learner's turns and the model that applies a telc ``ScriptRun``.

Each finished learner turn is counted once, whichever of the two places sees it first:
the turn handler of the call (which must tell the browser at once whether Mira will
answer) or the context frame on its way to the model (which gets the next step's cue).
A talk can also end without a new turn: after a silence, or when the learner presses
"Ich bin fertig". The browser learns the checklist, the current step and what to do now
through ``exam_script`` events; when the script is complete it also gets ``exam_stage``
= ``done`` and ends the round.
"""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from loguru import logger
from pipecat.frames.frames import Frame, LLMContextFrame
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from app.services.exam.script_run import Decision, ScriptRun

SendEvent = Callable[[dict[str, Any]], Awaitable[None]]


def last_user_text(context: LLMContext) -> str:
    for message in reversed(context.messages):
        if isinstance(message, dict) and message.get("role") == "user":
            content = message.get("content")
            if isinstance(content, list):
                return " ".join(str(part.get("text", "")) for part in content if isinstance(part, dict))
            return str(content or "")
    return ""


def is_instruction(text: str) -> bool:
    """The starter and the step cues are bracketed instructions, not the learner's words."""
    text = text.strip()
    return text.startswith("[") and text.endswith("]")


class ScriptGate(FrameProcessor):
    def __init__(self, run: ScriptRun, context: LLMContext, send_event: SendEvent) -> None:
        super().__init__()
        self.run = run
        self._context = context
        self._send_event = send_event
        self._decisions: dict[int, Decision] = {}
        self._handler_turns = 0  # turns seen by the call's turn handler
        self._frame_turns = 0  # turns seen as context frames
        self._speaking = False
        self._silence: asyncio.Task[None] | None = None
        self._reported = asyncio.Event()  # the browser knows about the learner's last turn

    def _decision(self, ordinal: int, text: str) -> Decision:
        """The decision for the learner's n-th turn, made by whoever asks first."""
        if ordinal not in self._decisions:
            self._decisions[ordinal] = self.run.learner_turn(text)
            self._decisions.pop(ordinal - 8, None)
        return self._decisions[ordinal]

    def learner_turn_started(self) -> None:
        self._speaking = True
        self._reported.clear()
        self.stop_timer()

    def turn_reported(self) -> None:
        self._reported.set()

    def reply_held(self, text: str) -> bool:
        """Called by the turn handler: will Mira stay silent after this turn?"""
        self._speaking = False
        if is_instruction(text) or not text.strip():
            self._wait_for_silence()
            return False
        self._handler_turns += 1
        decision = self._decision(self._handler_turns, text)
        if decision.held:
            self._wait_for_silence()
        return decision.held

    async def finish_talk(self) -> None:
        """The learner pressed "Ich bin fertig"."""
        if not self.run.talking:
            return
        if self._speaking:
            self.run.done_requested = True  # decided when this sentence ends
            return
        self.stop_timer()
        await self._speak(self.run.finish_talk())

    def stop_timer(self) -> None:
        if self._silence and self._silence is not asyncio.current_task():
            self._silence.cancel()
        self._silence = None

    def _wait_for_silence(self) -> None:
        """During a talk with something said, silence ends it (or brings an encouragement)."""
        self.stop_timer()
        if not self.run.talking or not self.run.words:
            return
        delay = self.run.silence_secs()

        async def wait() -> None:
            await asyncio.sleep(delay)
            await self._speak(self.run.finish_talk())

        self._silence = asyncio.create_task(wait())

    async def _speak(self, decision: Decision) -> None:
        """Mira speaks without a new learner turn."""
        if not decision.cue:
            return
        self._context.add_message({"role": "user", "content": decision.cue})
        await self._announce(finished=decision.finished)
        await self._start_reply()

    async def _start_reply(self) -> None:
        try:
            await self.push_frame(LLMContextFrame(context=self._context), FrameDirection.DOWNSTREAM)
        except Exception as err:  # noqa: BLE001 - a lost cue must not end the round
            logger.warning(f"[ScriptGate] could not start Mira's turn: {err}")

    def close(self) -> None:
        """The round is ending: no timer may speak any more."""
        self.stop_timer()

    async def resume(self) -> None:
        await self._announce()

    async def cleanup(self) -> None:
        self.stop_timer()
        await super().cleanup()

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if not (isinstance(frame, LLMContextFrame) and direction == FrameDirection.DOWNSTREAM):
            await self.push_frame(frame, direction)
            return
        text = last_user_text(self._context)
        if getattr(frame, "speculation", False) or is_instruction(text):
            await self.push_frame(frame, direction)
            return
        self._frame_turns += 1
        await self._deliver(self._decision(self._frame_turns, text), frame)

    async def _deliver(self, decision: Decision, frame: Frame) -> None:
        """Apply the decision about a learner turn that is on its way to the model."""
        if decision.cue:
            self._context.add_message({"role": "user", "content": decision.cue})
        await self._announce(finished=decision.finished)
        if not decision.held:
            await self.push_frame(frame, FrameDirection.DOWNSTREAM)

    def _event_extras(self) -> dict[str, Any]:
        return {}

    async def _announce(self, finished: bool = False) -> None:
        run = self.run
        event: dict[str, Any] = {
            "type": "exam_script",
            "steps": run.labels,
            "index": run.index,
            "finished": finished or run.finished,
            "hint": "" if run.finished else run.step.hint,
            "talk": {"words": run.words, "target": run.step.min_words} if run.talking else None,
            **self._event_extras(),
        }
        try:
            await self._send_event(event)
            if event["finished"]:
                await self._send_event({"type": "exam_stage", "stage": "done", "label": "Aufgabe beendet"})
        except Exception as err:  # noqa: BLE001 - the browser may have gone; the script goes on
            logger.debug(f"[ScriptGate] event not sent: {err}")
