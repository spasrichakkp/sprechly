"""Lookups in the exam task content (Teile, topics, tasks, inputs) of both levels.

The content is static, so every lookup table here is built once at import: finding a
topic by its title, the Redemittel of a Teil or Mira's Teil 2 input is a dict access
instead of a scan through the topic lists on every request.
"""

from collections.abc import Mapping
from functools import cache
from types import MappingProxyType
from typing import Any

from app.content.exam_b1 import B1_EXAM_TOPICS
from app.content.exam_b2 import B2_EXAM_TOPICS
from app.content.exam_b2_telc import DEFAULT_FORMAT, TELC
from app.core.serialization import dump_json
from app.models.mira import ExamLevel

EXAM_TOPICS: Mapping[ExamLevel, Mapping[str, Any]] = MappingProxyType(
    {ExamLevel.B1: B1_EXAM_TOPICS, ExamLevel.B2: B2_EXAM_TOPICS}
)


def teil_items(part: Mapping[str, Any]) -> tuple[Mapping[str, Any], ...]:
    """The selectable topics or tasks of a Teil (empty for B1 Teil 1, which has prompts)."""
    return tuple(part.get("topics") or part.get("tasks") or ())


# (level, teil, title) -> topic or task
_ITEM_BY_TITLE: Mapping[tuple[ExamLevel, str, str], Mapping[str, Any]] = MappingProxyType(
    {
        (level, teil, item["title"]): item
        for level, parts in EXAM_TOPICS.items()
        for teil, part in parts.items()
        for item in teil_items(part)
    }
)

# (level, teil) -> first phrase of each Redemittel category (at most four)
_FIRST_PHRASES: Mapping[tuple[ExamLevel, str], tuple[str, ...]] = MappingProxyType(
    {
        (level, teil): tuple(
            category["phrases"][0]
            for category in part.get("redemittel_categories", ())
            if category.get("phrases")
        )[:4]
        for level, parts in EXAM_TOPICS.items()
        for teil, part in parts.items()
    }
)

# Teil 2 of the Eurasia format only: the telc format has one shared stimulus text and no input cards.
# telc format: first phrase of each Redemittel category per B2 Teil
_TELC_FIRST_PHRASES: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        teil: tuple(
            category["phrases"][0]
            for category in part["formats"][TELC].get("redemittel_categories", ())
            if category.get("phrases")
        )[:4]
        for teil, part in B2_EXAM_TOPICS.items()
    }
)

_B2_INPUTS = tuple(item for item in teil_items(B2_EXAM_TOPICS["2"]) if item.get("partner_input"))
# Teil 2: the learner's input card -> Mira's own input card
_PARTNER_INPUT: Mapping[str, str] = MappingProxyType(
    {item["title"]: item["partner_input"] for item in _B2_INPUTS}
)
_DEFAULT_PARTNER_INPUT = _B2_INPUTS[1]["partner_input"]


def find_item(level: ExamLevel, teil: int | str, title: str | None) -> Mapping[str, Any] | None:
    """The topic or task of a Teil with this title, if there is one."""
    return _ITEM_BY_TITLE.get((level, str(teil), title or ""))


def b2_format(teil: int | str, title: str | None) -> str:
    """The B2 oral format of the selected topic: "telc" (standard telc B2) or "eurasia" (the default)."""
    item = find_item(ExamLevel.B2, teil, title)
    return item.get("variant", DEFAULT_FORMAT) if item else DEFAULT_FORMAT


def is_telc_b2(level: ExamLevel | str, teil: int | str, title: str | None) -> bool:
    """True for a round of the standard telc B2 oral format (not the Eurasia one, not B1)."""
    return level == ExamLevel.B2 and b2_format(teil, title) == TELC


def teil_title(level: ExamLevel | str, teil: int, topic: str | None) -> str:
    """A Teil's name in the level and format of the chosen task, without "Teil n:"."""
    level = ExamLevel(level)
    part = EXAM_TOPICS[level][str(teil)]
    if level == ExamLevel.B2:
        part = {**part, **part.get("formats", {}).get(b2_format(teil, topic), {})}
    return part["short_title"].split(": ", 1)[-1]


def b2_partner_prompt(title: str | None) -> str:
    """telc Teil 1: the prompt of Mira's own talk (another prompt of the list)."""
    item = find_item(ExamLevel.B2, 1, title)
    return (item or {}).get("partner_prompt") or "eine Erfahrung, die dich geprägt hat"


def task_points(teil: int, topic_title: str, level: ExamLevel = ExamLevel.B1) -> list[str]:
    """Return the existing task-sheet points for the selected speaking task.

    At B2 the format of the Teil (Eurasia telc B2: phases, roles, timing) and a Teil 3
    situation come first, so the evaluator judges against the real task.
    """
    part = EXAM_TOPICS[level].get(str(teil), {})
    if level == ExamLevel.B2:  # the format of the selected topic: telc or Eurasia
        part = {**part, **part.get("formats", {}).get(b2_format(teil, topic_title), {})}
    lead = [f"Format: {part['format']}"] if level == ExamLevel.B2 and part.get("format") else []
    if not teil_items(part):
        return [*lead, *(prompt["detail"] for prompt in part.get("prompts", ()))]
    selected = find_item(level, teil, topic_title)
    if selected is None:
        return lead
    situation = [f"Situation: {selected['situation']}"] if selected.get("situation") else []
    cards = [
        f"{label}: {selected[key]['person']}: {selected[key]['text']}"
        for key, label in (("learner_card", "Karte der lernenden Person"), ("partner_card", "Miras Karte"))
        if selected.get(key)
    ]
    return [*lead, *situation, *cards, *selected.get("subpoints", ())]


def level_redemittel(level: ExamLevel, teil: int, topic: str | None = None) -> list[str]:
    """First phrase of each Redemittel category of the Teil, for the offline report."""
    if level == ExamLevel.B2 and b2_format(teil, topic) == TELC:
        return list(_TELC_FIRST_PHRASES.get(str(teil), ()))
    return list(_FIRST_PHRASES.get((level, str(teil)), ()))


def b2_partner_input(topic: str | None) -> str:
    """Mira's own Teil 2 input card for the learner's input (Eurasia format: each TN has one)."""
    return _PARTNER_INPUT.get(topic or "", _DEFAULT_PARTNER_INPUT)


@cache
def topics_json(level: ExamLevel) -> bytes:
    """The whole task content of a level as JSON, encoded once (it never changes)."""
    return dump_json(EXAM_TOPICS[level], readable=True).encode()
