"""Answer keys and telc points: pure functions, no database.

Every objective item scores the points of its Teil (5, 2.5 or 1.5) when the learner's
letter equals the key. The Schriftlicher Ausdruck scores criteria I–III (A/B/C/D =
5/3/1/0) × 3, and 0 overall when criterion I gets D, as in the telc rating scheme.
"""

from collections.abc import Mapping, Sequence

from pydantic import BaseModel

from app.content.telc_written import (
    SECTIONS,
    WRITING_CRITERION_FACTOR,
    WRITING_GRADE_POINTS,
    item_numbers,
)
from app.models.mock_exam import MockSection
from app.schemas.mock_exam import (
    HoerenContent,
    Lesen1Content,
    Lesen2Content,
    Lesen3Content,
    Sprachbausteine1Content,
    Sprachbausteine2Content,
    WritingCriterionGrade,
)


def _item_answers(section: MockSection, content: BaseModel) -> list[str]:
    if isinstance(content, Lesen1Content):
        return [text.answer for text in content.texts]
    if isinstance(content, Lesen2Content):
        return [question.answer for question in content.questions]
    if isinstance(content, Lesen3Content):
        return [situation.answer for situation in content.situations]
    if isinstance(content, (Sprachbausteine1Content, Sprachbausteine2Content)):
        return [gap.answer for gap in content.gaps]
    if isinstance(content, HoerenContent):
        return [statement.answer for statement in content.statements]
    return []


def answer_key(section: MockSection, content: BaseModel) -> dict[str, str]:
    """Item number (as a string, the way answers are stored) → right answer."""
    return {str(number): answer for number, answer in zip(item_numbers(section), _item_answers(section, content), strict=False)}


def score_answers(section: MockSection, key: Mapping[str, str], answers: Mapping[str, str]) -> float:
    points = SECTIONS[section]["points"]
    return sum(points for number, right in key.items() if answers.get(number, "").strip().lower() == right)


def writing_points(criteria: Sequence[WritingCriterionGrade]) -> float:
    grades = {criterion.criterion: criterion.grade for criterion in criteria}
    if grades.get("leitpunkte") == "D":
        return 0.0
    return float(sum(WRITING_GRADE_POINTS[grade] for grade in grades.values()) * WRITING_CRITERION_FACTOR)


def passed(total: float, pass_score: float) -> bool:
    return total >= pass_score
