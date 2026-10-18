"""Review cards (``flashcards``) of the learner."""

from collections.abc import Sequence
from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.flashcard import Flashcard


async def due_cards(db: AsyncSession, user_id: int, today: date) -> Sequence[Flashcard]:
    """Cards due today or earlier, longest overdue first."""
    rows = await db.scalars(
        select(Flashcard)
        .where(Flashcard.user_id == user_id, Flashcard.next_review <= today)
        .order_by(Flashcard.next_review.asc(), Flashcard.id.asc())
    )
    return rows.all()


async def cards_from(db: AsyncSession, user_id: int, source: str) -> Sequence[Flashcard]:
    rows = await db.scalars(
        select(Flashcard).where(Flashcard.user_id == user_id, Flashcard.source == source).order_by(Flashcard.id)
    )
    return rows.all()


async def get_users_card(db: AsyncSession, user_id: int, card_id: int) -> Flashcard | None:
    card = await db.get(Flashcard, card_id)
    return card if card is not None and card.user_id == user_id else None


async def all_cards(db: AsyncSession, user_id: int) -> Sequence[Flashcard]:
    return (await db.scalars(select(Flashcard).where(Flashcard.user_id == user_id))).all()


async def delete_all(db: AsyncSession, user_id: int) -> None:
    await db.execute(delete(Flashcard).where(Flashcard.user_id == user_id))
