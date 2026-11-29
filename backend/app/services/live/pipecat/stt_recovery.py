"""Words Deepgram's live preview heard but its final result left out.

A word spoken between two pauses can appear in an interim result and be missing from the
final result for the same audio ("da ich mein … Trainings … mehrfach" came back without
"Trainings", although the interim had it). Only final results reach Mira and the Tafel, so
such words are put back where they were heard.
"""

from deepgram.listen.v1.types import ListenV1Results
from deepgram.listen.v1.types import ListenV1ResultsChannelAlternativesItemWordsItem as Word
from pipecat.services.deepgram.stt import DeepgramSTTService

from app.services.live.pipecat import diagnostics

# A preview word is covered when a final word stands at (about) the same moment.
COVERED_TOLERANCE_SECS = 0.15
# Preview words the recogniser itself doubts stay out.
RESTORE_MIN_CONFIDENCE = 0.5


def dropped_words(final: ListenV1Results, preview: ListenV1Results | None) -> list[Word]:
    """Preview words inside the final result's stretch of audio that it has nothing for."""
    if preview is None or not preview.channel.alternatives or not final.channel.alternatives:
        return []
    kept = final.channel.alternatives[0].words
    end = final.start + final.duration
    return [
        word
        for word in preview.channel.alternatives[0].words
        if word.confidence >= RESTORE_MIN_CONFIDENCE
        and final.start <= (middle := (word.start + word.end) / 2) <= end
        and not any(
            other.start - COVERED_TOLERANCE_SECS <= middle <= other.end + COVERED_TOLERANCE_SECS
            for other in kept
        )
    ]


def with_words(final: ListenV1Results, restored: list[Word]) -> ListenV1Results:
    """The final result with the restored words in spoken order."""
    alternative = final.channel.alternatives[0]
    words = sorted([*alternative.words, *restored], key=lambda word: word.start)
    # An empty final result scores 0, which would discard the restored words as noise.
    confidence = (
        alternative.confidence
        if alternative.words
        else sum(word.confidence for word in restored) / len(restored)
    )
    merged = alternative.model_copy(
        update={
            "words": words,
            "transcript": " ".join(word.punctuated_word or word.word for word in words),
            "confidence": confidence,
        }
    )
    channel = final.channel.model_copy(update={"alternatives": [merged, *final.channel.alternatives[1:]]})
    return final.model_copy(update={"channel": channel})


class MiraDeepgramSTTService(DeepgramSTTService):
    """Deepgram speech recognition that keeps the words its final results drop."""

    def __init__(self, *, session_id: str = "", **kwargs) -> None:
        super().__init__(**kwargs)
        self._mira_session_id = session_id
        self._preview: ListenV1Results | None = None

    async def _on_message(self, message) -> None:
        if isinstance(message, ListenV1Results) and message.channel.alternatives:
            if not message.is_final:
                if message.channel.alternatives[0].transcript:
                    self._preview = message
            else:
                if restored := dropped_words(message, self._preview):
                    message = with_words(message, restored)
                    diagnostics.log_event(
                        "stt_words_restored", session_id=self._mira_session_id, word_count=len(restored)
                    )
                # A preview that already belongs to the next stretch of audio is kept.
                if self._preview and self._preview.start < message.start + message.duration:
                    self._preview = None
        await super()._on_message(message)
