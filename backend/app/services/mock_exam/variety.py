"""What the Teile already written for a paper used, so the next Teil can differ.

A paper reads oddly when the same people and towns come back in every Teil (seen: Kaya
twice, Berger three times, Freiburg five times), and Sprachbausteine 2 should not test
again what Teil 1 tested (seen: "sich freuen über" and reflexive "mich" in both). The
browser writes up to four Teile at once, so this is best effort: it sees the Teile that
are stored when a Teil is started.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from pydantic import BaseModel

from app.content.places import CITIES, KANTONE
from app.content.telc_written import LETTERS, item_numbers
from app.models.mock_exam import MockSection
from app.schemas.mock_exam import HoerenContent, Sprachbausteine1Content
from app.services.mock_exam.copying import places

_PERSON = re.compile(r"\b(?:Frau|Herr|Herrn|Familie|Dr\.)\s+([A-ZÄÖÜ][a-zäöüß]+(?:-[A-ZÄÖÜ][a-zäöüß]+)?)")
_GAP = re.compile(r"\[(\d{1,2})\]")
CONTEXT_WORDS = 3  # words on each side of a Sprachbausteine 1 gap that show what it tested
MAX_LISTED = 25  # names or places named in a prompt, at most
_TOWNS = frozenset((*CITIES, *KANTONE))  # countries and Länder may come back; towns should not


@dataclass(frozen=True)
class PaperContext:
    """Surnames and places of earlier Teile and the structures Sprachbausteine 1 tested."""

    people: tuple[str, ...] = ()
    places: tuple[str, ...] = ()
    tested: tuple[str, ...] = ()

    def prompt_lines(self) -> str:
        lines = []
        if self.people:
            lines.append(f"Other Teile of this paper already use these surnames; choose different ones: "
                         f"{', '.join(self.people[:MAX_LISTED])}.")
        if self.places:
            lines.append(f"Other Teile already use these places; set this Teil somewhere else: "
                         f"{', '.join(self.places[:MAX_LISTED])}.")
        if self.tested:
            lines.append("Sprachbausteine Teil 1 already tested these (key word in brackets); test other words "
                         f"and structures, not the same verb + preposition or pronoun again: {'; '.join(self.tested)}.")
        return "\n".join(lines)


def _strings(value: object) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def _speakers(content: BaseModel) -> Iterable[str]:
    if isinstance(content, HoerenContent):
        for clip in content.clips:
            for line in clip.lines:
                yield line.speaker


def structures_tested(content: Sprachbausteine1Content) -> tuple[str, ...]:
    """Each gap of Sprachbausteine 1 as "freue mich [über] die Einladung": the key with its context."""
    words = _GAP.split(content.text)  # text, number, text, number, …
    snippets = []
    for index in range(1, len(words), 2):
        position = int(words[index]) - item_numbers(MockSection.SPRACHBAUSTEINE_1).start
        if not 0 <= position < len(content.gaps):
            continue
        gap = content.gaps[position]
        key = gap.options[LETTERS.index(gap.answer)] if gap.answer in LETTERS[: len(gap.options)] else ""
        before = _GAP.sub("…", words[index - 1]).split()[-CONTEXT_WORDS:]
        after = _GAP.sub("…", words[index + 1]).split()[:CONTEXT_WORDS] if index + 1 < len(words) else []
        snippets.append(" ".join([*before, f"[{key}]", *after]))
    return tuple(snippets)


def paper_context(section: MockSection, others: Iterable[tuple[MockSection, BaseModel]]) -> PaperContext:
    """What the stored Teile (not ``section``) already use."""
    people: dict[str, None] = {}
    named: dict[str, None] = {}
    tested: tuple[str, ...] = ()
    for other, content in others:
        if other is section:
            continue
        for text in [*_strings(content.model_dump()), *_speakers(content)]:
            people.update(dict.fromkeys(_PERSON.findall(text)))
            named.update(dict.fromkeys(place for place in places(text) if place in _TOWNS))
        if section is MockSection.SPRACHBAUSTEINE_2 and isinstance(content, Sprachbausteine1Content):
            tested = structures_tested(content)
    return PaperContext(people=tuple(people), places=tuple(named), tested=tested)
