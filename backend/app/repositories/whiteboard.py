"""Items on the Tafel (``mira_whiteboard_items``): notes, brackets, drawings, corrections."""

import json
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.core.clock import utc_now
from app.models.mira import MiraWhiteboardItem

LEARNER_CORRECTION = "learner_correction"


def _scenario_filter(scenario_id: str) -> ColumnElement[bool]:
    # Corrections of the learner's sentences belong to the learner, not to a scenario:
    # the Tafel shows them whichever scenario is active.
    return or_(
        MiraWhiteboardItem.scenario_id == scenario_id,
        MiraWhiteboardItem.item_type == LEARNER_CORRECTION,
    )


async def get_item(db: AsyncSession, user_id: int, item_id: str) -> MiraWhiteboardItem | None:
    return await db.scalar(
        select(MiraWhiteboardItem).where(MiraWhiteboardItem.id == item_id, MiraWhiteboardItem.user_id == user_id)
    )


async def list_items(db: AsyncSession, user_id: int, scenario_id: str | None = None) -> Sequence[MiraWhiteboardItem]:
    stmt = select(MiraWhiteboardItem).where(MiraWhiteboardItem.user_id == user_id)
    if scenario_id:
        stmt = stmt.where(_scenario_filter(scenario_id))
    return (await db.scalars(stmt.order_by(MiraWhiteboardItem.created_at.asc()))).all()


async def all_items(db: AsyncSession, user_id: int) -> Sequence[MiraWhiteboardItem]:
    rows = await db.scalars(
        select(MiraWhiteboardItem)
        .where(MiraWhiteboardItem.user_id == user_id)
        .order_by(MiraWhiteboardItem.created_at.asc(), MiraWhiteboardItem.id.asc())
    )
    return rows.all()


async def delete_items(db: AsyncSession, user_id: int, scenario_id: str | None = None) -> None:
    stmt = delete(MiraWhiteboardItem).where(MiraWhiteboardItem.user_id == user_id)
    if scenario_id:
        stmt = stmt.where(_scenario_filter(scenario_id))
    await db.execute(stmt)


def add_item(
    db: AsyncSession,
    *,
    item_id: str,
    user_id: int,
    scenario_id: str,
    item_type: str,
    data: Mapping[str, Any],
    created_by: str,
    ensure_ascii: bool = True,
) -> MiraWhiteboardItem:
    now = utc_now()
    item = MiraWhiteboardItem(
        id=item_id,
        user_id=user_id,
        scenario_id=scenario_id,
        item_type=item_type,
        data_json=json.dumps(dict(data), ensure_ascii=ensure_ascii),
        created_by=created_by,
        created_at=now,
        updated_at=now,
    )
    db.add(item)
    return item


async def items_with_ids(db: AsyncSession, user_id: int, item_ids: Sequence[str]) -> Sequence[MiraWhiteboardItem]:
    rows = await db.scalars(
        select(MiraWhiteboardItem).where(MiraWhiteboardItem.user_id == user_id, MiraWhiteboardItem.id.in_(item_ids))
    )
    return rows.all()


async def item_owner(db: AsyncSession, item_id: str) -> int | None:
    """The learner an item id belongs to (ids are global), or None when it is free."""
    return await db.scalar(select(MiraWhiteboardItem.user_id).where(MiraWhiteboardItem.id == item_id))


async def learner_corrections_since(db: AsyncSession, user_id: int, since: datetime) -> Sequence[MiraWhiteboardItem]:
    """The learner's corrected sentences (Tafel cards) since a moment."""
    rows = await db.scalars(
        select(MiraWhiteboardItem).where(
            MiraWhiteboardItem.user_id == user_id,
            MiraWhiteboardItem.item_type == "learner_correction",
            MiraWhiteboardItem.created_at >= since,
        )
    )
    return rows.all()
