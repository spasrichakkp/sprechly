"""Speech recognition (Deepgram Nova-3): confidence checks and when a learner turn starts."""

import re
from dataclasses import dataclass
from typing import Any

from pipecat.frames.frames import Frame, InterimTranscriptionFrame, TranscriptionFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.turns.user_start.transcription_user_turn_start_strategy import (
    TranscriptionUserTurnStartStrategy,
)

from app.services.learner.identity import DEFAULT_LEARNER_NAME
from app.services.live.pipecat import diagnostics

TRANSCRIPTION_RETRY_MARKER = "<MIRA_AUDIO_UNCLEAR>"

# Silence before VAD reports "stopped speaking". Each stop also makes Deepgram
# finalize the segment, so Pipecat's 0.2 s chopped a learner's long answer at
# every short hesitation (13 segments for one answer in a real call).
VAD_STOP_SECS = 0.6

# Words Deepgram heard but is unsure about stay in the turn, wrapped in these
# markers: Mira understands them as best she can and they are never corrected.
UNSURE_START = "<MIRA_UNSURE>"
UNSURE_END = "</MIRA_UNSURE>"


# Learner speech with an accent routinely scores 0.55-0.85 on Nova-3 while the
# words are right; rejecting there made Mira ask for repeats on ~1 turn in 4.
MIN_TRANSCRIPTION_CONFIDENCE = 0.5


MIN_MEAN_WORD_CONFIDENCE = 0.5


WEAK_WORD_CONFIDENCE = 0.3


# Below this a segment is noise or gibberish and is dropped. Between this and
# the gates above it is kept as unsure: dropping a whole 50-second answer for
# one unclear segment forced learners to repeat everything.
NOISE_SEGMENT_CONFIDENCE = 0.3


@dataclass(frozen=True)
class LearnerTurnText:
    """One finished learner turn with the speech-recognition markers resolved."""

    text: str
    unclear: bool  # nothing usable was heard: Mira asks for a repeat
    partly_unsure: bool  # some words may be misheard: no Tafel check


def learner_turn_text(content: str) -> LearnerTurnText:
    """Strip the markers and decide whether the turn needs repeating at all."""
    partly_unsure = TRANSCRIPTION_RETRY_MARKER in content or UNSURE_START in content
    text = content
    for marker in (TRANSCRIPTION_RETRY_MARKER, UNSURE_START, UNSURE_END):
        text = text.replace(marker, " ")
    text = re.sub(r"\s+", " ", text).strip()
    return LearnerTurnText(text=text, unclear=partly_unsure and not text, partly_unsure=partly_unsure)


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


def _create_mira_deepgram_stt(
    api_key: str,
    topic: str | None = None,
    learner_name: str = DEFAULT_LEARNER_NAME,
    session_id: str = "",
):
    """Build German Nova-3 with raw speech forms and exam-specific vocabulary."""
    from app.services.live.pipecat.stt_recovery import MiraDeepgramSTTService

    return MiraDeepgramSTTService(
        session_id=session_id,
        api_key=api_key,
        # Pipecat's 0.35 s Deepgram value assumes VAD stop_secs 0.2; ours is longer.
        ttfs_p99_latency=0.35 + VAD_STOP_SECS - 0.2,
        encoding="linear16",
        channels=1,
        sample_rate=16000,
        settings=MiraDeepgramSTTService.Settings(
            language="de",
            model="nova-3",
            interim_results=True,
            punctuate=True,
            smart_format=False,
            dictation=False,
            # Learners pause between words while they think; a 300 ms endpoint
            # cut one answer into a dozen short segments.
            endpointing=500,
            keyterm=[
                "Mira",
                learner_name,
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
    """Mark uncertain STT segments, drop noise, and track privacy-safe confidence stats."""

    def __init__(self, session_id: str):
        super().__init__()
        self.session_id = session_id
        self._turn_confidences: list[float] = []
        self._unsure_segments = 0
        self._dropped_segments = 0

    def begin_turn(self) -> None:
        self._turn_confidences.clear()
        self._unsure_segments = 0
        self._dropped_segments = 0

    def finish_turn(self) -> dict[str, Any]:
        scores = self._turn_confidences
        result = {
            "segments": len(scores),
            "mean_confidence": round(sum(scores) / len(scores), 3) if scores else None,
            "unsure_segments": self._unsure_segments,
            "dropped_segments": self._dropped_segments,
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
                    dropped = confidence < NOISE_SEGMENT_CONFIDENCE
                    if dropped:
                        self._dropped_segments += 1
                        frame.text = TRANSCRIPTION_RETRY_MARKER
                    else:
                        self._unsure_segments += 1
                        frame.text = f"{UNSURE_START}{frame.text.strip()}{UNSURE_END}"
                    diagnostics.log_event(
                        "stt_low_confidence_segment",
                        session_id=self.session_id,
                        confidence=round(confidence, 3),
                        uncertain_word_count=weak_words,
                        mean_word_confidence=mean_word_confidence,
                        action="dropped" if dropped else "kept_unsure",
                        level="warning",
                    )
        await self.push_frame(frame, direction)
