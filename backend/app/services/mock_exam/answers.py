"""Tidy a generator reply before validation, and describe a schema mismatch usefully.

Models often give an answer as the text it stands for ("Arbeitsvertrag", "c) obwohl")
instead of its letter, and letter counting slips past "j". The server maps such an answer
to its letter; the Sprachbausteine 2 prompt asks for the word itself for that reason.
"""

import re
from collections.abc import Callable
from typing import Any

from pydantic import ValidationError

from app.content.telc_written import LETTERS, SECTIONS
from app.models.mock_exam import MockSection

_LETTER_FIRST = re.compile(r"^([a-o])\s*[).:\-]\s*\S")


def _titles(items: Any) -> list[Any]:
    return [item.get("title") if isinstance(item, dict) else item for item in items or []]


# Teil → (field with the items, the choices every item shares; None = each item's own "options")
_CHOICES: dict[MockSection, tuple[str, Callable[[dict[str, Any]], Any] | None]] = {
    MockSection.LESEN_1: ("texts", lambda data: data.get("headlines")),
    MockSection.LESEN_2: ("questions", None),
    MockSection.LESEN_3: ("situations", lambda data: _titles(data.get("ads"))),
    MockSection.SPRACHBAUSTEINE_1: ("gaps", None),
    MockSection.SPRACHBAUSTEINE_2: ("gaps", lambda data: data.get("words")),
}


def _letter(answer: str, choices: list[Any]) -> str | None:
    wanted = answer.strip().casefold()
    texts = [str(choice).strip().casefold() for choice in choices]
    if wanted in texts and texts.index(wanted) < len(LETTERS):
        return LETTERS[texts.index(wanted)]
    match = _LETTER_FIRST.match(wanted)
    return match.group(1) if match else None


def letters_from_text(section: MockSection, data: dict[str, Any]) -> dict[str, Any]:
    """``data`` with every answer given as its text replaced by the letter (in place)."""
    field, shared = _CHOICES.get(section, ("", None))
    if not field:
        return data
    for item in data.get(field) or []:
        answer = item.get("answer") if isinstance(item, dict) else None
        if not isinstance(answer, str) or len(answer.strip()) <= 1:
            continue
        choices = shared(data) if shared else item.get("options")
        if isinstance(choices, list) and (letter := _letter(answer, choices)):
            item["answer"] = letter
    return data


def reply_problem(err: Exception) -> str:
    """What was wrong, in words the generator can act on (field, problem, the value it gave)."""
    if not isinstance(err, ValidationError):
        return str(err).splitlines()[0][:300]
    details = [
        f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']} (you gave {str(error.get('input'))[:40]!r})"
        for error in err.errors()[:3]
    ]
    return f"{err.error_count()} field error(s): " + "; ".join(details)


_MARKED_GAP = re.compile(r"\{([^{}]{1,120})\}")
_MARKED = (MockSection.SPRACHBAUSTEINE_1, MockSection.SPRACHBAUSTEINE_2)
EXTRA_GAPS = 2  # models undercount: ask for twelve gaps, keep the first ten
DISTRACTORS = 5


def from_marked_gaps(section: MockSection, data: dict[str, Any]) -> dict[str, Any]:
    """Sprachbausteine written with the gaps in place, numbered and keyed by the server.

    The generator marks each gap inside the text: ``{right|wrong|wrong}`` (Teil 1, the right
    word first) or ``{word}`` (Teil 2, plus five ``distractors``). Small models miscount
    ``[21] … [30]`` markers and letter positions; braces need neither. They also write
    fewer gaps than asked, so the prompt asks for ``EXTRA_GAPS`` more and gaps beyond the
    Teil's count are filled in with the right word. A reply already in the stored shape
    (a repair) is left alone. The right answer always comes first here, so the content
    must be shuffled before it is checked or solved.
    """
    if section not in _MARKED or "gaps" in data or not isinstance(data.get("text"), str):
        return data
    spec = SECTIONS[section]
    explanations = [str(item) for item in data.get("explanations") or []]
    gaps: list[dict[str, Any]] = []
    banked: set[str] = set()  # Teil 2: each word of the bank stands once
    marked = 0

    def to_marker(match: re.Match[str]) -> str:
        nonlocal marked
        explanation = explanations[marked] if marked < len(explanations) else ""
        marked += 1
        parts = [part.strip() for part in match.group(1).split("|") if part.strip()]
        if not parts or len(gaps) >= spec["items"]:
            return parts[0] if parts else ""
        if section is MockSection.SPRACHBAUSTEINE_2:
            if parts[0].casefold() in banked:
                return parts[0]  # a spare gap takes its place
            banked.add(parts[0].casefold())
        gaps.append({"options": parts, "answer": "a", "explanation": explanation[:400]})
        return f"[{spec['first'] + len(gaps) - 1}]"

    result = {key: value for key, value in data.items() if key not in ("explanations", "distractors")}
    result["text"] = _MARKED_GAP.sub(to_marker, data["text"])
    if len(gaps) < spec["items"]:
        distinct = ", a different word in every gap" if section is MockSection.SPRACHBAUSTEINE_2 else ""
        raise ValueError(
            f"the text has only {len(gaps)} gaps written in braces {{…}}; it needs {spec['items'] + EXTRA_GAPS} "
            f"(at least {spec['items']}): put braces around more single words of the text{distinct}"
        )
    if section is MockSection.SPRACHBAUSTEINE_1:
        result["gaps"] = gaps
        return result
    distractors: list[str] = []
    for word in (str(entry).strip() for entry in data.get("distractors") or []):
        if word and word.casefold() not in banked:
            banked.add(word.casefold())
            distractors.append(word)
    if len(distractors) < DISTRACTORS:
        raise ValueError(
            f"give {DISTRACTORS} distractors (words that fit no gap), different from each other and from the "
            f"gap words; only {len(distractors)} are usable"
        )
    result["words"] = [gap["options"][0] for gap in gaps] + distractors[:DISTRACTORS]
    result["gaps"] = [
        {"answer": LETTERS[index], "explanation": gap["explanation"]} for index, gap in enumerate(gaps)
    ]
    return result
