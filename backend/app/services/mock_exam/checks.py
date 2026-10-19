"""Does a generated Teil follow the telc format? One problem string, or None.

The generator's JSON is rejected (and retried with the problem as feedback) when the
counts, answer letters, gap markers or text lengths do not match ``content/telc_written``.
Lengths are checked loosely (the model is told the exact range), counts exactly. Every
Teil is also checked for plans or deadlines in a year that has already passed and for
items that copy the words that answer them (``copying.py``).
"""

import re
from collections.abc import Callable, Sequence

from pydantic import BaseModel

from app.content.telc_written import GENERATION, SECTIONS
from app.models.mira import ExamLevel
from app.models.mock_exam import MockSection
from app.schemas.mock_exam import (
    HoerenContent,
    Lesen1Content,
    Lesen2Content,
    Lesen3Content,
    SchreibenContent,
    Sprachbausteine1Content,
    Sprachbausteine2Content,
)
from app.services.mock_exam.calls import log_event
from app.services.mock_exam.copying import copy_problem

_WORD = re.compile(r"[0-9A-Za-zÄÖÜäöüß]+(?:[-'’][0-9A-Za-zÄÖÜäöüß]+)*")
_GAP = re.compile(r"\[(\d{1,2})\]")
_SHORT = 0.6  # a text may be this much shorter than the minimum …
_LONG = 1.6  # … or this much longer than the maximum before it is rejected

# A past year is stale when it is a deadline ("bis 2025", "ab 2025", up to DEADLINE_WINDOW words
# before it: "bis Ende 2025") or shares a sentence with a plan verb ("2025 soll …"), unless it
# directly follows "seit"/"von" ("Seit 2019 wird …" describes the past).
_YEAR = re.compile(r"\b(1[89]\d{2}|2\d{3})\b")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n+")
DEADLINE_WORDS = frozenset({"bis", "ab"})
DEADLINE_WINDOW = 3
PLAN_WORDS = frozenset({"plant", "planen", "geplant", "soll", "sollen", "wird", "werden"})
PAST_WORDS = frozenset({"seit", "von"})


def word_count(text: str) -> int:
    return len(_WORD.findall(text))


def _count(label: str, items: Sequence[object], expected: int) -> str | None:
    return None if len(items) == expected else f"{label}: expected exactly {expected}, got {len(items)}"


def _length(label: str, text: str, words: tuple[int, int]) -> str | None:
    low, high = words
    count = word_count(text)
    if count < low * _SHORT or count > high * _LONG:
        return f"{label} has {count} words; write {low}–{high} words"
    return None


def _letters(label: str, answers: Sequence[str], allowed: str) -> str | None:
    wrong = [answer for answer in answers if answer not in allowed]
    return f"{label}: answers must be one of {', '.join(allowed)} (got {', '.join(wrong)})" if wrong else None


def _distinct(label: str, values: Sequence[str]) -> str | None:
    folded = [value.strip().casefold() for value in values]
    return f"{label} must all be different" if len(set(folded)) != len(folded) else None


def _not_uniform(label: str, answers: Sequence[str]) -> str | None:
    return f"{label}: the right answers must not all be the same letter" if len(set(answers)) < 2 else None


def _gaps(text: str, numbers: range) -> str | None:
    found = [int(number) for number in _GAP.findall(text)]
    if found != list(numbers):
        return (
            f"the text must contain the gap markers [{numbers.start}] … [{numbers.stop - 1}] exactly once each "
            f"and in order (found {found})"
        )
    return None


def _first(*problems: str | None) -> str | None:
    return next((problem for problem in problems if problem), None)


def _lesen_1(content: Lesen1Content, level: ExamLevel) -> str | None:
    words = GENERATION[level][MockSection.LESEN_1]["words"]
    answers = [text.answer for text in content.texts]
    return _first(
        _count("headlines", content.headlines, 10),
        _count("texts", content.texts, 5),
        _distinct("headlines", content.headlines),
        _letters("texts", answers, SECTIONS[MockSection.LESEN_1]["answers"]),
        _distinct("the headline letters used as answers", answers),
        *(_length(f"text {index}", text.text, words) for index, text in enumerate(content.texts, start=1)),
    )


def _lesen_2(content: Lesen2Content, level: ExamLevel) -> str | None:
    answers = [question.answer for question in content.questions]
    return _first(
        _count("questions", content.questions, 5),
        *(_count(f"options of question {i}", q.options, 3) for i, q in enumerate(content.questions, start=6)),
        *(_distinct(f"options of question {i}", q.options) for i, q in enumerate(content.questions, start=6)),
        _letters("questions", answers, "abc"),
        _not_uniform("questions", answers),
        _length("the article", content.text, GENERATION[level][MockSection.LESEN_2]["words"]),
    )


def _lesen_3(content: Lesen3Content, level: ExamLevel) -> str | None:
    spec = GENERATION[level][MockSection.LESEN_3]
    answers = [situation.answer for situation in content.situations]
    matched = [answer for answer in answers if answer != "x"]
    low, high = spec["no_match"]
    no_match = len(answers) - len(matched)
    return _first(
        _count("situations", content.situations, 10),
        _count("ads", content.ads, 12),
        _letters("situations", answers, SECTIONS[MockSection.LESEN_3]["answers"]),
        _distinct("the ad letters used as answers", matched),
        None if low <= no_match <= high else f"between {low} and {high} situations must have the answer x (got {no_match})",
        *(_length(f"ad {chr(97 + i)}", ad.text, spec["words"]) for i, ad in enumerate(content.ads)),
    )


def _sprachbausteine_1(content: Sprachbausteine1Content, level: ExamLevel) -> str | None:
    answers = [gap.answer for gap in content.gaps]
    return _first(
        _count("gaps", content.gaps, 10),
        _gaps(content.text, range(21, 31)),
        *(_count(f"options of gap {i}", g.options, 3) for i, g in enumerate(content.gaps, start=21)),
        *(_distinct(f"options of gap {i}", g.options) for i, g in enumerate(content.gaps, start=21)),
        _letters("gaps", answers, "abc"),
        _not_uniform("gaps", answers),
        _length("the letter", content.text, GENERATION[level][MockSection.SPRACHBAUSTEINE_1]["words"]),
    )


def _sprachbausteine_2(content: Sprachbausteine2Content, level: ExamLevel) -> str | None:
    answers = [gap.answer for gap in content.gaps]
    return _first(
        _count("words", content.words, 15),
        _count("gaps", content.gaps, 10),
        _distinct("words", content.words),
        _gaps(content.text, range(31, 41)),
        _letters("gaps", answers, SECTIONS[MockSection.SPRACHBAUSTEINE_2]["answers"]),
        _distinct("the word letters used as answers", answers),
        _length("the text", content.text, GENERATION[level][MockSection.SPRACHBAUSTEINE_2]["words"]),
    )


def _hoeren(section: MockSection) -> Callable[[HoerenContent, ExamLevel], str | None]:
    spec = SECTIONS[section]

    def check(content: HoerenContent, level: ExamLevel) -> str | None:
        words = GENERATION[level][section]["words"]
        answers = [statement.answer for statement in content.statements]
        speakers = {line.speaker for clip in content.clips for line in clip.lines}
        voices = {line.voice for clip in content.clips for line in clip.lines}
        return _first(
            _count("clips", content.clips, spec["clips"]),
            _count("statements", content.statements, spec["items"]),
            None if {"r", "f"} <= set(answers) else "statements: use both richtig (r) and falsch (f)",
            None if spec["clips"] > 1 or (len(speakers) >= 2 and len(voices) == 2)
            else "the interview needs two speakers, one female and one male voice",
            *(
                _length(f"clip {index}", " ".join(line.text for line in clip.lines), words)
                for index, clip in enumerate(content.clips, start=1)
            ),
        )

    return check


def _schreiben(content: SchreibenContent, level: ExamLevel) -> str | None:
    tasks = GENERATION[level][MockSection.SCHREIBEN]["tasks"]
    return _first(
        _count("tasks", content.tasks, tasks),
        *(_count(f"Leitpunkte of task {i}", task.leitpunkte, 4) for i, task in enumerate(content.tasks, start=1)),
    )


_CHECKS: dict[MockSection, Callable[..., str | None]] = {
    MockSection.LESEN_1: _lesen_1,
    MockSection.LESEN_2: _lesen_2,
    MockSection.LESEN_3: _lesen_3,
    MockSection.SPRACHBAUSTEINE_1: _sprachbausteine_1,
    MockSection.SPRACHBAUSTEINE_2: _sprachbausteine_2,
    MockSection.HOEREN_1: _hoeren(MockSection.HOEREN_1),
    MockSection.HOEREN_2: _hoeren(MockSection.HOEREN_2),
    MockSection.HOEREN_3: _hoeren(MockSection.HOEREN_3),
    MockSection.SCHREIBEN: _schreiben,
}


def _strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _strings(item)]
    if isinstance(value, list):
        return [text for item in value for text in _strings(item)]
    return []


def _stale_year(sentence: str, year: int) -> int | None:
    folded = sentence.casefold()
    plan = bool(PLAN_WORDS & set(_WORD.findall(folded)))
    for match in _YEAR.finditer(folded):
        stated = int(match.group())
        if stated >= year:
            continue
        before = _WORD.findall(folded[: match.start()])[-DEADLINE_WINDOW:]
        if DEADLINE_WORDS & set(before):
            return stated
        if plan and not (before and before[-1] in PAST_WORDS):
            return stated
    return None


def stale_year_problem(content: BaseModel, year: int) -> str | None:
    """A plan, deadline or forecast for a year that has already passed (seen: "bis 2025" in 2026)."""
    for text in _strings(content.model_dump()):
        for sentence in _SENTENCE_END.split(text):
            stated = _stale_year(sentence, year)
            if stated is not None:
                log_event("mock_exam_stale_year", year=year, stated=stated, sentence=sentence[:160])
                return (
                    f'"{sentence.strip()[:160]}" plans or forecasts something for {stated}, which is already past '
                    f"(it is {year} now); use a later year or relative time (\"nächstes Jahr\", \"bis Ende des Jahres\")"
                )
    return None


def content_problem(section: MockSection, level: ExamLevel, content: BaseModel, year: int | None = None) -> str | None:
    """The first problem of a Teil: format, then (with the paper's ``year``) stale dates, then copied wording.

    Checked in that order and lazily, so a Teil with the wrong counts is not also logged as copying.
    """
    checks: tuple[Callable[[], str | None], ...] = (
        lambda: _CHECKS[section](content, level),
        lambda: stale_year_problem(content, year) if year else None,
        lambda: copy_problem(section, content),
    )
    return next((problem for check in checks if (problem := check())), None)
