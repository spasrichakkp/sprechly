"""Reading a practice transcript: delivery observations and evidence-text normalisation."""

import re
from typing import Any

from app.schemas.exam import DeliveryObservations


def observe_delivery(transcript: list[dict[str, Any]]) -> DeliveryObservations:
    """Report only fillers and clear English phrases visible in unedited STT."""
    user_turns = [
        turn
        for turn in transcript
        if (turn.get("role") == "user" and not turn.get("edited") and not turn.get("coached"))
    ]
    filler_matches: list[str] = []
    english_matches: list[str] = []
    filler_pattern = re.compile(r"(?<!\w)(?:ähm?|umm+|hm+)(?!\w)", re.IGNORECASE)
    english_pattern = re.compile(
        r"\b(?:i\s+(?:think|mean|don't know|would|want|need|am|have|can)|i'm|"
        r"because|the reason is|for example|in my opinion|it is|it's|there is|"
        r"there are|on the other hand|what i mean is|you know)\b",
        re.IGNORECASE,
    )
    for turn in user_turns:
        text = str(turn.get("content", ""))
        filler_matches.extend(match.group(0) for match in filler_pattern.finditer(text))
        # A short, explicit phrase is evidence of code-switching, not of a learner's thoughts.
        english_matches.extend(match.group(0) for match in english_pattern.finditer(text))
    return DeliveryObservations(
        filler_count=len(filler_matches),
        fillers=filler_matches,
        english_code_switches=list(dict.fromkeys(english_matches)),
        evidence_note=(
            "Nur im erkannten, nicht nachbearbeiteten Transkript sichtbare Wörter. "
            "Sprechpausen und nicht transkribierte Sprache sind daraus nicht erkennbar."
        ),
    )


def normalized_evidence_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()


def quote_text(value: str) -> str:
    """Evidence comparison that ignores punctuation, case and spacing."""
    return normalized_evidence_text(re.sub(r"[^\w\s]", " ", value))
