"""Decide what the Tafel shows for a learner's finished turn.

A sentence built the way a telc candidate builds it gets its mistakes marked (``fix``);
any other faulty or clumsy turn gets a short, natural version instead (``rewrite``);
a correct one gets nothing. Runs beside the voice pipeline (never on its critical
path). Mira's own reply is not analysed: the Tafel is about what *the learner* said.
"""

import json
import re
import unicodedata
from collections import Counter
from enum import StrEnum

from loguru import logger
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from app.core.config import settings
from app.schemas.tafel import (
    MAX_FIXES,
    MAX_TIP_CHARS,
    CorrectionKind,
    LiveCorrection,
    LiveErrorCategory,
    LiveErrorFix,
)
from app.services.llm.openrouter import complete_json, open_client
from app.services.tafel.prompt import check_messages

# The analyser checks at most this many characters at once (one Tafel card).
MAX_SENTENCE_CHARS = 400

# When marking mistakes stops being useful, whatever the model decided:
MANY_FIXES = 4  # this many mistakes or more ...
WORDS_PER_FIX = 4  # ... and more than one in every four words
NEW_WORDS_MIN = 3  # or at least this many words the learner did not say ...
NEW_WORDS_SHARE = 0.4  # ... making up more than this share of their length

# A version that takes this many longer words from what was said to the learner, none of
# which they said themselves, puts ideas in their mouth (one may be a misheard word).
BORROWED_WORDS_MIN = 2
BORROWED_WORD_LETTERS = 5


class _Verdict(StrEnum):
    OK = "ok"
    CORRECT = "correct"
    BETTER = "better"


class _TurnCheck(BaseModel):
    verdict: _Verdict
    corrected: str = ""
    fixes: list[LiveErrorFix] = Field(default_factory=list, max_length=MAX_FIXES)
    better: str = ""
    tip: str = ""

    @model_validator(mode="before")
    @classmethod
    def _fixes_only_when_correcting(cls, value: object) -> object:
        """A mistake list sent along with another verdict is never shown, so never checked."""
        if not isinstance(value, dict):
            return value
        verdict = str(value.get("verdict", "")).strip().lower()
        fixes = value.get("fixes")
        kept = fixes[:MAX_FIXES] if verdict == _Verdict.CORRECT and isinstance(fixes, list) else []
        return {**value, "verdict": verdict, "fixes": kept}

    @field_validator("corrected", "better", "tip", mode="before")
    @classmethod
    def _text_or_empty(cls, value: object) -> str:
        return value.strip() if isinstance(value, str) else ""


def fold_text(text: str) -> str:
    """Compare ignoring case, punctuation and loanword accents (é), keeping ä/ö/ü/ß."""
    letters = "".join(
        c if c in "äöüß" else "".join(
            d for d in unicodedata.normalize("NFKD", c) if not unicodedata.combining(d)
        )
        for c in unicodedata.normalize("NFC", text.lower())
    )
    return " ".join(re.sub(r"[^\w\s]", " ", letters).split())


def _without_repeats(text: str) -> str:
    """``fold_text`` with stutters collapsed: "ich ich würde" says the same as "ich würde"."""
    words = fold_text(text).split()
    return " ".join(word for index, word in enumerate(words) if not index or word != words[index - 1])


def _contains_fragment(sentence: str, fragment: str) -> bool:
    needle = fold_text(fragment)
    return bool(needle) and f" {needle} " in f" {fold_text(sentence)} "


def _is_mistake(learner_text: str, fix: LiveErrorFix, spoken: bool) -> bool:
    """Quoted from the learner, a real change, and (when spoken) not the transcriber's spelling."""
    if spoken and fix.category is LiveErrorCategory.SPELLING:
        return False
    return _contains_fragment(learner_text, fix.wrong) and _without_repeats(fix.wrong) != _without_repeats(fix.right)


def _keeps_learner_sentence(learner_text: str, corrected: str, fixes: list[LiveErrorFix]) -> bool:
    """Whether the corrected text is still the learner's own sentence with local fixes."""
    if any(fix.category is LiveErrorCategory.CLAUSE_STRUCTURE for fix in fixes):
        return False
    said = fold_text(learner_text).split()
    if len(fixes) >= MANY_FIXES and len(fixes) * WORDS_PER_FIX > len(said):
        return False
    added = sum((Counter(fold_text(corrected).split()) - Counter(said)).values())
    return added < NEW_WORDS_MIN or added <= NEW_WORDS_SHARE * len(said)


def _rewrite(learner_text: str, better: str, tip: str) -> LiveCorrection | None:
    if not better or _without_repeats(better) == _without_repeats(learner_text):
        return None
    return LiveCorrection(
        kind=CorrectionKind.REWRITE,
        original=learner_text,
        corrected=better,
        tip=tip[:MAX_TIP_CHARS],
    )


def _judged(learner_text: str, check: _TurnCheck, spoken: bool) -> LiveCorrection | None:
    if check.verdict is _Verdict.OK:
        return None
    if check.verdict is _Verdict.BETTER:
        return _rewrite(learner_text, check.better, check.tip)
    fixes = [fix for fix in check.fixes if _is_mistake(learner_text, fix, spoken)]
    if not fixes or not check.corrected or _without_repeats(check.corrected) == _without_repeats(learner_text):
        return None
    if not _keeps_learner_sentence(learner_text, check.corrected, fixes):
        # A "correct" verdict comes without a tip: its first explanation is the reason shown.
        return _rewrite(learner_text, check.better or check.corrected, check.tip or fixes[0].explanation)
    return LiveCorrection(original=learner_text, corrected=check.corrected, fixes=fixes)


def _borrows_context(learner_text: str, corrected: str, said_before: str) -> bool:
    added = set(fold_text(corrected).split()) - set(fold_text(learner_text).split())
    borrowed = added & set(fold_text(said_before).split())
    return sum(len(word) >= BORROWED_WORD_LETTERS for word in borrowed) >= BORROWED_WORDS_MIN


def should_check_learner_turn(text: str) -> bool:
    """Skip one-word answers, hearing checks and internal bracketed prompts."""
    stripped = text.strip()
    if not stripped or (stripped.startswith("[") and stripped.endswith("]")):
        return False
    return len(re.findall(r"[A-Za-zÄÖÜäöüß]+", stripped)) >= 3


async def analyze_learner_turn(
    learner_text: str,
    api_key: str | None,
    *,
    level: str = "B1",
    spoken: bool = False,
    said_before: str = "",
) -> LiveCorrection | None:
    """Return the Tafel card for a turn, or None when there is nothing to show or no answer.

    ``level`` is the exam the learner trains for, ``spoken`` marks speech-recognition
    text and ``said_before`` (what they were answering) helps read their meaning.
    Retries once on malformed output, and once without ``said_before`` when the answer
    borrowed from it. Any provider failure yields None: the Tafel stays silent rather
    than showing a guess. ``api_key`` is the learner's own
    OpenRouter key; without one there is no check.
    """
    learner_text = learner_text.strip()[:MAX_SENTENCE_CHARS]
    if not api_key or not should_check_learner_turn(learner_text):
        return None
    messages = check_messages(learner_text, level=level, spoken=spoken, said_before=said_before)

    for attempt in range(2):
        try:
            async with open_client(20.0) as client:
                content = await complete_json(
                    client,
                    model=settings.MIRA_TAFEL_MODEL,
                    api_key=api_key,
                    max_tokens=1800,
                    messages=messages,
                )
            card = _judged(learner_text, _TurnCheck.model_validate(json.loads(content)), spoken)
            if card and _borrows_context(learner_text, card.corrected, said_before):
                logger.bind(mira_voice=True).info(
                    json.dumps({"event": "live_correction_borrowed_context", "attempt": attempt + 1})
                )
                said_before = ""
                messages = check_messages(learner_text, level=level, spoken=spoken, said_before=said_before)
                continue
            return card
        except (ValidationError, json.JSONDecodeError, KeyError, IndexError) as err:
            logger.bind(mira_voice=True).warning(
                json.dumps({"event": "live_correction_schema_mismatch", "attempt": attempt + 1,
                            "error_type": type(err).__name__})
            )
        except Exception as err:  # provider/network: fall back to no correction
            logger.bind(mira_voice=True).warning(
                json.dumps({"event": "live_correction_unavailable",
                            "error_type": type(err).__name__})
            )
            return None
    return None
