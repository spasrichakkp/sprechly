"""The browser protocol of a Pipecat call: frames to JSON events and back, saved replies."""

import asyncio
import base64
import json
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from loguru import logger
from pipecat.audio.resamplers.soxr_stream_resampler import SOXRStreamAudioResampler
from pipecat.frames.frames import (
    Frame,
    InputAudioRawFrame,
    InterruptionFrame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMMessagesAppendFrame,
    LLMTextFrame,
    OutputAudioRawFrame,
    TTSAudioRawFrame,
    TTSTextFrame,
)
from pipecat.processors.frame_processor import FrameProcessorSetup
from pipecat.serializers.base_serializer import FrameSerializer

from app.services.live.pipecat import diagnostics


@dataclass
class MiraBoardActionFrame(Frame):
    """Pipeline frame carrying real-time Live-Tafel whiteboard commands."""

    action: dict[str, Any]
    turn_id: int = 1


class ReplyTranscriptBuffer:
    """Mira's spoken reply text per turn, saved to the conversation exactly once.

    A reply is saved when it finishes, when the learner interrupts it (the part
    already shown), or when the call ends while Mira is still speaking. The end-of-
    reply frame only arrives after all of the reply's audio was sent, so hanging up
    mid-reply would otherwise lose a reply the learner had already read.
    """

    def __init__(
        self, on_transcript: Callable[[str, str], Any] | None, session_id: str = ""
    ) -> None:
        self._on_transcript = on_transcript
        self._session_id = session_id
        self._text: dict[int, str] = {}
        self._saved: set[int] = set()

    def start(self, turn_id: int) -> None:
        self._saved.discard(turn_id)
        self._text[turn_id] = ""

    def add(self, turn_id: int, text: str) -> None:
        if turn_id in self._saved:
            return  # late text of a reply that was already saved
        self._text[turn_id] = self._text.get(turn_id, "") + text + " "

    async def finish(self, turn_id: int) -> None:
        await self._save(turn_id)

    async def flush(self) -> None:
        """Save every reply still in progress (interruption or end of call)."""
        for turn_id in list(self._text):
            await self._save(turn_id)

    async def _save(self, turn_id: int) -> None:
        text = self._text.pop(turn_id, "").strip()
        self._saved.add(turn_id)
        if not text or not self._on_transcript:
            return
        try:
            result = self._on_transcript("assistant", text)
            if asyncio.iscoroutine(result):
                await result
        except Exception as err:
            logger.warning(
                json.dumps({"event": "assistant_transcript_save_failed",
                            "session_id": self._session_id, "turn_id": turn_id,
                            "error_type": type(err).__name__, "error": str(err)[:300]})
            )


class MiraWebsocketFrameSerializer(FrameSerializer):
    """Serializes frames to/from Mira's frontend WebSocket protocol."""

    def __init__(
        self,
        sample_rate: int = 24000,
        send_event=None,
        on_transcript=None,
        initial_turn_id: int = 0,
        session_id: str | None = None,
    ):
        super().__init__()
        self.sample_rate = sample_rate
        self.current_turn_id = initial_turn_id
        self.response_turn_id: int | None = None
        self.send_event = send_event
        self.on_transcript = on_transcript
        self.on_learner_text: Callable[[str, int], None] | None = None
        # Called with "start" / "done" / "interrupted" around each Mira reply (call limits).
        self.on_response: Callable[[str], None] | None = None
        # Called when the browser ends the round ("Prüfung beenden", timer).
        self.on_finish: Callable[[], None] | None = None
        # Called when the learner presses "Ich bin fertig" in a scripted practice round.
        self.on_step_done: Callable[[], Awaitable[None]] | None = None
        # Full exam: the browser waited a long while for the learner to speak.
        self.on_stall: Callable[[], Awaitable[None]] | None = None
        self.session_id = session_id or uuid4().hex[:12]
        self._response_started_at: dict[int, float] = {}
        self._response_audio_stats: dict[int, dict[str, int]] = {}
        self.replies = ReplyTranscriptBuffer(on_transcript, self.session_id)
        self._input_resampler = (
            SOXRStreamAudioResampler(quality="HQ", clear_after_secs=None)
            if sample_rate != 16000
            else None
        )

    async def begin_turn(self, event_type: str = "user_speech_start", text: str = "") -> None:
        self.current_turn_id += 1
        if self.send_event:
            await self.send_event(
                {"type": event_type, "turn_id": self.current_turn_id, "text": text}
            )

    async def setup(self, setup: FrameProcessorSetup):
        pass  # Input rate comes from the browser handshake, not output configuration.

    async def serialize(self, frame: Frame) -> str | bytes | None:
        """Convert a Pipecat pipeline frame into client WebSocket JSON."""
        if isinstance(frame, LLMFullResponseStartFrame):
            self._start_response()
        turn_id = self.response_turn_id if self.response_turn_id is not None else self.current_turn_id
        event: dict[str, Any] | None = None
        if isinstance(frame, (TTSAudioRawFrame, OutputAudioRawFrame)):
            stats = self._response_audio_stats.setdefault(turn_id, {"chunks": 0, "bytes": 0})
            stats["chunks"] += 1
            stats["bytes"] += len(frame.audio)
            event = {"type": "audio", "data": base64.b64encode(frame.audio).decode("ascii"), "turn_id": turn_id}
        elif isinstance(frame, LLMFullResponseStartFrame):
            self._notify_response("start")
            event = {"type": "response_start", "turn_id": turn_id}
        elif isinstance(frame, LLMFullResponseEndFrame):
            self._notify_response("done")
            await self._finish_response(turn_id)
            event = {"type": "response_done", "turn_id": turn_id}
        elif isinstance(frame, (LLMTextFrame, TTSTextFrame)):
            event = self._transcript_event(frame, turn_id)
        elif isinstance(frame, MiraBoardActionFrame):
            event = {"type": "board_action", "action": frame.action, "turn_id": frame.turn_id or turn_id}
        elif isinstance(frame, InterruptionFrame):
            self._notify_response("interrupted")
            # Keep the part of the interrupted reply that the learner already saw.
            await self.replies.flush()
            event = {"type": "interrupted", "turn_id": self.current_turn_id}
        return json.dumps(event) if event is not None else None

    def _notify_response(self, phase: str) -> None:
        if self.on_response:
            self.on_response(phase)

    def _start_response(self) -> None:
        self.response_turn_id = self.current_turn_id
        self._response_started_at[self.response_turn_id] = time.monotonic()
        self._response_audio_stats[self.response_turn_id] = {"chunks": 0, "bytes": 0}
        self.replies.start(self.response_turn_id)
        diagnostics.log_event(
            "assistant_response_started", session_id=self.session_id, turn_id=self.response_turn_id
        )

    async def _finish_response(self, turn_id: int) -> None:
        stats = self._response_audio_stats.pop(turn_id, {"chunks": 0, "bytes": 0})
        started_at = self._response_started_at.pop(turn_id, None)
        await self.replies.finish(turn_id)
        diagnostics.log_event(
            "assistant_response_completed",
            session_id=self.session_id,
            turn_id=turn_id,
            audio_chunks=stats["chunks"],
            audio_bytes=stats["bytes"],
            duration_ms=(round((time.monotonic() - started_at) * 1000) if started_at else None),
            level="warning" if stats["bytes"] == 0 else "info",
        )

    def _transcript_event(self, frame: LLMTextFrame | TTSTextFrame, turn_id: int) -> dict[str, Any] | None:
        delta = frame.text or ""
        if not delta:
            return None
        spoken = isinstance(frame, TTSTextFrame)
        if spoken:
            self.replies.add(turn_id, delta)
        return {"type": "transcript", "delta": delta + (" " if spoken else ""), "turn_id": turn_id}

    async def deserialize(self, data: str | bytes) -> Frame | None:
        """Convert incoming client WebSocket data into Pipecat pipeline frames."""
        if isinstance(data, bytes):
            audio_bytes = data
            if len(data) % 2:
                return None
            if self._input_resampler is not None:
                # Keep filter history across 20 ms packets; resetting it for each
                # packet creates boundary artifacts that can degrade recognition.
                audio_bytes = await self._input_resampler.resample(
                    data, self.sample_rate, 16000
                )
            if not audio_bytes:
                return None

            return InputAudioRawFrame(
                audio=audio_bytes,
                sample_rate=16000,
                num_channels=1,
            )

        if isinstance(data, str):
            try:
                msg = json.loads(data)
                kind = msg.get("type")

                if kind == "ping":
                    if self.send_event:
                        await self.send_event({"type": "pong", "ping_id": msg.get("ping_id")})
                    return None
                if kind == "speech_start":
                    return None  # Server VAD owns turn detection; client supplies only the turn ID.
                if kind == "commit":
                    return None
                if kind == "finish":
                    if self.on_finish:
                        self.on_finish()
                    return None
                if kind == "step_done":
                    if self.on_step_done:
                        await self.on_step_done()
                    return None
                if kind == "stall":
                    if self.on_stall:
                        await self.on_stall()
                    return None
                if kind == "cancel":
                    await self.begin_turn("turn_cancelled")
                    return InterruptionFrame()
                if kind == "text":
                    text = str(msg.get("text", "")).strip()
                    if text:
                        await self.begin_turn("user_text_start", text)
                        if self.on_transcript:
                            await self.on_transcript("user", text)
                        if self.on_learner_text:
                            self.on_learner_text(text, self.current_turn_id)
                        return LLMMessagesAppendFrame(
                            messages=[{"role": "user", "content": text}],
                            run_llm=True,
                        )
            except Exception as err:
                logger.debug(f"[MiraPipecatSerializer] Deserialization error: {err}")
                return None

        return None
