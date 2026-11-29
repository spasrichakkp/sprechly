"""Bausteine progress (``brick_progress``, ``brick_spoken_uses``), scoped by learner."""

from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bausteine import BrickProgress, BrickSpokenUse


async def progress_rows(db: AsyncSession, user_id: int) -> Sequence[BrickProgress]:
    return (await db.scalars(select(BrickProgress).where(BrickProgress.user_id == user_id))).all()


async def progress_of(db: AsyncSession, user_id: int, chunk_id: str) -> BrickProgress | None:
    return await db.scalar(
        select(BrickProgress).where(BrickProgress.user_id == user_id, BrickProgress.chunk_id == chunk_id)
    )


def add_progress(db: AsyncSession, progress: BrickProgress) -> None:
    db.add(progress)


async def spoken_counts(db: AsyncSession, user_id: int) -> dict[str, tuple[int, int]]:
    """Per chunk: how often it was said unprompted, and in how many sessions."""
    rows = await db.execute(
        select(
            BrickSpokenUse.chunk_id,
            func.count(BrickSpokenUse.id),
            func.count(func.distinct(BrickSpokenUse.conversation_id)),
        )
        .where(BrickSpokenUse.user_id == user_id)
        .group_by(BrickSpokenUse.chunk_id)
    )
    return {chunk_id: (uses, sessions) for chunk_id, uses, sessions in rows.all()}


def add_spoken_use(db: AsyncSession, use: BrickSpokenUse) -> None:
    db.add(use)


async def spoken_uses(db: AsyncSession, user_id: int) -> Sequence[BrickSpokenUse]:
    rows = await db.scalars(
        select(BrickSpokenUse).where(BrickSpokenUse.user_id == user_id).order_by(BrickSpokenUse.id)
    )
    return rows.all()


async def delete_all(db: AsyncSession, user_id: int) -> None:
    await db.execute(delete(BrickSpokenUse).where(BrickSpokenUse.user_id == user_id))
    await db.execute(delete(BrickProgress).where(BrickProgress.user_id == user_id))
