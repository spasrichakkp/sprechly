"""Karten and the Fehlernotizbuch: what is due, open mistakes with progress, reviews."""

from datetime import date
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models.flashcard import Flashcard
from app.models.mira import MiraMistake
from app.repositories import flashcards as cards_repo
from app.repositories import mistakes as mistakes_repo
from app.services.progress.log import record_card_review
from app.services.srs.sm2 import sm2_update
from app.services.tafel.notebook import (
    MASTERY_REVIEWS,
    TAFEL_CARD_SOURCE,
    card_key,
    mistake_key,
    sync_mastery_with_card,
)

# The notebook lists at most this many open mistakes (the page shows 10 at a time).
NOTEBOOK_LIMIT = 200


def _card_json(card: Flashcard) -> dict[str, Any]:
    return {
        "id": card.id,
        "word": card.word,
        "definition": card.definition,
        "example": card.example_sentence,
        "source": card.source,
        "context": card.translation,
        "repetitions": card.repetitions,
        "interval": card.interval,
        "ease_factor": card.ease_factor,
        "next_review": str(card.next_review),
    }


def _mistake_json(mistake: MiraMistake, progress: int | None) -> dict[str, Any]:
    return {
        "id": mistake.id,
        "original": mistake.original_text,
        "corrected": mistake.corrected_text,
        "category": mistake.category,
        "reason": mistake.reason_english,
        "retry_prompt": mistake.retry_prompt,
        "created_at": mistake.created_at.isoformat(),
        "review_progress": progress,
    }


async def due_items(db: AsyncSession, user_id: int) -> dict[str, Any]:
    """Due cards, open mistakes (each with its Tafel card's progress) and mastery totals."""
    cards = await cards_repo.due_cards(db, user_id, date.today())
    mistakes = await mistakes_repo.open_mistakes(db, user_id, NOTEBOOK_LIMIT)
    # One dict lookup per mistake instead of scanning every Tafel card for each.
    tafel_card_by_key: dict[tuple[str, str], Flashcard] = {}
    for card in await cards_repo.cards_from(db, user_id, TAFEL_CARD_SOURCE):
        tafel_card_by_key.setdefault(card_key(card), card)

    def review_progress(mistake: MiraMistake) -> int | None:
        card = tafel_card_by_key.get(mistake_key(mistake))
        return min(card.repetitions, MASTERY_REVIEWS) if card else None

    return {
        "due_count": len(cards),
        "cards": [_card_json(card) for card in cards],
        "mistakes": [_mistake_json(m, review_progress(m)) for m in mistakes],
        "mastered_count": await mistakes_repo.mastered_count(db, user_id),
        "mastery_goal": MASTERY_REVIEWS,
    }


async def review_card(db: AsyncSession, user_id: int, card_id: int, quality: int) -> dict[str, Any]:
    """Grade a card with SM-2; a Tafel card also updates the mastery of its mistakes."""
    card = await cards_repo.get_users_card(db, user_id, card_id)
    if card is None:
        raise NotFoundError("Flashcard not found")
    sm2_update(card, quality=quality)
    mistake_mastered = await sync_mastery_with_card(db, card)
    record_card_review(db, user_id, quality)
    await db.commit()
    await db.refresh(card)
    return {
        "id": card.id,
        "word": card.word,
        "interval": card.interval,
        "repetitions": card.repetitions,
        "ease_factor": card.ease_factor,
        "next_review": str(card.next_review),
        "mistake_mastered": mistake_mastered,
        "mastery_progress": min(card.repetitions, MASTERY_REVIEWS),
        "mastery_goal": MASTERY_REVIEWS,
    }
