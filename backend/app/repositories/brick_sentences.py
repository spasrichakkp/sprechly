"""Sentences shown as bricks (``brick_sentences``), scoped by learner."""

from collections.abc import Collection, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bausteine import BrickSentence


async def shown_sentences(db: AsyncSession, user_id: int, source: str, limit: int) -> Sequence[BrickSentence]:
    """The newest sentences of one source that the learner has not removed."""
    rows = await db.scalars(
        select(BrickSentence)
        .where(BrickSentence.user_id == user_id, BrickSentence.source == source, BrickSentence.hidden.is_(False))
        .order_by(BrickSentence.said_at.desc(), BrickSentence.id.desc())
        .limit(limit)
    )
    return rows.all()


async def all_sentences(db: AsyncSession, user_id: int) -> Sequence[BrickSentence]:
    rows = await db.scalars(
        select(BrickSentence).where(BrickSentence.user_id == user_id).order_by(BrickSentence.id)
    )
    return rows.all()


async def sentence_by_id(db: AsyncSession, user_id: int, sentence_id: int) -> BrickSentence | None:
    return await db.scalar(
        select(BrickSentence).where(BrickSentence.id == sentence_id, BrickSentence.user_id == user_id)
    )


async def sentences_by_keys(db: AsyncSession, user_id: int, keys: Collection[str]) -> dict[str, BrickSentence]:
    rows = await db.scalars(
        select(BrickSentence).where(BrickSentence.user_id == user_id, BrickSentence.text_key.in_(keys))
    )
    return {row.text_key: row for row in rows.all()}


async def stored_keys(db: AsyncSession, user_id: int) -> set[str]:
    """Every sentence the learner has, removed ones included."""
    rows = await db.scalars(select(BrickSentence.text_key).where(BrickSentence.user_id == user_id))
    return set(rows.all())


def add_sentence(db: AsyncSession, sentence: BrickSentence) -> None:
    db.add(sentence)
