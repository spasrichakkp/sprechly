"""Exam learning targets (``MiraMistake`` rows with an exam prefix) and their evidence."""

from collections.abc import Iterable, Sequence

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.models.mira import MiraMistake, MiraMistakeEvidence
from app.services.exam.levels import EXAM_TARGET_PREFIXES


def exam_target_condition() -> ColumnElement[bool]:
    return or_(*(MiraMistake.category.like(f"{prefix}%") for prefix in EXAM_TARGET_PREFIXES))


async def open_targets(db: AsyncSession, user_id: int) -> Sequence[MiraMistake]:
    """Not yet mastered exam targets, newest first."""
    rows = await db.scalars(
        select(MiraMistake)
        .where(
            MiraMistake.user_id == user_id,
            MiraMistake.mastered.is_(False),
            exam_target_condition(),
        )
        .order_by(MiraMistake.created_at.desc())
    )
    return rows.all()


async def all_targets(db: AsyncSession, user_id: int) -> list[MiraMistake]:
    rows = await db.scalars(
        select(MiraMistake).where(MiraMistake.user_id == user_id, exam_target_condition())
    )
    return list(rows.all())


async def get_target(
    db: AsyncSession, user_id: int, target_id: int, *, open_only: bool = False
) -> MiraMistake | None:
    query = select(MiraMistake).where(
        MiraMistake.id == target_id, MiraMistake.user_id == user_id, exam_target_condition()
    )
    if open_only:
        query = query.where(MiraMistake.mastered.is_(False))
    return await db.scalar(query)


async def get_open_target(db: AsyncSession, user_id: int, target_id: int) -> MiraMistake | None:
    """Any open mistake of the learner (mastery checks may name any open target)."""
    return await db.scalar(
        select(MiraMistake).where(
            MiraMistake.id == target_id,
            MiraMistake.user_id == user_id,
            MiraMistake.mastered.is_(False),
        )
    )


async def evidence_of(db: AsyncSession, target_id: int) -> Sequence[MiraMistakeEvidence]:
    rows = await db.scalars(
        select(MiraMistakeEvidence)
        .where(MiraMistakeEvidence.target_id == target_id)
        .order_by(MiraMistakeEvidence.created_at.asc(), MiraMistakeEvidence.id.asc())
    )
    return rows.all()


async def evidence_by_target(
    db: AsyncSession, target_ids: Iterable[int]
) -> dict[int, list[MiraMistakeEvidence]]:
    """Evidence of many targets in one query, grouped by target."""
    ids = list(target_ids)
    grouped: dict[int, list[MiraMistakeEvidence]] = {target_id: [] for target_id in ids}
    if not ids:
        return grouped
    rows = await db.scalars(
        select(MiraMistakeEvidence)
        .where(MiraMistakeEvidence.target_id.in_(ids))
        .order_by(MiraMistakeEvidence.created_at.asc(), MiraMistakeEvidence.id.asc())
    )
    for event in rows.all():
        grouped[event.target_id].append(event)
    return grouped


async def has_evidence(db: AsyncSession, target_id: int, attempt_id: str) -> bool:
    existing = await db.scalar(
        select(MiraMistakeEvidence.id).where(
            MiraMistakeEvidence.target_id == target_id,
            MiraMistakeEvidence.attempt_id == attempt_id,
        )
    )
    return existing is not None


async def oldest_open_targets(db: AsyncSession, user_id: int, limit: int) -> Sequence[MiraMistake]:
    """The longest-open exam targets first (a coach recycles them)."""
    rows = await db.scalars(
        select(MiraMistake)
        .where(MiraMistake.user_id == user_id, MiraMistake.mastered.is_(False), exam_target_condition())
        .order_by(MiraMistake.created_at.asc())
        .limit(limit)
    )
    return rows.all()
