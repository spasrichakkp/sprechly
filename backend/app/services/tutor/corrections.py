"""Rules that keep correction explanations consistent with the correction itself."""

from __future__ import annotations

import re

from app.schemas.tutor import CorrectionItem

_QUOTED = re.compile(r"[\"'„“‚‘»«]([^\"'„“‚‘»«]{2,60})[\"'“”‘’»«]")


def _word_set(text: str) -> set[str]:
    return {word.casefold() for word in re.findall(r"[^\W\d_]+", text)}


def consistent_reason(original: str, corrected: str, reason: str) -> str:
    """Drop explanation sentences that recommend a different form than the correction.

    The free typed-turn model once explained 'mit meinem Freund' with "daher 'meinen'",
    teaching the wrong ending. A quoted word that is neither in the learner's text nor
    in the correction, but shares its stem with a corrected word, contradicts the fix.
    """
    known = _word_set(original) | _word_set(corrected)
    corrected_words = [w for w in _word_set(corrected) if len(w) >= 4]

    def contradicts(sentence: str) -> bool:
        for quote in _QUOTED.findall(sentence):
            for word in _word_set(quote):
                if len(word) < 4 or word in known:
                    continue
                if any(c[:4] == word[:4] for c in corrected_words):
                    return True
        return False

    sentences = [part for part in re.split(r"(?<=[.!?;])\s+", reason.strip()) if part]
    kept = [part for part in sentences if not contradicts(part)]
    if len(kept) == len(sentences):
        return reason
    if not kept:
        return f"Richtig ist: {corrected}."
    text = " ".join(kept)
    return text[:-1] + "." if text.endswith(";") else text


def detect_common_mistakes(text: str) -> list[CorrectionItem]:
    """Rule checks for frequent B1 mistakes (case after prepositions, verb-final order, Sie)."""
    corrections: list[CorrectionItem] = []
    cleaned = text.strip()
    lower = cleaned.lower()

    # Check 1: 'warten auf' takes Accusative, not Dative
    if "warte auf dem" in lower or "warten auf dem" in lower:
        corrections.append(
            CorrectionItem(
                original="warte auf dem",
                corrected="warte auf den",
                reason="Die Präposition 'auf' mit 'warten' verlangt immer den Akkusativ (maskulin: der -> den).",
                category="case",
                retry_question="Kannst du sagen: 'Ich warte auf _____ (der Vermieter)' im Akkusativ?"
            )
        )

    # Check 2: 'interessieren für' takes Accusative
    if "interessiere mich an" in lower or "interessiere für dem" in lower:
        corrections.append(
            CorrectionItem(
                original=cleaned,
                corrected=cleaned.replace("interessiere mich an", "interessiere mich für").replace("für dem", "für die"),
                reason="Das reflexive Verb 'sich interessieren' verlangt die Präposition 'für' + Akkusativ.",
                category="preposition",
                retry_question="Probiere noch einmal: 'Ich interessiere mich _____ (die Wohnung)'."
            )
        )

    # Check 3: 'weil' verb order (verb should be at end)
    weil_match = re.search(r"weil\s+([a-zA-ZäöüÄÖÜß]+)\s+(bin|habe|arbeite|wohne)\s+([^.!?]+)", cleaned, re.IGNORECASE)
    if weil_match:
        subj, verb, rest = weil_match.groups()
        reordered = f"weil {subj} {rest.strip()} {verb}"
        corrections.append(
            CorrectionItem(
                original=weil_match.group(0),
                corrected=reordered,
                reason="Im Nebensatz mit 'weil' wandert das konjugierte Verb an das Satzende (Verb-Letzt-Stellung).",
                category="word_order",
                retry_question=f"Versuche es mit dem Verb am Ende: '{reordered}'."
            )
        )

    # Check 4: Dative plural missing -n (e.g. mit die Kollegen -> mit den Kollegen)
    if "mit die kollegen" in lower or "mit der kollegen" in lower:
        corrections.append(
            CorrectionItem(
                original="mit die Kollegen",
                corrected="mit den Kollegen",
                reason="Die Präposition 'mit' verlangt immer den Dativ (Plural: den + -n).",
                category="case",
                retry_question="Kannst du den Satz mit 'mit den Kollegen' wiederholen?"
            )
        )

    # Check 5: Formal address capitalized 'Sie/Ihnen/Ihr'
    if "wie geht es ihnen?" in lower or "können sie mir helfen" in lower:
        if " ihnen?" in cleaned or " sie " in cleaned:
            corrections.append(
                CorrectionItem(
                    original=cleaned,
                    corrected=cleaned.replace("ihnen", "Ihnen").replace("sie", "Sie"),
                    reason="Das formelle 'Sie' und 'Ihnen' wird im Deutschen immer großgeschrieben.",
                    category="register",
                    retry_question="Achte auf die Großschreibung der Höflichkeitsform: 'Wie geht es Ihnen?'"
                )
            )

    return corrections
