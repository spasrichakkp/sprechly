"""HTTP API of practice-round history and the Tafel check of a finished round."""

from fastapi import APIRouter
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentLearner, DbSession
from app.core.errors import InvalidInputError
from app.models.mira import ExamLevel
from app.schemas.exam_sessions import (
    ExamSessionDetail,
    ExamSessionSummary,
    ExamSessionUpsert,
    RoundTafelRequest,
    RoundTafelResponse,
)
from app.services.exam.sessions import (
    check_round_for_tafel as check_round,
)
from app.services.exam.sessions import (
    list_round_summaries,
    round_detail,
    upsert_round,
)

router = APIRouter(prefix="/api/mira/exam/sessions", tags=["mira-exam-sessions"])


@router.get("", response_model=list[ExamSessionSummary])
async def list_exam_sessions(
    db: DbSession, learner: CurrentLearner, teil: int | None = None, level: ExamLevel | None = None
) -> list[dict]:
    return await list_round_summaries(db, learner.id, level, teil)


@router.get("/{session_id}", response_model=ExamSessionDetail)
async def get_exam_session(session_id: str, db: DbSession, learner: CurrentLearner) -> dict:
    return await round_detail(db, learner.id, session_id)


@router.put("/{session_id}", response_model=ExamSessionSummary)
async def upsert_exam_session(
    session_id: str, data: ExamSessionUpsert, db: DbSession, learner: CurrentLearner
) -> dict:
    """Create or replace a round's snapshot; stale revisions are ignored."""
    if not session_id or len(session_id) > 80:
        raise InvalidInputError("Invalid practice round id")
    user_id = learner.id  # a rollback below expires the learner object
    try:
        return await upsert_round(db, user_id, session_id, data)
    except IntegrityError:
        # A concurrent first save created the row; apply this one as an update.
        await db.rollback()
        return await upsert_round(db, user_id, session_id, data)


@router.post("/{session_id}/tafel-corrections", response_model=RoundTafelResponse)
async def check_round_for_tafel(
    session_id: str, data: RoundTafelRequest, db: DbSession, learner: CurrentLearner
) -> RoundTafelResponse:
    """Put the mistakes of a finished practice round on the Tafel.

    Exam practice holds feedback until the task ends, so the browser calls this
    once the round is over, with the learner's own unedited, uncoached turns.
    Each turn is checked sentence by sentence; a retry returns the saved cards.
    """
    return RoundTafelResponse(corrections=await check_round(db, learner.id, session_id, data))
