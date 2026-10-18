"""The Lektion tab: the lesson of the training level and grading of exercise answers."""

from collections.abc import Mapping
from functools import cache
from types import MappingProxyType

from sqlalchemy.ext.asyncio import AsyncSession

from app.content.lessons import LESSONS_BY_LEVEL
from app.core.errors import NotFoundError
from app.models.mira import ExamLevel, MiraMistake
from app.schemas.lessons import ExerciseResult, MiraExercise

# Every exercise of every lesson by id, built once.
EXERCISES_BY_ID: Mapping[str, MiraExercise] = MappingProxyType(
    {exercise.id: exercise for lesson in LESSONS_BY_LEVEL.values() for exercise in lesson.exercises}
)


@cache
def lesson_json(level: ExamLevel) -> bytes:
    """The lesson of a level as JSON, encoded once (lessons never change at runtime)."""
    return LESSONS_BY_LEVEL[level].model_dump_json().encode()


def is_correct_answer(answer: str, correct_answer: str) -> bool:
    student, correct = answer.strip().lower(), correct_answer.strip().lower()
    return student == correct or (student in correct and len(student) > 3)


def grade_exercise(db: AsyncSession, user_id: int, exercise_id: str, answer: str) -> ExerciseResult:
    """Grade an answer; a wrong one goes into the mistake notebook (caller commits)."""
    exercise = EXERCISES_BY_ID.get(exercise_id)
    if exercise is None:
        raise NotFoundError("Exercise not found")
    correct = is_correct_answer(answer, exercise.correct_answer)
    if not correct:
        db.add(
            MiraMistake(
                user_id=user_id,
                original_text=answer,
                corrected_text=exercise.correct_answer,
                category=exercise.target_skill,
                reason_english=exercise.explanation,
                retry_prompt=f"Wiederhole die richtige Formulierung: {exercise.correct_answer}",
                mastered=False,
            )
        )
    return ExerciseResult(
        correct=correct,
        score=1.0 if correct else 0.0,
        feedback=(
            "Richtig! Ausgezeichnet gemacht."
            if correct
            else f"Noch nicht ganz richtig. Richtige Antwort: '{exercise.correct_answer}'."
        ),
        explanation=exercise.explanation,
        mistake_logged=not correct,
    )
