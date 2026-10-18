"""Sends Mira's side of a LiveKit call to the browser over the room's data channel."""

import json
from collections.abc import Callable
from typing import Any

from loguru import logger
from pipecat.frames.frames import (
    Frame,
    InterruptionFrame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMTextFrame,
    TTSTextFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from app.services.live.pipecat.serializer import MiraBoardActionFrame, ReplyTranscriptBuffer


class LiveKitEventDispatcher(FrameProcessor):
    """Dispatches text transcripts, whiteboard items, and lifecycle markers

    over the LiveKit room data channel to connected participants.
    """

    def __init__(
        self,
        transport: Any,
        session_id: str,
        on_transcript: Callable[[str, str], Any] | None = None,
    ):
        super().__init__()
        self.transport = transport
        self.session_id = session_id
        self.current_turn_id = 0
        self.replies = ReplyTranscriptBuffer(on_transcript, session_id)
        self._reply_turn_id = 0
        # Called with "start" / "done" / "interrupted" around each Mira reply (call limits).
        self.on_response: Callable[[str], None] | None = None

    async def broadcast_event(self, event: dict[str, Any]) -> None:
        """Send a JSON event string to participants in the LiveKit room."""
        try:
            raw = json.dumps(event, ensure_ascii=False)
            if hasattr(self.transport, "send_message"):
                await self.transport.send_message(raw)
        except Exception as err:
            logger.debug(f"[LiveKitEventDispatcher] Broadcast error: {err}")

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)

        if isinstance(frame, LLMFullResponseStartFrame):
            if self.on_response:
                self.on_response("start")
            self._reply_turn_id = self.current_turn_id
            self.replies.start(self._reply_turn_id)
            await self.broadcast_event({"type": "response_start", "turn_id": self.current_turn_id})
        elif isinstance(frame, LLMFullResponseEndFrame):
            if self.on_response:
                self.on_response("done")
            await self.replies.finish(self._reply_turn_id)
            await self.broadcast_event({"type": "response_done", "turn_id": self.current_turn_id})
        elif isinstance(frame, (LLMTextFrame, TTSTextFrame)):
            delta = frame.text or ""
            if delta:
                if isinstance(frame, TTSTextFrame):
                    self.replies.add(self._reply_turn_id, delta)
                await self.broadcast_event(
                    {
                        "type": "transcript",
                        "delta": delta + (" " if isinstance(frame, TTSTextFrame) else ""),
                        "turn_id": self.current_turn_id,
                    }
                )
        elif isinstance(frame, MiraBoardActionFrame):
            await self.broadcast_event(
                {
                    "type": "board_action",
                    "action": frame.action,
                    "turn_id": frame.turn_id or self.current_turn_id,
                }
            )
        elif isinstance(frame, InterruptionFrame):
            if self.on_response:
                self.on_response("interrupted")
            # Keep the part of the interrupted reply that the learner already saw.
            await self.replies.flush()
            await self.broadcast_event({"type": "interrupted", "turn_id": self.current_turn_id})

        await self.push_frame(frame, direction)
