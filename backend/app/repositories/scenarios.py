"""The learner's own conversation scenarios (``mira_scenarios``)."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mira import MiraScenario


async def get_users_scenario(db: AsyncSession, user_id: int, scenario_id: str) -> MiraScenario | None:
    return await db.scalar(
        select(MiraScenario).where(MiraScenario.id == scenario_id, MiraScenario.user_id == user_id)
    )


async def list_users_scenarios(db: AsyncSession, user_id: int) -> Sequence[MiraScenario]:
    rows = await db.scalars(
        select(MiraScenario)
        .where(MiraScenario.user_id == user_id)
        .order_by(MiraScenario.created_at.desc())
    )
    return rows.all()
