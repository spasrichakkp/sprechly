"""Spaced-repetition review of flashcards (Karten)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SRSReviewRequest(BaseModel):
    card_id: int
    quality: int = Field(ge=0, le=5)
