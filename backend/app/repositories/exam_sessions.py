"""Practice rounds of exam training (``mira_exam_sessions``)."""

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mira import ExamLevel, MiraExamSession
from app.repositories.exam_attempts import level_condition


async def rounds_by_start(db: AsyncSession, user_id: int) -> Sequence[MiraExamSession]:
    rows = await db.scalars(
        select(MiraExamSession).where(MiraExamSession.user_id == user_id).order_by(MiraExamSession.started_at)
    )
    return rows.all()


async def get_round(db: AsyncSession, user_id: int, session_id: str) -> MiraExamSession | None:
    row = await db.get(MiraExamSession, session_id)
    return row if row is not None and row.user_id == user_id else None


async def round_exists_for_other_user(db: AsyncSession, user_id: int, session_id: str) -> bool:
    row = await db.get(MiraExamSession, session_id)
    return row is not None and row.user_id != user_id


async def list_rounds(
    db: AsyncSession, user_id: int, level: ExamLevel | None = None, teil: int | None = None
) -> Sequence[MiraExamSession]:
    query = select(MiraExamSession).where(MiraExamSession.user_id == user_id)
    if level is not None:
        query = query.where(level_condition(MiraExamSession.level, level))
    if teil is not None:
        query = query.where(MiraExamSession.teil == teil)
    return (await db.scalars(query)).all()


async def highest_round_number(db: AsyncSession, user_id: int) -> int:
    highest = await db.scalar(
        select(func.max(MiraExamSession.round_number)).where(MiraExamSession.user_id == user_id)
    )
    return int(highest or 0)


async def rounds_since(db: AsyncSession, user_id: int, since: datetime) -> Sequence[MiraExamSession]:
    """Practice rounds started or changed since a moment (their turns carry their own times)."""
    rows = await db.scalars(
        select(MiraExamSession).where(
            MiraExamSession.user_id == user_id,
            (MiraExamSession.started_at >= since) | (MiraExamSession.updated_at >= since),
        )
    )
    return rows.all()
