"""Evaluated exam rounds (reports) of the learner."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.models.mira import ExamLevel, MiraExamAttempt


def level_condition(column: Any, level: ExamLevel) -> ColumnElement[bool]:
    """Rows saved before B2 existed have no level; they are B1."""
    if level == ExamLevel.B1:
        return or_(column == ExamLevel.B1.value, column.is_(None))
    return column == level.value


async def attempts_at_level(db: AsyncSession, user_id: int, level: ExamLevel) -> Sequence[MiraExamAttempt]:
    """Every report of the level, oldest first."""
    rows = await db.scalars(
        select(MiraExamAttempt)
        .where(MiraExamAttempt.user_id == user_id, level_condition(MiraExamAttempt.level, level))
        .order_by(MiraExamAttempt.created_at.asc())
    )
    return rows.all()


async def latest_attempt(
    db: AsyncSession, user_id: int, teil: int, level: ExamLevel
) -> MiraExamAttempt | None:
    return await db.scalar(
        select(MiraExamAttempt)
        .where(
            MiraExamAttempt.user_id == user_id,
            MiraExamAttempt.teil == teil,
            level_condition(MiraExamAttempt.level, level),
        )
        .order_by(MiraExamAttempt.created_at.desc())
        .limit(1)
    )


async def list_attempts(
    db: AsyncSession, user_id: int, level: ExamLevel | None = None, teil: int | None = None
) -> Sequence[MiraExamAttempt]:
    """Reports newest first, optionally of one level and one Teil."""
    query = select(MiraExamAttempt).where(MiraExamAttempt.user_id == user_id)
    if level is not None:
        query = query.where(level_condition(MiraExamAttempt.level, level))
    if teil is not None:
        query = query.where(MiraExamAttempt.teil == teil)
    return (await db.scalars(query.order_by(MiraExamAttempt.created_at.desc()))).all()


async def get_attempt(db: AsyncSession, user_id: int, attempt_id: str) -> MiraExamAttempt | None:
    return await db.scalar(
        select(MiraExamAttempt).where(
            MiraExamAttempt.id == attempt_id, MiraExamAttempt.user_id == user_id
        )
    )


async def attempts_since(db: AsyncSession, user_id: int, since: datetime) -> Sequence[MiraExamAttempt]:
    """Reports of every level made since a moment."""
    rows = await db.scalars(
        select(MiraExamAttempt).where(MiraExamAttempt.user_id == user_id, MiraExamAttempt.created_at >= since)
    )
    return rows.all()
