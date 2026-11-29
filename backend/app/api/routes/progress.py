"""The "Heute" page (today's plan and progress) and the results of practised fixes."""

from fastapi import APIRouter, Query, Response

from app.api.deps import CurrentLearner, DbSession, TeacherConfig
from app.schemas.progress import PracticeResultRequest, TodayResponse
from app.services.exam.levels import normalize_exam_level
from app.services.progress.days import MAX_OFFSET_MINUTES
from app.services.progress.log import record_own_fix
from app.services.progress.service import today_view

router = APIRouter(prefix="/api/mira", tags=["mira-progress"])


@router.get("/today", response_model=TodayResponse)
async def get_today(
    db: DbSession,
    learner: CurrentLearner,
    config: TeacherConfig,
    tz_offset: int = Query(default=0, ge=-MAX_OFFSET_MINUTES, le=MAX_OFFSET_MINUTES),
) -> TodayResponse:
    """Today's plan, the last 14 days, the mistake map and exam results (days in the learner's time)."""
    return await today_view(db, learner.id, normalize_exam_level(config.exam_level), tz_offset)


@router.post("/practice/result", status_code=204)
async def post_practice_result(data: PracticeResultRequest, db: DbSession, learner: CurrentLearner) -> Response:
    """How a practised fix ended (right, own wording kept, solution shown, different)."""
    await record_own_fix(db, learner.id, data)
    return Response(status_code=204)
