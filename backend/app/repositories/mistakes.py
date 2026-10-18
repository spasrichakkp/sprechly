"""The mistake notebook (``mira_mistakes``) outside the exam learning targets."""

from collections.abc import Iterable, Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mira import MiraMistake
from app.schemas.tutor import CorrectionItem


def add_corrections(db: AsyncSession, user_id: int, corrections: Iterable[CorrectionItem]) -> None:
    for corr in corrections:
        db.add(
            MiraMistake(
                user_id=user_id,
                original_text=corr.original,
                corrected_text=corr.corrected,
                category=corr.category,
                reason_english=corr.reason,
                retry_prompt=corr.retry_question,
                mastered=False,
            )
        )


async def open_mistakes(db: AsyncSession, user_id: int, limit: int) -> Sequence[MiraMistake]:
    """Open mistakes, newest first."""
    rows = await db.scalars(
        select(MiraMistake)
        .where(MiraMistake.user_id == user_id, MiraMistake.mastered.is_(False))
        .order_by(MiraMistake.created_at.desc(), MiraMistake.id.desc())
        .limit(limit)
    )
    return rows.all()


async def mastered_count(db: AsyncSession, user_id: int) -> int:
    count = await db.scalar(
        select(func.count(MiraMistake.id)).where(
            MiraMistake.user_id == user_id, MiraMistake.mastered.is_(True)
        )
    )
    return int(count or 0)


async def all_mistakes(db: AsyncSession, user_id: int) -> Sequence[MiraMistake]:
    return (await db.scalars(select(MiraMistake).where(MiraMistake.user_id == user_id))).all()


async def delete_all(db: AsyncSession, user_id: int) -> None:
    await db.execute(delete(MiraMistake).where(MiraMistake.user_id == user_id))


async def open_category_counts(db: AsyncSession, user_id: int) -> list[tuple[str, int]]:
    rows = await db.execute(
        select(MiraMistake.category, func.count(MiraMistake.id))
        .where(MiraMistake.user_id == user_id, MiraMistake.mastered.is_(False))
        .group_by(MiraMistake.category)
    )
    return [(category, count) for category, count in rows.all()]


async def mistakes_in_categories(db: AsyncSession, user_id: int, categories: Iterable[str]) -> Sequence[MiraMistake]:
    rows = await db.scalars(
        select(MiraMistake).where(MiraMistake.user_id == user_id, MiraMistake.category.in_(list(categories)))
    )
    return rows.all()
