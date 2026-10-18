"""Board notes drawn from Mira's replies (off in live calls; the Tafel corrects the learner)."""

import asyncio
from collections.abc import Callable
from typing import Any

from loguru import logger
from pipecat.frames.frames import (
    BotStoppedSpeakingFrame,
    Frame,
    InputTextRawFrame,
    InterruptionFrame,
    LLMFullResponseEndFrame,
    LLMMessagesAppendFrame,
    LLMTextFrame,
    TextFrame,
    TranscriptionFrame,
    TTSStoppedFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from app.services.live.pipecat.serializer import MiraBoardActionFrame
from app.services.tutor.board_notes import extract_live_board_actions


class MiraPedagogyProcessor(FrameProcessor):
    """Frame processor for lightweight vocabulary notes during a live conversation."""

    def __init__(
        self,
        user_id: str,
        scenario_id: str,
        on_board_action: Callable[[dict[str, Any]], Any] | None = None,
        emit_reply_notes: bool = True,
    ):
        super().__init__()
        self._emit_reply_notes = emit_reply_notes
        self._user_id = user_id
        self._scenario_id = scenario_id
        self._on_board_action = on_board_action
        self._text_accumulator = ""
        self._user_speech = ""
        self._current_turn_id = 1

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)

        if isinstance(frame, LLMMessagesAppendFrame):
            if frame.messages and isinstance(frame.messages[-1], dict):
                self._user_speech = frame.messages[-1].get("content", "")
            await self.push_frame(frame, direction)
        elif isinstance(frame, TranscriptionFrame):
            self._user_speech = frame.text or ""
            await self.push_frame(frame, direction)
        elif isinstance(frame, InputTextRawFrame):
            self._user_speech = frame.text or ""
            await self.push_frame(frame, direction)
        elif isinstance(frame, (LLMTextFrame, TextFrame)):
            self._text_accumulator += frame.text or ""
            await self.push_frame(frame, direction)
        elif isinstance(frame, (LLMFullResponseEndFrame, TTSStoppedFrame, BotStoppedSpeakingFrame)):
            full_text = self._text_accumulator.strip()
            # Live calls correct the learner's sentence instead (LearnerCorrectionRelay).
            if full_text and self._emit_reply_notes:
                actions = extract_live_board_actions(
                    full_text,
                    user_speech=self._user_speech,
                    include_sentence_bracket=False,
                )
                for act in actions:
                    act_dict = act.model_dump()
                    await self.push_frame(
                        MiraBoardActionFrame(action=act_dict, turn_id=0),
                        direction,
                    )
                    if self._on_board_action:
                        try:
                            res = self._on_board_action(act_dict)
                            if asyncio.iscoroutine(res):
                                await res
                        except Exception as e:
                            logger.warning(f"[MiraPedagogyProcessor] Board callback error: {e}")
                self._text_accumulator = ""
                self._user_speech = ""
                self._current_turn_id += 1
            await self.push_frame(frame, direction)
        elif isinstance(frame, InterruptionFrame):
            self._text_accumulator = ""
            await self.push_frame(frame, direction)
        else:
            await self.push_frame(frame, direction)
