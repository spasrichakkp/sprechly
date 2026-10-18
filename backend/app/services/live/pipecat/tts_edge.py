"""Microsoft Edge neural voices (de-DE-*Neural) as a Pipecat TTS service."""

import asyncio
import io
import time
from collections.abc import AsyncGenerator, Iterator

import edge_tts
import numpy as np
import soundfile
import soxr
from pipecat.frames.frames import ErrorFrame, Frame, TTSAudioRawFrame, TTSStartedFrame
from pipecat.services.tts_service import TTSService, TTSSettings

from app.services.live.pipecat import diagnostics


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
        diagnostics.log_event(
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
            mp3_data = await self._synthesize_mp3(text.strip())
            if not mp3_data:
                raise RuntimeError("Speech provider returned no audio")
            pcm_bytes = mp3_to_mono_pcm16(mp3_data, self._sample_rate)
            # Edge returns a complete MP3 before decoding. Opening Pipecat's
            # audio context before this point starts its 3-second no-audio
            # watchdog while the provider is still synthesizing valid speech.
            if not self.audio_context_available(context_id):
                yield TTSStartedFrame(context_id=context_id)
            chunk_count = 0
            for frame in self._audio_frames(pcm_bytes, context_id):
                chunk_count += 1
                yield frame
            diagnostics.log_event(
                "edge_tts_request_completed",
                session_id=self._mira_session_id,
                context_id=context_id,
                voice=self._voice,
                text_characters=len(text),
                mp3_bytes=len(mp3_data),
                pcm_bytes=len(pcm_bytes),
                audio_chunks=chunk_count,
                duration_ms=round((time.monotonic() - started_at) * 1000, 1),
            )
        except asyncio.CancelledError:
            diagnostics.log_event(
                "edge_tts_request_cancelled",
                session_id=self._mira_session_id,
                context_id=context_id,
            )
            raise
        except Exception as e:
            diagnostics.log_event(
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

    async def _synthesize_mp3(self, text: str) -> bytes:
        """The complete MP3 of one sentence (bounded: Edge can stall)."""
        communicate = edge_tts.Communicate(
            text,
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
        return b"".join(mp3_chunks)

    def _audio_frames(self, pcm_bytes: bytes, context_id: str) -> Iterator[TTSAudioRawFrame]:
        """The PCM in 50 ms frames."""
        sample_rate = self._sample_rate or 24000
        chunk_bytes = max(320, int(sample_rate * 2 * 0.05))
        for start in range(0, len(pcm_bytes), chunk_bytes):
            yield TTSAudioRawFrame(
                audio=pcm_bytes[start : start + chunk_bytes],
                sample_rate=sample_rate,
                num_channels=1,
                context_id=context_id,
            )


def mp3_to_mono_pcm16(mp3_data: bytes, sample_rate: int) -> bytes:
    """Decode an MP3 to 16-bit mono PCM at ``sample_rate``."""
    pcm_data, decoded_rate = soundfile.read(io.BytesIO(mp3_data), dtype="float32", always_2d=True)
    # Edge's MP3 can be stereo, while the websocket protocol here
    # carries mono PCM. Downmix before resampling/serialization so
    # interleaved channels are never misread as extra time samples.
    mono_data = pcm_data.mean(axis=1, dtype=np.float32)
    if decoded_rate != sample_rate:
        mono_data = soxr.resample(mono_data, decoded_rate, sample_rate).astype(np.float32)
    return np.clip(mono_data * 32767, -32768, 32767).astype(np.int16).tobytes()
