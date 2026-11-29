"""Does an item copy the words that answer it? One problem string, or None.

The generation prompts forbid it, but models still lift a sentence of the text into the
right option, and then the item tests word spotting instead of understanding. These
checks find shared runs of consecutive words (casefolded, punctuation dropped, numbers
kept) between an item and the material that decides it, and a Lesen 1 headline naming
the place of its text. Every rejection is logged so the thresholds can be tuned.
"""

import re

from pydantic import BaseModel

from app.content.places import PLACE_FORMS
from app.content.telc_written import LETTERS, SECTIONS
from app.models.mock_exam import MockSection
from app.schemas.mock_exam import HoerenContent, Lesen1Content, Lesen2Content, Lesen3Content
from app.services.mock_exam.calls import log_event

# Shortest shared run of words that counts as copied (audit evidence in brackets).
LESEN_2_KEY_RUN = 5  # the right option vs. the article ("trinkt viel Wasser und macht öfter Pause")
LESEN_2_DISTRACTOR_RUN = 7  # distractors may reuse more: they are meant to sound like the text
LESEN_3_TITLE_RUN = 3  # a situation vs. its ad's title ("Kochkurs für Anfänger")
LESEN_3_TEXT_RUN = 4  # a situation vs. its ad's text ("dienstagabends in München")
HOEREN_RUN = 6  # a statement vs. its clip's transcript

_WORD = re.compile(r"[0-9A-Za-zÄÖÜäöüß]+")
_LETTERS = "A-Za-zÄÖÜäöüß"
_PLACE = re.compile(
    rf"(?<![{_LETTERS}])("
    + "|".join(re.escape(form) for form in sorted(PLACE_FORMS, key=len, reverse=True))
    + rf")(?![{_LETTERS}])"
)


def _words(text: str) -> list[str]:
    return _WORD.findall(text)


def shared_run(a: str, b: str, n: int) -> str | None:
    """The longest run of at least ``n`` consecutive words of ``a`` that also stands in ``b``.

    Words are compared casefolded without punctuation; the run is quoted as written in ``a``.
    """
    words = _words(a)
    folded = [word.casefold() for word in words]
    haystack = f" {' '.join(word.casefold() for word in _words(b))} "
    best: tuple[int, int] | None = None
    for start in range(len(words) - n + 1):
        end = start + n
        if f" {' '.join(folded[start:end])} " not in haystack:
            continue
        while end < len(words) and f" {' '.join(folded[start:end + 1])} " in haystack:
            end += 1
        if best is None or end - start > best[1] - best[0]:
            best = (start, end)
    return " ".join(words[best[0]:best[1]]) if best else None


def places(text: str) -> dict[str, str]:
    """Place → the form it takes in ``text`` (München → "Münchner")."""
    found: dict[str, str] = {}
    for match in _PLACE.finditer(text):
        found.setdefault(PLACE_FORMS[match.group(1)], match.group(1))
    return found


def _rejected(section: MockSection, rule: str, problem: str, run: str) -> str:
    log_event("mock_exam_copy_rejected", section=section.value, rule=rule, words=len(run.split()), run=run[:120])
    return problem


def _lesen_1(content: Lesen1Content) -> str | None:
    for number, text in enumerate(content.texts, start=1):
        index = LETTERS.find(text.answer)
        if not 0 <= index < len(content.headlines):
            continue  # a wrong letter is reported by the format check
        headline = content.headlines[index]
        named = places(text.text)
        for place, form in places(headline).items():
            if place in named:
                return _rejected(
                    MockSection.LESEN_1, "headline_place",
                    f'text {number}: its headline "{headline}" names "{form}", which also stands in the text, so it '
                    "can be matched by spotting the place; state the main idea without the place name",
                    form,
                )
    return None


def _lesen_2(content: Lesen2Content) -> str | None:
    for number, question in enumerate(content.questions, start=6):
        key = LETTERS.find(question.answer)
        for index, option in enumerate(question.options):
            right = index == key
            run = shared_run(option, content.text, LESEN_2_KEY_RUN if right else LESEN_2_DISTRACTOR_RUN)
            if run:
                kind = "the correct option" if right else "a wrong option"
                return _rejected(
                    MockSection.LESEN_2, "key_run" if right else "distractor_run",
                    f"question {number}: {kind} copies '{run}' from the text; paraphrase it in other words",
                    run,
                )
    return None


def _lesen_3(content: Lesen3Content) -> str | None:
    for number, situation in enumerate(content.situations, start=11):
        index = LETTERS.find(situation.answer)
        if situation.answer == "x" or not 0 <= index < len(content.ads):
            continue
        ad = content.ads[index]
        title = " ".join(_words(ad.title)).casefold()
        text = f" {' '.join(_words(situation.text)).casefold()} "
        whole = ad.title.strip() if title and f" {title} " in text else None  # quoted as the ad writes it
        run = whole or shared_run(situation.text, ad.title, LESEN_3_TITLE_RUN)
        if run:
            return _rejected(
                MockSection.LESEN_3, "situation_title",
                f"situation {number}: repeats '{run}' from the title of its ad; say what the person needs in "
                "their own words, without the ad's wording",
                run,
            )
        run = shared_run(situation.text, ad.text, LESEN_3_TEXT_RUN)
        if run:
            return _rejected(
                MockSection.LESEN_3, "situation_text",
                f"situation {number}: copies '{run}' from its ad; paraphrase the need and the condition",
                run,
            )
    return None


def _hoeren(section: MockSection, content: HoerenContent) -> str | None:
    """Hören 1 and 3: statement i belongs to clip i; Hören 2: every statement to the one interview."""
    transcripts = [" ".join(line.text for line in clip.lines) for clip in content.clips]
    for offset, statement in enumerate(content.statements):
        transcript = transcripts[min(offset, len(transcripts) - 1)] if len(transcripts) > 1 else transcripts[0]
        run = shared_run(statement.text, transcript, HOEREN_RUN)
        if run:
            number = SECTIONS[section]["first"] + offset
            return _rejected(
                section, "statement_run",
                f"statement {number}: copies '{run}' from the recording; paraphrase it so it tests understanding",
                run,
            )
    return None


def copy_problem(section: MockSection, content: BaseModel) -> str | None:
    if isinstance(content, Lesen1Content):
        return _lesen_1(content)
    if isinstance(content, Lesen2Content):
        return _lesen_2(content)
    if isinstance(content, Lesen3Content):
        return _lesen_3(content)
    if isinstance(content, HoerenContent):
        return _hoeren(section, content)
    return None
