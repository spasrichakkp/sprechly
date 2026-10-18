"""The lesson of the training level and exercise answers."""

from fastapi import APIRouter
from fastapi.responses import Response

from app.api.deps import CurrentLearner, DbSession, TeacherConfig
from app.schemas.lessons import ExerciseResult, ExerciseSubmitRequest
from app.services.exam.levels import normalize_exam_level
from app.services.lessons import grade_exercise, lesson_json

router = APIRouter(prefix="/api/mira", tags=["mira-lessons"])


@router.get("/lesson", response_model=None)
async def get_current_lesson(cfg: TeacherConfig) -> Response:
    """Return the lesson for the learner's training level, with hint ladder exercises."""
    return Response(content=lesson_json(normalize_exam_level(cfg.exam_level)), media_type="application/json")


@router.post("/exercise", response_model=ExerciseResult)
async def submit_exercise_answer(
    data: ExerciseSubmitRequest, db: DbSession, learner: CurrentLearner
) -> ExerciseResult:
    result = grade_exercise(db, learner.id, data.exercise_id, data.student_answer)
    if result.mistake_logged:
        await db.commit()
    return result
