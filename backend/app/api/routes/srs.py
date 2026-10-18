"""Mistake notebook and spaced-repetition review (Karten)."""

from typing import Any

from fastapi import APIRouter

from app.api.deps import CurrentLearner, DbSession
from app.schemas.srs import SRSReviewRequest
from app.services.srs.review import due_items, review_card

router = APIRouter(prefix="/api/mira", tags=["mira-srs"])


@router.get("/srs/due", response_model=None)
async def get_due_srs_items(db: DbSession, learner: CurrentLearner) -> dict[str, Any]:
    """Return flashcards and mistakes due for spaced repetition review."""
    return await due_items(db, learner.id)


@router.post("/srs/review", response_model=None)
async def review_srs_card(data: SRSReviewRequest, db: DbSession, learner: CurrentLearner) -> dict[str, Any]:
    """Grade a flashcard with SM-2 algorithm."""
    return await review_card(db, learner.id, data.card_id, data.quality)
