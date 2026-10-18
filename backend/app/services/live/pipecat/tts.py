"""Mira's voice: Deepgram Aura-2 (with output gain) or a Microsoft Edge neural voice."""

import io
from collections.abc import AsyncGenerator
from typing import Any

import numpy as np
import soundfile
from pipecat.frames.frames import ErrorFrame, Frame, TTSAudioRawFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.services.deepgram.tts import DeepgramTTSService
from websockets.protocol import State

from app.core.config import settings
from app.services.live.pipecat import diagnostics
from app.services.live.pipecat.tts_edge import MiraEdgeTTSService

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

        diagnostics.log_event(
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
            diagnostics.log_event(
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


async def synthesize_aura2_pcm(text: str, voice: str) -> bytes:
    """16-bit mono PCM at 24 kHz in the live Aura-2 voice, with the live output gain."""
    import httpx

    async with httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=10.0)) as client:
        response = await client.post(
            "https://api.deepgram.com/v1/speak",
            params={"model": voice, "encoding": "linear16", "sample_rate": 24000, "container": "none"},
            headers={"Authorization": f"Token {settings.DEEPGRAM_API_KEY}"},
            json={"text": text},
        )
        response.raise_for_status()
    return apply_output_gain(response.content, AURA2_OUTPUT_GAIN)


async def synthesize_aura2_wav(text: str, voice: str) -> bytes:
    """Render a replay clip with the live Aura-2 voice and output gain."""
    pcm = await synthesize_aura2_pcm(text, voice)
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
