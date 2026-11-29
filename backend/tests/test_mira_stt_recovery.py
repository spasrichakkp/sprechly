"""A word Deepgram's preview heard must not vanish with an empty or shorter final result."""

import pytest
from deepgram.listen.v1.types import ListenV1Results
from pipecat.frames.frames import InterimTranscriptionFrame, TranscriptionFrame

from app.services.live.pipecat.stt import (
    MiraTranscriptionQualityProcessor,
    _create_mira_deepgram_stt,
)
from app.services.live.pipecat.stt_recovery import dropped_words, with_words


def _result(start: float, duration: float, words: list[tuple[str, float, float, float]], final: bool):
    """words: (word, start, end, confidence)."""
    return ListenV1Results.model_validate({
        "type": "Results", "channel_index": [0, 1], "start": start, "duration": duration, "is_final": final,
        "metadata": {"request_id": "r", "model_uuid": "m",
                     "model_info": {"name": "nova-3", "version": "1", "arch": "nova-3"}},
        "channel": {"alternatives": [{
            "transcript": " ".join(word for word, *_ in words),
            "confidence": 0.99 if words else 0.0,
            "words": [{"word": word.lower(), "punctuated_word": word, "start": begin, "end": end,
                       "confidence": confidence} for word, begin, end, confidence in words],
        }]},
    })


# Traced live: the preview of 19.04 s heard the word, its final result came back empty.
PREVIEW = _result(19.04, 1.0, [("Trainings", 19.30, 19.90, 0.83)], final=False)
EMPTY_FINAL = _result(19.04, 1.5, [], final=True)


def test_an_empty_final_result_gets_the_previewed_word_back_with_its_confidence():
    restored = dropped_words(EMPTY_FINAL, PREVIEW)
    alternative = with_words(EMPTY_FINAL, restored).channel.alternatives[0]

    assert alternative.transcript == "Trainings"
    assert alternative.confidence == pytest.approx(0.83)  # not 0, which would drop it as noise
    assert EMPTY_FINAL.channel.alternatives[0].transcript == ""  # the original is untouched


def test_a_shorter_final_result_gets_only_the_missing_word_in_spoken_order():
    preview = _result(6.0, 2.0, [("entgegen", 6.4, 6.9, 0.99), ("ihren", 6.95, 7.4, 0.9)], final=False)
    final = _result(6.0, 2.0, [("entgegen", 6.42, 6.92, 0.99)], final=True)

    merged = with_words(final, dropped_words(final, preview))

    assert merged.channel.alternatives[0].transcript == "entgegen ihren"


@pytest.mark.parametrize("final", [
    pytest.param(_result(19.04, 1.5, [("Training", 19.28, 19.92, 0.9)], True), id="heard-differently"),
    pytest.param(_result(17.0, 2.0, [], True), id="other-stretch-of-audio"),
])
def test_nothing_is_added_where_the_final_result_has_a_word_or_another_stretch(final):
    assert dropped_words(final, PREVIEW) == []


def test_a_doubtful_preview_word_stays_out():
    doubtful = _result(19.04, 1.0, [("Trainings", 19.30, 19.90, 0.31)], final=False)
    assert dropped_words(EMPTY_FINAL, doubtful) == []
    assert dropped_words(EMPTY_FINAL, None) == []


@pytest.mark.asyncio
async def test_the_recognizer_passes_the_restored_word_on_once(monkeypatch):
    service = _create_mira_deepgram_stt("test-key", session_id="s")
    frames = []

    async def keep(frame, *args):
        frames.append(frame)

    async def ignore(*args, **kwargs): ...

    for name, replacement in (("push_frame", keep), ("emit_stt_usage_metrics", ignore),
                              ("stop_ttfb_metrics", ignore), ("_cancel_ttfb_timeout", ignore)):
        monkeypatch.setattr(service, name, replacement)

    await service._on_message(PREVIEW)
    await service._on_message(EMPTY_FINAL)
    # The preview is used up: a later silent stretch must not repeat the word.
    await service._on_message(_result(19.04, 1.5, [], final=True))

    assert [type(frame) for frame in frames] == [InterimTranscriptionFrame, TranscriptionFrame]
    assert frames[1].text == "Trainings"
    quality = MiraTranscriptionQualityProcessor("s")
    quality._FrameProcessor__started = True
    monkeypatch.setattr(quality, "push_frame", keep)
    monkeypatch.setattr("pipecat.processors.frame_processor.FrameProcessor.process_frame", ignore)
    await quality.process_frame(frames[1], None)
    assert frames[1].text == "Trainings"  # neither marked unsure nor dropped
