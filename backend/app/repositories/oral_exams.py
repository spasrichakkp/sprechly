"""Full oral exam simulations (``mira_oral_exams``)."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mira import MiraOralExam


async def find_exam(db: AsyncSession, exam_id: str) -> MiraOralExam | None:
    """By id alone: the caller must check whose it is."""
    return await db.get(MiraOralExam, exam_id)


async def list_exams(db: AsyncSession, user_id: int) -> Sequence[MiraOralExam]:
    rows = await db.scalars(
        select(MiraOralExam).where(MiraOralExam.user_id == user_id).order_by(MiraOralExam.started_at.desc())
    )
    return rows.all()
