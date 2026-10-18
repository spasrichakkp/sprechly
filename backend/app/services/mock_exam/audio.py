"""Hören clips as audio: one voice per speaker, lines joined with short pauses, one WAV.

Aura-2 (Deepgram, the live-call voices) is used when ``DEEPGRAM_API_KEY`` is set,
Edge neural voices otherwise or when Aura fails. The transcript never leaves the
server before the Teil is scored; only the rendered audio does. Clips are kept in a
small in-memory cache (never on disk), so a replay does not synthesise again.
"""

import asyncio
import hashlib
import io
from collections import OrderedDict
from collections.abc import Awaitable, Callable

import numpy as np
import soundfile

from app.core.config import settings
from app.models.mock_exam import MockSection
from app.schemas.mock_exam import HoerenClip
from app.services.live.pipecat.tts import synthesize_aura2_pcm
from app.services.live.pipecat.tts_edge import mp3_to_mono_pcm16
from app.services.mock_exam.calls import MockExamError, log_event
from app.services.speech import edge_mp3

SAMPLE_RATE = 24000
LEAD_IN_SECONDS = 0.6
LINE_PAUSE_SECONDS = 0.45
PARALLEL_LINES = 4
CACHE_SIZE = 16
AUDIO_UNAVAILABLE = "Der Hörtext kann gerade nicht abgespielt werden. Bitte versuche es gleich noch einmal."

AURA_VOICES = {
    "female": ("aura-2-viktoria-de", "aura-2-elara-de", "aura-2-aurelia-de", "aura-2-lara-de"),
    "male": ("aura-2-julius-de",),
}
EDGE_VOICES = {
    "female": ("de-DE-KatjaNeural", "de-DE-AmalaNeural", "de-DE-SeraphinaMultilingualNeural"),
    "male": ("de-DE-ConradNeural", "de-DE-FlorianMultilingualNeural", "de-DE-KillianNeural"),
}

_cache: OrderedDict[str, bytes] = OrderedDict()


def speaker_voices(clip: HoerenClip, voices: dict[str, tuple[str, ...]]) -> dict[str, str]:
    """Each speaker keeps one voice; speakers of the same gender get different voices."""
    chosen: dict[str, str] = {}
    used = {"female": 0, "male": 0}
    for line in clip.lines:
        if line.speaker not in chosen:
            pool = voices[line.voice]
            chosen[line.speaker] = pool[used[line.voice] % len(pool)]
            used[line.voice] += 1
    return chosen


async def _aura_line(text: str, voice: str) -> bytes:
    return await synthesize_aura2_pcm(text, voice)


async def _edge_line(text: str, voice: str) -> bytes:
    mp3, _ = await edge_mp3(text, voice)
    return mp3_to_mono_pcm16(mp3, SAMPLE_RATE)


async def _lines_pcm(
    clip: HoerenClip, voices: dict[str, tuple[str, ...]], speak: Callable[[str, str], Awaitable[bytes]]
) -> list[bytes]:
    chosen = speaker_voices(clip, voices)
    limit = asyncio.Semaphore(PARALLEL_LINES)

    async def one(text: str, voice: str) -> bytes:
        async with limit:
            return await speak(text, voice)

    return list(await asyncio.gather(*(one(line.text, chosen[line.speaker]) for line in clip.lines)))


def _silence(seconds: float) -> bytes:
    return bytes(int(SAMPLE_RATE * seconds) * 2)


def _wav(parts: list[bytes]) -> bytes:
    pcm = _silence(LEAD_IN_SECONDS) + _silence(LINE_PAUSE_SECONDS).join(parts) + _silence(LEAD_IN_SECONDS)
    buffer = io.BytesIO()
    soundfile.write(buffer, np.frombuffer(pcm, dtype=np.int16), SAMPLE_RATE, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


def clip_cache_key(paper_id: str, section: MockSection, index: int, clip: HoerenClip) -> str:
    """One key per clip text: playing it and downloading the audio share the rendered WAV."""
    digest = hashlib.sha256(clip.model_dump_json().encode("utf-8")).hexdigest()[:16]
    return f"{paper_id}:{section.value}:{index}:{digest}"


async def render_clip(cache_key: str, clip: HoerenClip) -> bytes:
    """WAV of the whole clip; raises MockExamError when no voice service answers."""
    if cache_key in _cache:
        _cache.move_to_end(cache_key)
        return _cache[cache_key]
    providers: list[tuple[str, dict[str, tuple[str, ...]], Callable[[str, str], Awaitable[bytes]]]] = []
    if settings.DEEPGRAM_API_KEY:
        providers.append(("aura", AURA_VOICES, _aura_line))
    providers.append(("edge", EDGE_VOICES, _edge_line))
    for name, voices, speak in providers:
        try:
            audio = _wav(await _lines_pcm(clip, voices, speak))
        except Exception as err:  # provider or network: try the next voice service
            log_event("mock_exam_audio_failed", provider=name, error_type=type(err).__name__)
            continue
        _cache[cache_key] = audio
        while len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
        return audio
    raise MockExamError(AUDIO_UNAVAILABLE)
