"""The signal and the announcement before a new part of the exam."""

import base64

import numpy as np
import pytest

from app.content.telc_b2_oral import EXAMINER_FALLBACK_VOICE, EXAMINER_VOICE
from app.services.exam import announce
from app.services.exam.topics import teil_title

BEEPS_ONLY = len(announce.beeps()) + len(announce.silence(announce.AFTER_BEEPS_SECS))


def samples(pcm: bytes) -> np.ndarray:
    return np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32767


def quiet_speech(spoken: list[str]):
    async def speak(text: str, voice: str) -> bytes:
        spoken.append(text)
        return (np.full(2400, 0.1) * 32767).astype(np.int16).tobytes()

    return speak


@pytest.mark.asyncio
async def test_the_announcement_beeps_then_speaks_each_phrase_loudly_with_pauses():
    spoken: list[str] = []
    pcm = await announce.announcement_pcm(2, "Diskussion", EXAMINER_VOICE, quiet_speech(spoken))
    assert spoken == ["Achtung.", "Teil zwei.", "Diskussion."]
    assert pcm.startswith(announce.beeps())
    assert np.abs(samples(announce.beeps())).max() == pytest.approx(announce.BEEP_PEAK, abs=0.01)
    voice = samples(pcm[BEEPS_ONLY:])
    assert np.abs(voice).max() == pytest.approx(announce.VOICE_PEAK, abs=0.01)  # seven times louder
    pause = len(announce.silence(announce.PHRASE_GAP_SECS))
    assert len(pcm) == BEEPS_ONLY + 3 * (4800 + pause)


def test_the_silence_around_a_phrase_is_cut_to_a_short_margin():
    quiet = np.full(24_000, 0.001)
    clip = (np.concatenate([quiet, np.full(2400, 0.5), quiet]) * 32767).astype(np.int16).tobytes()
    margin = round(announce.TRIM_MARGIN_SECS * announce.SAMPLE_RATE)
    assert len(announce.trim(clip)) == (2400 + 2 * margin) * 2
    assert announce.trim(bytes(20)) == bytes(20)


def test_the_first_and_the_last_announcement_name_no_teil():
    assert announce.section_phrases(0, "Einander kennenlernen")[1] == "Die mündliche Prüfung beginnt."
    assert announce.section_phrases(announce.END_PART, "Die Prüfung ist beendet") == (
        "Achtung.", "Die Prüfung ist beendet.",
    )


@pytest.mark.asyncio
async def test_the_signal_still_sounds_when_speech_fails():
    async def broken(text: str, voice: str) -> bytes:
        raise RuntimeError("offline")

    pcm = await announce.announcement_pcm(1, "Kontaktaufnahme", EXAMINER_VOICE, broken)
    assert len(pcm) == BEEPS_ONLY


@pytest.mark.parametrize(
    ("level", "teil", "topic", "title"),
    [
        ("B1", 1, None, "Kontaktaufnahme"),
        ("B2", 2, "Vier-Tage-Woche bei vollem Lohnausgleich", "Diskussion"),
        ("B2", 2, None, "Smalltalk unter Kommilitonen"),
    ],
)
def test_the_teil_is_named_after_the_level_and_format_of_the_task(level, teil, topic, title):
    assert teil_title(level, teil, topic) == title


@pytest.mark.asyncio
async def test_a_practice_round_is_announced_by_a_voice_that_is_not_miras(monkeypatch):
    voices: list[str] = []

    async def speak(text: str, voice: str) -> bytes:
        voices.append(voice)
        return b"\x01\x00"

    monkeypatch.setattr(announce, "synthesize_aura2_pcm", speak)
    event = await announce.round_section_event("B1", 3, None, EXAMINER_VOICE)
    assert event["type"] == "exam_section" and event["part"] == 3 and event["title"] == "Gemeinsam planen"
    assert set(voices) == {EXAMINER_FALLBACK_VOICE}
    assert base64.b64decode(event["data"]).startswith(announce.beeps())
