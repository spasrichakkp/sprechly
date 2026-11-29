"""Which learning area a mistake category belongs to (content/learning_areas.py)."""

from collections.abc import Mapping
from functools import lru_cache
from types import MappingProxyType

from app.content.learning_areas import LEARNING_AREAS, OTHER_AREA
from app.services.exam.levels import strip_exam_target_prefix

AREA_IDS: tuple[str, ...] = tuple(area["id"] for area in LEARNING_AREAS)
AREA_LABELS: Mapping[str, str] = MappingProxyType({area["id"]: area["label"] for area in LEARNING_AREAS})
_BY_CATEGORY: Mapping[str, str] = MappingProxyType(
    {category: area["id"] for area in LEARNING_AREAS for category in area["categories"]}
)
_KEYWORDS: tuple[tuple[str, str], ...] = tuple(
    (keyword, area["id"]) for area in LEARNING_AREAS for keyword in area["keywords"]
)


@lru_cache(maxsize=512)
def area_of(category: str | None) -> str:
    """The area of a category: a known one directly, a free text by the keyword it names first."""
    value = str(category or "").strip()
    if value in _BY_CATEGORY:
        return _BY_CATEGORY[value]
    text = strip_exam_target_prefix(value).casefold()
    found = [(text.find(keyword), area) for keyword, area in _KEYWORDS if keyword in text]
    return min(found)[1] if found else OTHER_AREA
