"""HTTP API of exam practice: topics, evaluation, learning targets, report history."""

from fastapi import APIRouter
from fastapi.responses import Response

from app.api.deps import CurrentLearner, DbSession
from app.core.errors import NotFoundError
from app.models.mira import ExamLevel
from app.repositories import exam_attempts as attempts_repo
from app.schemas.exam import (
    CoachedPracticeRequest,
    ExamAttemptSummary,
    ExamEvaluationRequest,
    ExamEvaluationResponse,
    ExamLearningTarget,
    MarkLearningTargetRequest,
)
from app.services.exam.evaluation import evaluate_round
from app.services.exam.history import (
    attempt_summaries,
    overall_practice_report,
    report_from_record,
    stored_exam_level,
)
from app.services.exam.levels import normalize_exam_level
from app.services.exam.mastery import (
    add_coached_practice,
    learning_target_response,
    open_learning_targets,
    reopen_target,
    require_target,
)
from app.services.exam.topics import topics_json

router = APIRouter(prefix="/api/mira/exam", tags=["mira-exam"])


_TOPICS_SCHEMA = {"additionalProperties": True, "title": "Response Get Exam Topics Api Mira Exam Topics Get", "type": "object"}


@router.get("/topics", responses={200: {"content": {"application/json": {"schema": _TOPICS_SCHEMA}}}})
async def get_exam_topics(db: DbSession, learner: CurrentLearner, level: ExamLevel | None = None) -> Response:
    """Speaking-practice parts, topics and prompts for B1 or B2 (default: the learner's level)."""
    if level is None:
        level = await stored_exam_level(db, learner.id)
    return Response(content=topics_json(level), media_type="application/json")


@router.get("/learning-targets", response_model=list[ExamLearningTarget])
async def get_exam_learning_targets(db: DbSession, learner: CurrentLearner) -> list[ExamLearningTarget]:
    """Return exam-practice corrections (B1 and B2) with transcript-backed mastery progress."""
    return await open_learning_targets(db, learner.id)


@router.patch("/learning-targets/{target_id}", response_model=ExamLearningTarget)
async def update_exam_learning_target(
    target_id: int, req: MarkLearningTargetRequest, db: DbSession, learner: CurrentLearner
) -> ExamLearningTarget:
    target = await require_target(db, learner.id, target_id)
    reopen_target(target, req.mastered)
    await db.commit()
    return await learning_target_response(db, target)


@router.post("/learning-targets/{target_id}/coached-practice", response_model=ExamLearningTarget)
async def record_coached_practice(
    target_id: int, req: CoachedPracticeRequest, db: DbSession, learner: CurrentLearner
) -> ExamLearningTarget:
    """Record a guided repetition as practice, never as proof of independent mastery."""
    target = await require_target(db, learner.id, target_id)
    if add_coached_practice(db, target, req.teil, req.topic_title, req.learner_turns):
        await db.commit()
    return await learning_target_response(db, target)


@router.post("/evaluate", response_model=ExamEvaluationResponse)
async def evaluate_exam_turn(
    req: ExamEvaluationRequest, db: DbSession, learner: CurrentLearner
) -> ExamEvaluationResponse:
    """AI practice feedback on a telc-oriented B1/B2 rubric; not an official assessment."""
    return await evaluate_round(db, learner, req)


@router.get("/history", response_model=list[ExamAttemptSummary])
async def get_exam_history(
    db: DbSession, learner: CurrentLearner, teil: int | None = None, level: ExamLevel | None = None
) -> list[ExamAttemptSummary]:
    """Returns past exam evaluation attempts with timestamps and score progression."""
    return attempt_summaries(await attempts_repo.list_attempts(db, learner.id, level, teil))


@router.get("/history/{attempt_id}", response_model=ExamEvaluationResponse)
async def get_exam_attempt_detail(
    attempt_id: str, db: DbSession, learner: CurrentLearner
) -> ExamEvaluationResponse:
    """Returns the full report and line-by-line evaluation for a past attempt."""
    record = await attempts_repo.get_attempt(db, learner.id, attempt_id)
    if record is None:
        raise NotFoundError("Prüfungsversuch nicht gefunden.")
    return report_from_record(
        record,
        await open_learning_targets(db, learner.id),
        await overall_practice_report(db, learner.id, normalize_exam_level(record.level)),
    )
