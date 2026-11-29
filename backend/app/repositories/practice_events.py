"""Practice events (``practice_events``): review-card ratings and own fixes, scoped by learner."""

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.practice import PracticeEvent


async def own_fix(db: AsyncSession, user_id: int, ref: str) -> PracticeEvent | None:
    return await db.scalar(select(PracticeEvent).where(PracticeEvent.user_id == user_id, PracticeEvent.ref == ref))


def add_event(db: AsyncSession, event: PracticeEvent) -> None:
    db.add(event)


async def events_since(db: AsyncSession, user_id: int, since: datetime) -> Sequence[PracticeEvent]:
    rows = await db.scalars(
        select(PracticeEvent)
        .where(PracticeEvent.user_id == user_id, PracticeEvent.created_at >= since)
        .order_by(PracticeEvent.created_at.asc())
    )
    return rows.all()


async def all_events(db: AsyncSession, user_id: int) -> Sequence[PracticeEvent]:
    rows = await db.scalars(
        select(PracticeEvent).where(PracticeEvent.user_id == user_id).order_by(PracticeEvent.created_at.asc())
    )
    return rows.all()


async def delete_all(db: AsyncSession, user_id: int) -> None:
    await db.execute(delete(PracticeEvent).where(PracticeEvent.user_id == user_id))
