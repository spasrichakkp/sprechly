"""The signal before a new part of the exam: three beeps, then the part spoken slowly and loudly.

Deepgram's German voices take no speed setting (the API refuses ``speed``), so the
announcement is slow because each short phrase is spoken on its own with a pause after it.
The browser gets everything as one clip in an ``exam_section`` event.
"""

import asyncio
import base64
from collections.abc import Awaitable, Callable
from typing import Any

import numpy as np
from loguru import logger

from app.content.telc_b2_oral import EXAMINER_FALLBACK_VOICE, EXAMINER_VOICE
from app.services.exam.topics import teil_title
from app.services.live.pipecat.tts import synthesize_aura2_pcm

Synthesize = Callable[[str, str], Awaitable[bytes]]

SAMPLE_RATE = 24_000
PCM_BYTES_PER_SEC = SAMPLE_RATE * 2  # 16-bit mono
BEEPS = ((880, 0.2), (880, 0.2), (1320, 0.45))  # (Hz, seconds)
BEEP_PEAK = 0.5
BEEP_GAP_SECS = 0.12
AFTER_BEEPS_SECS = 0.4
PHRASE_GAP_SECS = 0.75
# Aura-2 pads a short phrase with up to a second of near silence on each side: cut what is quieter
# than this share of the phrase's peak, keeping a margin for soft consonants.
QUIET_SHARE = 0.08
TRIM_MARGIN_SECS = 0.08
FADE_SECS = 0.01  # no click at the start and end of a beep
VOICE_PEAK = 0.72  # the browser plays exam audio 1.35 times louder: this is full level there
NUMBER_WORDS = ("", "eins", "zwei", "drei")
WARMUP_PART = 0
END_PART = 4


def examiner_voice(mira_voice: str | None) -> str:
    """The examiner never speaks with Mira's voice."""
    return EXAMINER_FALLBACK_VOICE if mira_voice == EXAMINER_VOICE else EXAMINER_VOICE


def silence(secs: float) -> bytes:
    return bytes(round(secs * SAMPLE_RATE) * 2)


def beeps() -> bytes:
    chunks = []
    for hertz, secs in BEEPS:
        time = np.arange(round(secs * SAMPLE_RATE)) / SAMPLE_RATE
        fade = np.minimum(1.0, np.minimum(time, time[::-1]) / FADE_SECS)
        tone = np.sin(2 * np.pi * hertz * time) * fade * BEEP_PEAK
        chunks += [(tone * 32767).astype(np.int16).tobytes(), silence(BEEP_GAP_SECS)]
    return b"".join(chunks)


def trim(pcm: bytes) -> bytes:
    """int16 PCM without the near silence before and after the speech."""
    samples = np.abs(np.frombuffer(pcm, dtype=np.int16).astype(np.float32))
    if not samples.size or not samples.max():
        return pcm
    voiced = np.flatnonzero(samples >= QUIET_SHARE * samples.max())
    margin = round(TRIM_MARGIN_SECS * SAMPLE_RATE)
    return pcm[max(0, voiced[0] - margin) * 2:(voiced[-1] + 1 + margin) * 2]


def loud(pcm: bytes) -> bytes:
    """int16 PCM raised (or lowered) so that its loudest sample is at ``VOICE_PEAK``."""
    samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
    peak = float(np.abs(samples).max(initial=0))
    if not peak:
        return pcm
    return (samples * (VOICE_PEAK * 32767 / peak)).astype(np.int16).tobytes()


def section_phrases(part: int, title: str) -> tuple[str, ...]:
    if part == END_PART:
        number: tuple[str, ...] = ()
    elif part == WARMUP_PART:
        number = ("Die mündliche Prüfung beginnt.",)
    else:
        number = (f"Teil {NUMBER_WORDS[part]}.",)
    return ("Achtung.", *number, f"{title}.")


async def announcement_pcm(part: int, title: str, voice: str, synthesize: Synthesize | None = None) -> bytes:
    """The beeps and the announcement of a part; the beeps alone if speech fails."""
    synthesize = synthesize or synthesize_aura2_pcm
    try:
        clips = await asyncio.gather(*(synthesize(phrase, voice) for phrase in section_phrases(part, title)))
    except Exception as err:  # noqa: BLE001 - the signal and the screen still announce the part
        logger.warning(f"[ExamAnnouncement] speech failed: {type(err).__name__}")
        clips = []
    pause = silence(PHRASE_GAP_SECS)
    spoken = (chunk for clip in clips for chunk in (loud(trim(clip)), pause))
    return b"".join([beeps(), silence(AFTER_BEEPS_SECS), *spoken])


def section_event(part: int, title: str, pcm: bytes) -> dict[str, Any]:
    return {"type": "exam_section", "part": part, "title": title, "data": base64.b64encode(pcm).decode("ascii")}


async def round_section_event(level: str, teil: int, topic: str | None, mira_voice: str | None) -> dict[str, Any]:
    """The announcement that opens a single practice round."""
    title = teil_title(level, teil, topic)
    return section_event(teil, title, await announcement_pcm(teil, title, examiner_voice(mira_voice)))
