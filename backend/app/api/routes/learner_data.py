"""Export of all learner data and reset of the learning state."""

from typing import Any

from fastapi import APIRouter

from app.api.deps import CurrentLearner, DbSession
from app.services.learner.data import export_learner_data, reset_learning_state

router = APIRouter(prefix="/api/mira", tags=["mira-data"])


@router.get("/export", response_model=None)
async def export_learning_data(db: DbSession, learner: CurrentLearner) -> dict[str, Any]:
    """Full export of user profile, flashcards, mistakes, and progress as JSON."""
    return await export_learner_data(db, learner)


@router.post("/reset", response_model=None)
async def reset_learning_data(db: DbSession, learner: CurrentLearner) -> dict[str, str]:
    """Reset learning state and restart the learner's learning profile."""
    await reset_learning_state(db, learner)
    return {"message": "Learning state successfully reset to initial defaults."}
