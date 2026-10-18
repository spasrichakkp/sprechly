"""The learner's study plan (review cards hang off it)."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.study_plan import StudyPlan


async def active_study_plan_id(db: AsyncSession, user_id: int) -> int | None:
    return await db.scalar(
        select(StudyPlan.id)
        .where(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True))
        .order_by(StudyPlan.id.desc())
        .limit(1)
    )
