"""Answer keys and telc points: pure functions, no database.

Every objective item scores the points of its Teil (5, 2.5 or 1.5) when the learner's
letter equals the key. The Schriftlicher Ausdruck scores criteria I–III (A/B/C/D =
5/3/1/0) × 3, following telc's rating schemes. Criterion I is counted from the
Leitpunkte treated (``leitpunkte_grade``). B1: 0 overall when criterion I or III gets D,
plus up to two bonus points (capped at 15 raw points). B2: no criterion cancels the
others and there is no bonus; an off-topic text gets D everywhere (``writing.py``).
"""

from collections.abc import Mapping, Sequence

from pydantic import BaseModel

from app.content.telc_written import (
    SECTIONS,
    WRITING_BONUS_POINTS,
    WRITING_CRITERION_FACTOR,
    WRITING_GRADE_POINTS,
    WRITING_LEITPUNKTE_GRADES,
    WRITING_RAW_CAP,
    WRITING_ZERO_CRITERIA,
    item_numbers,
)
from app.core.serialization import load_json
from app.models.mira import ExamLevel
from app.models.mock_exam import MockExamSection, MockSection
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


def leitpunkte_grade(covered: Sequence[bool], level: ExamLevel, own_aspect: bool = False) -> str:
    """Criterion I from the Leitpunkte treated adequately; at B2 an own aspect stands in for one."""
    grades = WRITING_LEITPUNKTE_GRADES[level]
    count = sum(covered) + int(own_aspect and level is ExamLevel.B2)
    return grades.get(min(count, max(grades)), "D")


def _raw_points(criteria: Sequence[WritingCriterionGrade]) -> int:
    return sum(WRITING_GRADE_POINTS[criterion.grade] for criterion in criteria)


def bonus_allowed(criteria: Sequence[WritingCriterionGrade], level: ExamLevel) -> bool:
    """B1 only, never with full points or with any criterion C or D."""
    grades = {criterion.grade for criterion in criteria}
    return level is ExamLevel.B1 and _raw_points(criteria) < WRITING_RAW_CAP and not {"C", "D"} & grades


def writing_points(
    criteria: Sequence[WritingCriterionGrade],
    level: ExamLevel,
    *,
    bonus_variety: bool = False,
    bonus_scope: bool = False,
) -> float:
    grades = {criterion.criterion: criterion.grade for criterion in criteria}
    if any(grades.get(criterion) == "D" for criterion in WRITING_ZERO_CRITERIA[level]):
        return 0.0
    raw = _raw_points(criteria)
    if bonus_allowed(criteria, level):
        raw = min(raw + WRITING_BONUS_POINTS * (int(bonus_variety) + int(bonus_scope)), WRITING_RAW_CAP)
    return float(raw * WRITING_CRITERION_FACTOR)


def passed(total: float, pass_score: float) -> bool:
    return total >= pass_score


def section_was_answered(section: MockExamSection) -> bool:
    """At least one answer (Schreiben: some text). An empty sheet of an aborted paper is no practice."""
    answers = load_json(section.answers_json, {})
    if not isinstance(answers, dict):
        return False
    if "text" in answers:
        return bool(str(answers.get("text") or "").strip())
    return any(str(value or "").strip() for value in answers.values())
