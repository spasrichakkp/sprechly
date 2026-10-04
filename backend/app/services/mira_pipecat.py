"""Pipecat integration for Mira Talking Agent.

Provides a cost-efficient, low-latency, modular voice pipeline for Mira:
- Local Silero VAD (zero API cost during silence/listening)
- Deepgram Nova-3 German Speech-to-Text
- Modular Low-cost LLM via OpenRouter (e.g. Gemini 2.5 Flash / GPT-4o-mini)
- German Microsoft Neural text-to-speech shared with the replay button
- Parallel pedagogical whiteboard frame processor for relevant vocabulary and case notes
- Bidirectional FastAPI WebSocket transport with native Mira client protocol
"""

import asyncio
import base64
import io
import json
import os
import re
import time
from collections.abc import AsyncGenerator, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

# Ensure NLTK proxy fetch does not block on macOS
os.environ["NLTK_ALLOW_PROXIED_URLOPEN"] = "1"

import edge_tts
import numpy as np
import soundfile
import soxr
from fastapi import WebSocket
from loguru import logger
from pipecat.audio.resamplers.soxr_stream_resampler import SOXRStreamAudioResampler
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import (
    BotStoppedSpeakingFrame,
    ErrorFrame,
    Frame,
    InputAudioRawFrame,
    InputTextRawFrame,
    InterimTranscriptionFrame,
    InterruptionFrame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMMessagesAppendFrame,
    LLMRunFrame,
    LLMTextFrame,
    OutputAudioRawFrame,
    TextFrame,
    TranscriptionFrame,
    TTSAudioRawFrame,
    TTSStartedFrame,
    TTSStoppedFrame,
    TTSTextFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContext,
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor, FrameProcessorSetup
from pipecat.serializers.base_serializer import FrameSerializer
from pipecat.services.deepgram.tts import DeepgramTTSService
from pipecat.services.openrouter.llm import OpenRouterLLMService
from pipecat.services.tts_service import TTSService, TTSSettings
from pipecat.transports.websocket.fastapi import (
    FastAPIWebsocketOutputTransport,
    FastAPIWebsocketParams,
    FastAPIWebsocketTransport,
)
from pipecat.turns.user_start.transcription_user_turn_start_strategy import (
    TranscriptionUserTurnStartStrategy,
)
from pipecat.turns.user_stop.speech_timeout_user_turn_stop_strategy import (
    SpeechTimeoutUserTurnStopStrategy,
)
from pipecat.turns.user_turn_strategies import UserTurnStrategies
from websockets.protocol import State

from app.core.config import settings
from app.services.mira_live_corrections import analyze_learner_turn, should_check_learner_turn
from app.services.mira_pedagogy import extract_live_board_actions

TRANSCRIPTION_RETRY_MARKER = "<MIRA_AUDIO_UNCLEAR>"
# Learner speech with an accent routinely scores 0.55-0.85 on Nova-3 while the
# words are right; rejecting there made Mira ask for repeats on ~1 turn in 4.
MIN_TRANSCRIPTION_CONFIDENCE = 0.5
MIN_MEAN_WORD_CONFIDENCE = 0.5
WEAK_WORD_CONFIDENCE = 0.3
USER_SPEECH_TIMEOUTS = {"quick": 0.6, "balanced": 1.3, "patient": 2.0}
AURA2_GERMAN_VOICES = (
    "aura-2-viktoria-de",
    "aura-2-lara-de",
    "aura-2-elara-de",
    "aura-2-aurelia-de",
    "aura-2-julius-de",
)
# Aura-2 German speaks ~2.5x quieter than Edge (speech RMS 0.04-0.07 vs 0.12),
# which made live Mira sound faint. One fixed gain keeps dynamics intact.
AURA2_OUTPUT_GAIN = 2.0
_voice_log_sink: int | None = None


def _ensure_voice_log() -> None:
    """Keep bounded, text-free diagnostics available after a call ends."""
    global _voice_log_sink
    if _voice_log_sink is None:
        log_dir = Path(os.environ.get("MIRA_LOG_DIR", ".logs"))
        log_dir.mkdir(parents=True, exist_ok=True)
        _voice_log_sink = logger.add(
            log_dir / "mira-voice.jsonl",
            filter=lambda record: record["extra"].get("mira_voice", False),
            format="{message}",
            rotation="5 MB",
            retention=3,
            level="INFO",
        )


def _log_pipecat_event(
    event: str,
    *,
    session_id: str,
    level: str = "info",
    **fields: Any,
) -> None:
    """Write compact JSON diagnostics without retaining transcripts or audio."""
    payload = {"event": event, "session_id": session_id, "timestamp": time.time(), **fields}
    getattr(logger.bind(mira_voice=True), level)(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":"), default=str)
    )


class MiraWebsocketOutputTransport(FastAPIWebsocketOutputTransport):
    """Custom output transport that serializes non-audio frames (transcripts,
    response_start/done, board actions, interruptions) through the Mira
    WebSocket protocol serializer.

    The base FastAPIWebsocketOutputTransport only writes audio frames via the
    MediaSender; all other frames hit write_transport_frame() which is a no-op.
    This override routes them through _write_frame() → serializer.serialize().
    """

    async def write_transport_frame(self, frame: Frame) -> None:
        await self._write_frame(frame)


class MiraWebsocketTransport(FastAPIWebsocketTransport):
    """Custom transport that uses MiraWebsocketOutputTransport for non-audio frame serialization."""

    def __init__(self, websocket: WebSocket, params: FastAPIWebsocketParams, **kwargs):
        super().__init__(websocket=websocket, params=params, **kwargs)
        # Replace the default output with our custom one
        self._output = MiraWebsocketOutputTransport(
            self, self._client, self._params, name=self._output_name
        )


@dataclass
class MiraBoardActionFrame(Frame):
    """Pipeline frame carrying real-time Live-Tafel whiteboard commands."""

    action: dict[str, Any]
    turn_id: int = 1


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
        self.session_id = session_id or uuid4().hex[:12]
        self._response_started_at: dict[int, float] = {}
        self._response_audio_stats: dict[int, dict[str, int]] = {}
        self._response_text: dict[int, str] = {}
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
            self.response_turn_id = self.current_turn_id
            self._response_started_at[self.response_turn_id] = time.monotonic()
            self._response_audio_stats[self.response_turn_id] = {"chunks": 0, "bytes": 0}
            self._response_text[self.response_turn_id] = ""
            _log_pipecat_event(
                "assistant_response_started",
                session_id=self.session_id,
                turn_id=self.response_turn_id,
            )
        turn_id = self.response_turn_id if self.response_turn_id is not None else self.current_turn_id

        if isinstance(frame, (TTSAudioRawFrame, OutputAudioRawFrame)):
            stats = self._response_audio_stats.setdefault(turn_id, {"chunks": 0, "bytes": 0})
            stats["chunks"] += 1
            stats["bytes"] += len(frame.audio)
            b64_pcm = base64.b64encode(frame.audio).decode("ascii")
            return json.dumps(
                {
                    "type": "audio",
                    "data": b64_pcm,
                    "turn_id": turn_id,
                }
            )

        if isinstance(frame, LLMFullResponseStartFrame):
            return json.dumps(
                {
                    "type": "response_start",
                    "turn_id": turn_id,
                }
            )

        if isinstance(frame, LLMFullResponseEndFrame):
            stats = self._response_audio_stats.pop(turn_id, {"chunks": 0, "bytes": 0})
            started_at = self._response_started_at.pop(turn_id, None)
            response_text = self._response_text.pop(turn_id, "").strip()
            if response_text and self.on_transcript:
                await self.on_transcript("assistant", response_text)
            _log_pipecat_event(
                "assistant_response_completed",
                session_id=self.session_id,
                turn_id=turn_id,
                audio_chunks=stats["chunks"],
                audio_bytes=stats["bytes"],
                duration_ms=(round((time.monotonic() - started_at) * 1000) if started_at else None),
                level="warning" if stats["bytes"] == 0 else "info",
            )
            return json.dumps(
                {
                    "type": "response_done",
                    "turn_id": turn_id,
                }
            )

        if isinstance(frame, (LLMTextFrame, TTSTextFrame)):
            delta = frame.text or ""
            if delta:
                if isinstance(frame, TTSTextFrame):
                    self._response_text[turn_id] = self._response_text.get(turn_id, "") + delta + " "
                return json.dumps(
                    {
                        "type": "transcript",
                        "delta": delta + (" " if isinstance(frame, TTSTextFrame) else ""),
                        "turn_id": turn_id,
                    }
                )
            return None

        if isinstance(frame, MiraBoardActionFrame):
            return json.dumps(
                {
                    "type": "board_action",
                    "action": frame.action,
                    "turn_id": frame.turn_id or turn_id,
                }
            )

        if isinstance(frame, InterruptionFrame):
            return json.dumps(
                {
                    "type": "interrupted",
                    "turn_id": self.current_turn_id,
                }
            )

        return None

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


def build_pipecat_context_messages(
    instructions: str,
    conversation_history: list[dict[str, str]] | None = None,
    resume_session: bool = False,
) -> list[dict[str, str]]:
    """Build a bounded conversation context for a new or recovered socket."""
    continuity = (
        " Only your first assistant turn may contain a greeting or self-introduction. "
        "On every later turn, do not say Hallo, Guten Tag, or introduce yourself again, "
        "even if the learner greets you, repeats an utterance, or asks if you can hear them. "
        "Briefly acknowledge them and continue the existing topic from the conversation history."
    )
    history = [
        {"role": entry["role"], "content": entry["content"][:800]}
        for entry in (conversation_history or [])[-24:]
        if entry.get("role") in {"user", "assistant"}
        and isinstance(entry.get("content"), str)
        and entry["content"].strip()
    ]
    resume_guidance = (
        " The live connection was briefly restored. Continue this same conversation from the "
        "recent dialogue below; do not greet the learner again or repeat a completed answer. "
        "If the last learner sentence was cut off, invite them to continue naturally."
        if resume_session or history
        else ""
    )
    return [
        {"role": "system", "content": instructions + continuity + resume_guidance},
        *history,
    ]


def _deepgram_confidence(result: Any) -> float | None:
    """Read the primary Deepgram alternative confidence without logging its text."""
    channel = result.get("channel") if isinstance(result, dict) else getattr(result, "channel", None)
    alternatives = (
        channel.get("alternatives")
        if isinstance(channel, dict)
        else getattr(channel, "alternatives", None)
    )
    if not alternatives:
        return None
    primary = alternatives[0]
    value = primary.get("confidence") if isinstance(primary, dict) else getattr(primary, "confidence", None)
    try:
        confidence = float(value)
    except (TypeError, ValueError):
        return None
    return confidence if 0.0 <= confidence <= 1.0 else None


def _uncertain_word_evidence(result: Any) -> tuple[int, float | None]:
    """Nova-3's utterance confidence is a median; it can hide a wrong key word."""
    channel = result.get("channel") if isinstance(result, dict) else getattr(result, "channel", None)
    alternatives = channel.get("alternatives", []) if isinstance(channel, dict) else getattr(channel, "alternatives", [])
    if not alternatives:
        return 0, None
    primary = alternatives[0]
    words = primary.get("words", []) if isinstance(primary, dict) else getattr(primary, "words", [])
    scores, uncertain = [], 0
    for word in words or []:
        value = word.get("confidence") if isinstance(word, dict) else getattr(word, "confidence", None)
        text = word.get("word", "") if isinstance(word, dict) else getattr(word, "word", "")
        if isinstance(value, (float, int)) and 0 <= value <= 1:
            scores.append(value)
            if value < WEAK_WORD_CONFIDENCE and len(text) >= 4:
                uncertain += 1
    return uncertain, sum(scores) / len(scores) if scores else None


class MiraTranscriptionTurnStartStrategy(TranscriptionUserTurnStartStrategy):
    async def process_frame(self, frame: Frame):
        # A single interim word can be a noise artifact. Final short answers
        # such as "Ja" still start a turn immediately.
        if isinstance(frame, InterimTranscriptionFrame) and len(frame.text.split()) < 2:
            from pipecat.turns.types import ProcessFrameResult
            return ProcessFrameResult.CONTINUE
        return await super().process_frame(frame)


def _create_mira_deepgram_stt(api_key: str, topic: str | None = None):
    """Build German Nova-3 with raw speech forms and exam-specific vocabulary."""
    from pipecat.services.deepgram.stt import DeepgramSTTService

    return DeepgramSTTService(
        api_key=api_key,
        encoding="linear16",
        channels=1,
        sample_rate=16000,
        settings=DeepgramSTTService.Settings(
            language="de",
            model="nova-3",
            interim_results=True,
            punctuate=True,
            smart_format=False,
            dictation=False,
            endpointing=300,
            keyterm=[
                "Mira",
                "Sahil",
                "telc",
                "Satzklammer",
                "Akkusativ",
                "Dativ",
                "Nominativ",
                "Konjunktiv zwei",
            ] + (["Zeitplan", "Bereich", "Abschiedsfeier", "Einladung", "Kollegen", "Besprechungsraum", "Apfelschorle", "Apfelsaft"] if re.search(r"plan|feier|kolleg|ausflug|veranstalt", topic or "", re.I) else []) + list(dict.fromkeys(re.findall(r"\b[A-ZÄÖÜ][a-zäöüß]{3,}\b", topic or "")))[:8],
        ),
    )


class MiraTranscriptionQualityProcessor(FrameProcessor):
    """Replace very uncertain STT segments and track privacy-safe confidence stats."""

    def __init__(self, session_id: str):
        super().__init__()
        self.session_id = session_id
        self._turn_confidences: list[float] = []
        self._uncertain_turn = False

    def begin_turn(self) -> None:
        self._turn_confidences.clear()
        self._uncertain_turn = False

    def finish_turn(self) -> dict[str, Any]:
        scores = self._turn_confidences
        result = {
            "segments": len(scores),
            "mean_confidence": round(sum(scores) / len(scores), 3) if scores else None,
            "uncertain": self._uncertain_turn,
        }
        self.begin_turn()
        return result

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, TranscriptionFrame):
            confidence = _deepgram_confidence(frame.result)
            if confidence is not None:
                self._turn_confidences.append(confidence)
                weak_words, mean_word_confidence = _uncertain_word_evidence(frame.result)
                unreliable = (confidence < MIN_TRANSCRIPTION_CONFIDENCE or weak_words > 0
                              or (mean_word_confidence is not None
                                  and mean_word_confidence < MIN_MEAN_WORD_CONFIDENCE))
                if unreliable and (frame.text or "").strip():
                    self._uncertain_turn = True
                    frame.text = TRANSCRIPTION_RETRY_MARKER
                    _log_pipecat_event(
                        "stt_low_confidence_segment",
                        session_id=self.session_id,
                        confidence=round(confidence, 3),
                        uncertain_word_count=weak_words,
                        mean_word_confidence=mean_word_confidence,
                        level="warning",
                    )
        await self.push_frame(frame, direction)


class MiraOpenRouterLLMService(OpenRouterLLMService):
    """Bound provider stalls instead of leaving a live call silently waiting."""

    def create_client(self, *args, **kwargs):
        return super().create_client(*args, **kwargs).with_options(timeout=15.0, max_retries=1)


class MiraDeepgramTTSService(DeepgramTTSService):
    """Keep the Deepgram socket and its independent receive task in sync.

    Pipecat's Deepgram receiver can finish after a clean upstream close. A later
    TTS request reconnects the socket, but a completed ``_receive_task`` may
    remain set, leaving the new socket without a reader. Check both halves
    before every utterance and recreate them together when either has stopped.
    """

    def __init__(self, *, session_id: str, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._mira_session_id = session_id

    async def _ensure_audio_receiver(self) -> None:
        websocket = self._websocket
        receiver = self._receive_task
        socket_open = websocket is not None and websocket.state == State.OPEN
        receiver_running = receiver is not None and not receiver.done()
        if socket_open and receiver_running:
            return

        _log_pipecat_event(
            "deepgram_tts_receiver_restarting",
            session_id=self._mira_session_id,
            socket_state=(websocket.state.name.lower() if websocket is not None else "missing"),
            receiver_state=(
                "running" if receiver_running else "finished" if receiver is not None else "missing"
            ),
            level="warning",
        )
        # A healthy open socket can use Pipecat's normal teardown. A socket
        # already closed by Deepgram must not be sent another Close message:
        # that itself raises and emits a misleading provider error.
        if websocket is not None and websocket.state == State.OPEN:
            await self._disconnect()
        else:
            if receiver is not None and not receiver.done():
                await self.cancel_task(receiver)
            self._websocket = None
            self._receive_task = None
        await self._connect()

        websocket = self._websocket
        receiver = self._receive_task
        if (
            websocket is None
            or websocket.state != State.OPEN
            or receiver is None
            or receiver.done()
        ):
            raise RuntimeError("Deepgram TTS reconnected without an active audio receiver")

    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame | None]:
        try:
            await self._ensure_audio_receiver()
        except Exception as error:
            _log_pipecat_event(
                "deepgram_tts_reconnect_failed",
                session_id=self._mira_session_id,
                error_type=type(error).__name__,
                error=str(error)[:400],
                level="error",
            )
            yield ErrorFrame(error="Deepgram speech output could not reconnect.", exception=error)
            return

        async for frame in super().run_tts(text, context_id):
            yield frame


def apply_output_gain(pcm: bytes, gain: float) -> bytes:
    """Scale int16 PCM with a soft knee above 0.8 FS instead of hard clipping.

    Stateless per sample, so chunk boundaries cannot introduce level jumps.
    """
    if gain == 1.0 or not pcm:
        return pcm
    samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0 * gain
    knee = 0.8
    magnitude = np.abs(samples)
    over = magnitude > knee
    samples[over] = np.sign(samples[over]) * (
        knee + (1.0 - knee) * np.tanh((magnitude[over] - knee) / (1.0 - knee))
    )
    return np.clip(samples * 32767.0, -32768, 32767).astype(np.int16).tobytes()


async def synthesize_aura2_wav(text: str, voice: str) -> bytes:
    """Render a replay clip with the live Aura-2 voice and output gain."""
    import httpx

    async with httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=10.0)) as client:
        response = await client.post(
            "https://api.deepgram.com/v1/speak",
            params={"model": voice, "encoding": "linear16", "sample_rate": 24000, "container": "none"},
            headers={"Authorization": f"Token {settings.DEEPGRAM_API_KEY}"},
            json={"text": text},
        )
        response.raise_for_status()
    pcm = apply_output_gain(response.content, AURA2_OUTPUT_GAIN)
    buffer = io.BytesIO()
    soundfile.write(
        buffer, np.frombuffer(pcm, dtype=np.int16), 24000, format="WAV", subtype="PCM_16"
    )
    return buffer.getvalue()


class MiraOutputGainProcessor(FrameProcessor):
    """Raise a quiet TTS provider to the same loudness as replay audio."""

    def __init__(self, gain: float):
        super().__init__()
        self._gain = gain

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, TTSAudioRawFrame):
            frame.audio = apply_output_gain(frame.audio, self._gain)
        await self.push_frame(frame, direction)


def create_mira_tts(
    *,
    voice: str,
    session_id: str,
    rate: str = "+0%",
    volume: str = "+0%",
    pitch: str = "+0Hz",
) -> list[FrameProcessor]:
    """Build the live speech stage for the selected replay voice."""
    if voice in AURA2_GERMAN_VOICES:
        return [
            MiraDeepgramTTSService(
                session_id=session_id,
                api_key=settings.DEEPGRAM_API_KEY,
                sample_rate=24000,
                settings=DeepgramTTSService.Settings(voice=voice),
            ),
            MiraOutputGainProcessor(AURA2_OUTPUT_GAIN),
        ]
    return [
        MiraEdgeTTSService(
            voice=voice,
            sample_rate=24000,
            rate=rate,
            volume=volume,
            pitch=pitch,
            session_id=session_id,
        )
    ]


class MiraEdgeTTSService(TTSService):
    """German neural speech matching Mira's replay voice, converted to linear16 PCM."""

    def __init__(
        self,
        voice: str = "de-DE-SeraphinaMultilingualNeural",
        sample_rate: int = 24000,
        rate: str = "+0%",
        volume: str = "+25%",
        pitch: str = "+0Hz",
        session_id: str = "standalone",
    ):
        super().__init__(
            sample_rate=sample_rate,
            settings=TTSSettings(voice=voice, model="edge-tts", language="de"),
            push_text_frames=True,
            push_stop_frames=True,
            # A bounded Edge request can take longer than Pipecat’s 3s default.
            # Full-response completion closes the context immediately.
            stop_frame_timeout_s=25.0,
        )
        self._voice = voice
        self._sample_rate = sample_rate
        self._rate = rate
        self._volume = volume
        self._pitch = pitch
        self._mira_session_id = session_id

    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame | None]:
        if not text or not text.strip():
            return

        started_at = time.monotonic()
        mp3_byte_count = 0
        chunk_count = 0
        _log_pipecat_event(
            "edge_tts_request_started",
            session_id=self._mira_session_id,
            context_id=context_id,
            voice=self._voice,
            text_characters=len(text),
            rate=self._rate,
            volume=self._volume,
            pitch=self._pitch,
        )
        try:
            communicate = edge_tts.Communicate(
                text.strip(),
                self._voice,
                rate=self._rate,
                volume=self._volume,
                pitch=self._pitch,
                connect_timeout=10,
                receive_timeout=15,
            )
            mp3_chunks = []
            async with asyncio.timeout(20):
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        mp3_chunks.append(chunk["data"])
                        mp3_byte_count += len(chunk["data"])

            if mp3_chunks:
                mp3_data = b"".join(mp3_chunks)
                pcm_data, decoded_rate = soundfile.read(
                    io.BytesIO(mp3_data), dtype="float32", always_2d=True
                )
                # Edge's MP3 can be stereo, while the websocket protocol here
                # carries mono PCM. Downmix before resampling/serialization so
                # interleaved channels are never misread as extra time samples.
                mono_data = pcm_data.mean(axis=1, dtype=np.float32)
                if decoded_rate != self._sample_rate:
                    mono_data = soxr.resample(
                        mono_data, decoded_rate, self._sample_rate
                    ).astype(np.float32)
                pcm_data = np.clip(mono_data * 32767, -32768, 32767).astype(np.int16)
                pcm_bytes = pcm_data.tobytes()

                # Edge returns a complete MP3 before decoding. Opening Pipecat's
                # audio context before this point starts its 3-second no-audio
                # watchdog while the provider is still synthesizing valid speech.
                if not self.audio_context_available(context_id):
                    yield TTSStartedFrame(context_id=context_id)
                sr = self._sample_rate or 24000
                chunk_bytes = max(320, int(sr * 2 * 0.05))
                for i in range(0, len(pcm_bytes), chunk_bytes):
                    chunk_count += 1
                    yield TTSAudioRawFrame(
                        audio=pcm_bytes[i : i + chunk_bytes],
                        sample_rate=sr,
                        num_channels=1,
                        context_id=context_id,
                    )
                _log_pipecat_event(
                    "edge_tts_request_completed",
                    session_id=self._mira_session_id,
                    context_id=context_id,
                    voice=self._voice,
                    text_characters=len(text),
                    mp3_bytes=mp3_byte_count,
                    pcm_bytes=len(pcm_bytes),
                    audio_chunks=chunk_count,
                    duration_ms=round((time.monotonic() - started_at) * 1000, 1),
                )
            else:
                raise RuntimeError("Speech provider returned no audio")
        except asyncio.CancelledError:
            _log_pipecat_event(
                "edge_tts_request_cancelled",
                session_id=self._mira_session_id,
                context_id=context_id,
            )
            raise
        except Exception as e:
            _log_pipecat_event(
                "edge_tts_request_failed",
                session_id=self._mira_session_id,
                context_id=context_id,
                voice=self._voice,
                text_characters=len(text),
                error_type=type(e).__name__,
                error=str(e)[:400],
                duration_ms=round((time.monotonic() - started_at) * 1000, 1),
                level="error",
            )
            yield ErrorFrame(error="Speech synthesis failed. Please try again.")
        # Never yield from finally: an interrupted/closed generator must not
        # append a stop frame into the next response's audio context.


class LearnerCorrectionRelay:
    """Check finished learner turns off the voice path and send Tafel corrections."""

    def __init__(
        self,
        *,
        session_id: str,
        send_event: Callable[[dict[str, Any]], Any],
        on_correction: Callable[[dict[str, Any]], Any] | None = None,
        enabled: bool = True,
    ) -> None:
        self._session_id = session_id
        self._send_event = send_event
        self._on_correction = on_correction
        self._enabled = enabled
        self._tasks: set[asyncio.Task] = set()

    def check(self, learner_text: str, turn_id: int) -> None:
        if not self._enabled or not should_check_learner_turn(learner_text):
            return
        task = asyncio.create_task(self._run(learner_text, turn_id))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def cancel(self) -> None:
        for task in list(self._tasks):
            task.cancel()

    async def _run(self, learner_text: str, turn_id: int) -> None:
        correction = await analyze_learner_turn(learner_text)
        _log_pipecat_event(
            "learner_correction_checked",
            session_id=self._session_id,
            turn_id=turn_id,
            found=correction is not None,
            fix_count=len(correction.fixes) if correction else 0,
        )
        if correction is None:
            return
        payload = {
            **correction.model_dump(mode="json"),
            "turn_id": turn_id,
            "id": f"learner-correction-{self._session_id}-{turn_id}",
        }
        try:
            await self._send_event(
                {"type": "learner_correction", "turn_id": turn_id, "correction": payload}
            )
        except Exception:
            return  # socket already closed; nothing to show
        if self._on_correction:
            try:
                result = self._on_correction(payload)
                if asyncio.iscoroutine(result):
                    await result
            except Exception as err:
                logger.warning(f"[LearnerCorrectionRelay] Could not persist correction: {err}")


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


async def run_pipecat_session(
    websocket: WebSocket,
    instructions: str,
    scenario_id: str,
    user_id: str,
    sample_rate: int = 24000,
    pace: str = "balanced",
    on_board_action: Callable[[dict[str, Any]], Any] | None = None,
    on_transcript: Callable[[str, str], Any] | None = None,
    on_learner_correction: Callable[[dict[str, Any]], Any] | None = None,
    exam_mode: str | None = None,
    exam_teil: int | None = None,
    exam_topic: str | None = None,
    who_starts: str = "mira",
    resume_session: bool = False,
    conversation_history: list[dict[str, str]] | None = None,
    initial_turn_id: int = 0,
    session_id: str | None = None,
    tts_voice: str | None = None,
    tts_rate: str = "+0%",
    tts_volume: str = "+25%",
    tts_pitch: str = "+0Hz",
) -> None:
    """Orchestrate a complete real-time conversational Pipecat pipeline."""
    session_id = session_id or uuid4().hex[:12]
    _ensure_voice_log()
    session_started_at = time.monotonic()
    serializer = MiraWebsocketFrameSerializer(
        sample_rate=sample_rate,
        send_event=websocket.send_json,
        on_transcript=on_transcript,
        initial_turn_id=initial_turn_id,
        session_id=session_id,
    )
    transcription_quality = MiraTranscriptionQualityProcessor(session_id)
    # Exam simulation holds all feedback until its evaluation.
    learner_corrections = LearnerCorrectionRelay(
        session_id=session_id,
        send_event=websocket.send_json,
        on_correction=on_learner_correction,
        enabled=exam_mode is None,
    )
    serializer.on_learner_text = learner_corrections.check
    _log_pipecat_event(
        "session_started",
        session_id=session_id,
        scenario_id=scenario_id,
        exam_mode=exam_mode,
        exam_teil=exam_teil,
        sample_rate=sample_rate,
        pace=pace,
        resumed=resume_session,
    )

    transport_params = FastAPIWebsocketParams(
        audio_in_enabled=True,
        audio_out_enabled=True,
        audio_in_sample_rate=16000,
        audio_out_sample_rate=24000,
        add_wav_header=False,
        serializer=serializer,
    )

    transport = MiraWebsocketTransport(websocket=websocket, params=transport_params)

    # Local neural VAD for zero-cost speech detection (requires 16000 Hz)
    vad_analyzer = SileroVADAnalyzer(
        sample_rate=16000,
        params=VADParams(
            confidence=0.5,
            start_secs=0.2,
            stop_secs=0.2,
            # Pipecat's default is 0.6. The previous 0.05 admitted very quiet
            # room noise as speech, which could trigger invented transcripts.
            min_volume=0.35,
        ),
    )

    # Initial context plus a bounded client transcript only when a socket resumes.
    context = LLMContext(
        messages=build_pipecat_context_messages(
            instructions
            + (
                " If the latest user message is or contains "
                f"{TRANSCRIPTION_RETRY_MARKER}, say briefly in German that you could not hear "
                "the sentence clearly and ask Sahil to repeat it once. Do not guess the missing "
                "words, correct the sentence, or score it; resume the conversation after he repeats it."
            ),
            conversation_history=conversation_history,
            resume_session=resume_session,
        )
    )
    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(
            vad_analyzer=vad_analyzer,
            user_turn_strategies=UserTurnStrategies(
                # VAD alone was cancelling Mira on short room-noise bursts.
                # Keep VAD for pause timing, but require STT words to start a turn.
                start=[MiraTranscriptionTurnStartStrategy(use_interim=True)],
                stop=[
                    SpeechTimeoutUserTurnStopStrategy(
                        # Learners pause mid-sentence to find words; the old 0.65s
                        # default cut sentences in half. Total pause = VAD 0.2s + this.
                        user_speech_timeout=USER_SPEECH_TIMEOUTS.get(pace, USER_SPEECH_TIMEOUTS["balanced"]),
                    )
                ]
            ),
        ),
    )

    @user_aggregator.event_handler("on_user_turn_started")
    async def on_user_turn_started(_aggregator, _strategy):
        _log_pipecat_event(
            "learner_turn_started",
            session_id=session_id,
            turn_id=serializer.current_turn_id + 1,
        )
        await serializer.begin_turn()

    @user_aggregator.event_handler("on_user_turn_stopped")
    async def on_user_turn_stopped(_aggregator, _strategy, message):
        content = message.content or ""
        quality = transcription_quality.finish_turn()
        uncertain = quality["uncertain"] or TRANSCRIPTION_RETRY_MARKER in content
        _log_pipecat_event(
            "learner_turn_stopped",
            session_id=session_id,
            turn_id=serializer.current_turn_id,
            transcript_characters=0 if uncertain else len(content),
            transcription_segments=quality["segments"],
            mean_stt_confidence=quality["mean_confidence"],
            transcription_uncertain=uncertain,
            level="warning" if uncertain else "info",
        )
        # Don't relay internal starter prompt frames as user spoken turns to client
        if not uncertain and content.startswith("[") and content.endswith("]"):
            return
        if not uncertain and content.strip() and on_transcript:
            await on_transcript("user", content)
        if not uncertain:
            learner_corrections.check(content, serializer.current_turn_id)
        await websocket.send_json(
            {
                "type": "user_speech_stop",
                "turn_id": serializer.current_turn_id,
                "text": "" if uncertain else content,
                "transcription_uncertain": uncertain,
                "transcription_confidence": quality["mean_confidence"],
                "response_expected": bool(content.strip()),
            }
        )

    # Fail explicitly rather than starting a connected but deaf session.
    if not settings.DEEPGRAM_API_KEY or not settings.OPENROUTER_API_KEY:
        raise ValueError("Pipecat requires DEEPGRAM_API_KEY and OPENROUTER_API_KEY")
    stt = _create_mira_deepgram_stt(settings.DEEPGRAM_API_KEY, exam_topic)
    api_key = settings.OPENROUTER_API_KEY
    model_name = settings.MIRA_PIPECAT_MODEL
    llm = MiraOpenRouterLLMService(
        api_key=api_key,
        settings=OpenRouterLLMService.Settings(
            model=model_name,
            temperature=0.1,
            max_tokens=250,
        ),
    )

    # Match the replay button's exact voice and delivery settings.
    voice = tts_voice or settings.MIRA_PIPECAT_TTS_VOICE
    tts_stage = create_mira_tts(
        voice=voice, rate=tts_rate, volume=tts_volume, pitch=tts_pitch, session_id=session_id
    )
    tts = tts_stage[0]
    tts_provider = "deepgram_tts" if voice in AURA2_GERMAN_VOICES else "edge_tts"

    # Live pedagogical scratchpad processor
    pedagogy_processor = MiraPedagogyProcessor(
        user_id=user_id,
        scenario_id=scenario_id,
        on_board_action=on_board_action,
        emit_reply_notes=False,
    )

    # Build Pipeline
    pipeline_elements = [transport.input()]
    if stt:
        pipeline_elements.extend([stt, transcription_quality])
    pipeline_elements.extend(
        [
            user_aggregator,
            llm,
            pedagogy_processor,
            *tts_stage,
            transport.output(),
            assistant_aggregator,
        ]
    )

    pipeline = Pipeline(pipeline_elements)

    task = PipelineTask(
        pipeline,
        params=PipelineParams(
            audio_in_sample_rate=16000,
            audio_out_sample_rate=24000,
        ),
    )

    def register_provider_error_handler(provider: str, service: FrameProcessor) -> None:
        @service.event_handler("on_error")
        async def on_service_error(_service, error) -> None:
            error_text = getattr(error, "error", str(error))
            _log_pipecat_event(
                "provider_error",
                session_id=session_id,
                provider=provider,
                error_type=type(error).__name__,
                error=str(error_text)[:400],
                turn_id=serializer.current_turn_id,
                level="error",
            )
            try:
                await websocket.send_json(
                    {
                        "type": "provider_error",
                        "provider": provider,
                        "message": "Die Sprachausgabe wurde unterbrochen. Mira stellt die Verbindung wieder her.",
                    }
                )
            except Exception:
                pass

    register_provider_error_handler("deepgram_stt", stt)
    register_provider_error_handler("openrouter_llm", llm)
    register_provider_error_handler(tts_provider, tts)

    @tts.event_handler("on_tts_request")
    async def on_tts_request(_service, context_id: str, text: str) -> None:
        # Record request size and identity only; never persist spoken content.
        _log_pipecat_event(
            "edge_tts_request",
            session_id=session_id,
            context_id=context_id,
            turn_id=serializer.response_turn_id or serializer.current_turn_id,
            text_characters=len(text),
        )

    runner = PipelineRunner(handle_sigint=False)

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(_transport, _ws):
        _log_pipecat_event(
            "client_disconnected",
            session_id=session_id,
            turn_id=serializer.current_turn_id,
            level="warning",
        )
        await task.cancel()

    @task.event_handler("on_pipeline_started")
    async def on_pipeline_started(_task, _frame):
        _log_pipecat_event(
            "pipeline_ready",
            session_id=session_id,
            model=model_name,
            tts_voice=voice,
            tts_provider=tts_provider,
            turn_id=serializer.current_turn_id,
        )
        await websocket.send_json(
            {
                "type": "ready",
                "sample_rate": 24000,
                "model": f"pipecat+{model_name}",
                "provider": "pipecat",
                "session_id": session_id,
                "tts_provider": tts_provider,
                "tts_voice": voice,
            }
        )
        if resume_session and context.messages[-1].get("role") == "user":
            _log_pipecat_event(
                "pending_response_resumed", session_id=session_id,
                turn_id=serializer.current_turn_id,
            )
            await task.queue_frames([LLMRunFrame()])
            return
        if who_starts == "mira" and exam_mode in {"partner", "teacher"} and exam_teil:
            if exam_mode == "partner":
                if exam_teil == 1:
                    starter = (
                        "[The B1 practice has started. Mira, greet your practice partner Sahil in one short German sentence, "
                        "then ask exactly one clear question: 'Was machst du beruflich?']"
                    )
                elif exam_teil == 2:
                    starter = (
                        f"[B1 speaking practice, Teil 2, topic '{exam_topic or 'das Thema'}'. Mira, greet Sahil briefly "
                        "and ask one clear question about his opinion on this topic. Do not ask a second question.]"
                    )
                else:
                    starter = (
                        f"[Teil 3 planning task '{exam_topic or 'Gemeinsam planen'}' begins. Mira, speak first: "
                        "say hello and propose the first item to plan (e.g. date or place) in 1-2 concise German sentences.]"
                    )
            else:
                if exam_teil == 1:
                    starter = (
                        "[The B1 practice has started. Mira, as Sahil's exam-practice coach, greet him briefly "
                        "and ask one clear question to begin his introduction. This is not an official exam.]"
                    )
                elif exam_teil == 2:
                    starter = (
                        f"[B1 speaking practice, Teil 2. Mira, introduce the topic '{exam_topic or 'das Thema'}' "
                        "in one short sentence and invite Sahil to share his first thought. Ask only one prompt.]"
                    )
                else:
                    starter = (
                        f"[B1 speaking practice, Teil 3. Mira, introduce the planning task "
                        f"'{exam_topic or 'die Planungsaufgabe'}' and make one simple opening proposal. "
                        "Leave room for Sahil's ideas; do not plan everything for him.]"
                    )
            await asyncio.sleep(0.4)
            await task.queue_frames([
                LLMMessagesAppendFrame(
                    messages=[{"role": "user", "content": starter}],
                    run_llm=True,
                )
            ])

    try:
        await runner.run(task)
    except asyncio.CancelledError:
        learner_corrections.cancel()
        _log_pipecat_event(
            "session_cancelled",
            session_id=session_id,
            duration_ms=round((time.monotonic() - session_started_at) * 1000),
        )
    except Exception as exc:
        _log_pipecat_event(
            "session_error",
            session_id=session_id,
            error_type=type(exc).__name__,
            error=str(exc)[:600],
            turn_id=serializer.current_turn_id,
            duration_ms=round((time.monotonic() - session_started_at) * 1000),
            level="error",
        )
        logger.exception(
            json.dumps(
                {
                    "event": "session_exception",
                    "session_id": session_id,
                    "error_type": type(exc).__name__,
                },
                separators=(",", ":"),
            )
        )
        await websocket.send_json(
            {
                "type": "error",
                "message": f"Pipecat voice error: {exc}",
            }
        )
