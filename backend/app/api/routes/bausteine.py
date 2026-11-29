"""The Bausteine tab: chunk sets with the learner's progress, and review results."""

from fastapi import APIRouter

from app.api.deps import CurrentLearner, DbSession, TeacherConfig
from app.schemas.bausteine import BausteineResponse, BrickReviewRequest, BrickState
from app.services.bausteine.progress import bausteine_view, review_brick
from app.services.exam.levels import normalize_exam_level

router = APIRouter(prefix="/api/mira/bausteine", tags=["mira-bausteine"])


@router.get("", response_model=BausteineResponse)
async def get_bausteine(db: DbSession, learner: CurrentLearner, config: TeacherConfig) -> BausteineResponse:
    """The brick sets of the practised level with each brick's mastery."""
    return await bausteine_view(db, learner.id, normalize_exam_level(config.exam_level).value)


@router.post("/review", response_model=BrickState)
async def post_brick_review(data: BrickReviewRequest, db: DbSession, learner: CurrentLearner) -> BrickState:
    """How an exercise with one brick ended; schedules its next review."""
    return await review_brick(db, learner.id, data.chunk_id, data.outcome)
