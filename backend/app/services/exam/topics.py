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

_B2_INPUTS = teil_items(B2_EXAM_TOPICS["2"])
# Teil 2: the learner's input card -> Mira's own input card
_PARTNER_INPUT: Mapping[str, str] = MappingProxyType(
    {item["title"]: item["partner_input"] for item in _B2_INPUTS}
)
_DEFAULT_PARTNER_INPUT = _B2_INPUTS[1]["partner_input"]


def find_item(level: ExamLevel, teil: int | str, title: str | None) -> Mapping[str, Any] | None:
    """The topic or task of a Teil with this title, if there is one."""
    return _ITEM_BY_TITLE.get((level, str(teil), title or ""))


def task_points(teil: int, topic_title: str, level: ExamLevel = ExamLevel.B1) -> list[str]:
    """Return the existing task-sheet points for the selected speaking task.

    At B2 the format of the Teil (Eurasia telc B2: phases, roles, timing) and a Teil 3
    situation come first, so the evaluator judges against the real task.
    """
    part = EXAM_TOPICS[level].get(str(teil), {})
    lead = [f"Format: {part['format']}"] if level == ExamLevel.B2 and part.get("format") else []
    if not teil_items(part):
        return [*lead, *(prompt["detail"] for prompt in part.get("prompts", ()))]
    selected = find_item(level, teil, topic_title)
    if selected is None:
        return lead
    situation = [f"Situation: {selected['situation']}"] if selected.get("situation") else []
    return [*lead, *situation, *selected.get("subpoints", ())]


def level_redemittel(level: ExamLevel, teil: int) -> list[str]:
    """First phrase of each Redemittel category of the Teil, for the offline report."""
    return list(_FIRST_PHRASES.get((level, str(teil)), ()))


def b2_partner_input(topic: str | None) -> str:
    """Mira's own Teil 2 input card for the learner's input (Eurasia format: each TN has one)."""
    return _PARTNER_INPUT.get(topic or "", _DEFAULT_PARTNER_INPUT)


@cache
def topics_json(level: ExamLevel) -> bytes:
    """The whole task content of a level as JSON, encoded once (it never changes)."""
    return dump_json(EXAM_TOPICS[level], readable=True).encode()
