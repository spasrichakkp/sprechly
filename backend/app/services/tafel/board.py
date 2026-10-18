"""The Tafel board: items of a session or scenario, saves that merge, deletes, clears."""

import json
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import utc_now
from app.core.errors import ConflictError, NotFoundError
from app.core.serialization import load_json
from app.models.mira import MiraWhiteboardItem
from app.repositories import whiteboard as whiteboard_repo
from app.schemas.whiteboard import TafelSessionSummary, WhiteboardItemCreate, WhiteboardItemResponse
from app.services.tafel.sessions import load_tafel_sessions


def item_response(item: MiraWhiteboardItem, data: dict[str, Any]) -> WhiteboardItemResponse:
    return WhiteboardItemResponse(
        id=item.id,
        item_type=item.item_type,
        scenario_id=item.scenario_id,
        data=data,
        created_by=item.created_by,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


async def session_summaries(db: AsyncSession, user_id: int) -> list[TafelSessionSummary]:
    """Every Tafel session that has something on it, newest first."""
    groups = await load_tafel_sessions(db, user_id)
    summaries = [TafelSessionSummary(**group.summary()) for group in groups.values()]
    return sorted(summaries, key=lambda s: s.started_at, reverse=True)


async def board_items(
    db: AsyncSession, user_id: int, scenario_id: str | None, tafel_session_id: str | None
) -> list[WhiteboardItemResponse]:
    if tafel_session_id:
        # The Tafel shows one session at a time (one page load of the app).
        group = (await load_tafel_sessions(db, user_id)).get(tafel_session_id)
        return [item_response(item, data) for item, data in (group.items if group else [])]
    items = await whiteboard_repo.list_items(db, user_id, scenario_id)
    return [item_response(item, load_json(item.data_json, {})) for item in items]


async def save_item(db: AsyncSession, user_id: int, data: WhiteboardItemCreate) -> MiraWhiteboardItem:
    """Create an item, or merge into a stored one (caller commits)."""
    item_id = data.id or f"wb-{uuid.uuid4().hex[:10]}"
    item = await whiteboard_repo.get_item(db, user_id, item_id)
    if item is None:
        if await whiteboard_repo.item_owner(db, item_id) is not None:  # another learner's id
            raise ConflictError("Whiteboard item id is already in use")
        return whiteboard_repo.add_item(
            db,
            item_id=item_id,
            user_id=user_id,
            scenario_id=data.scenario_id,
            item_type=data.item_type,
            data=data.data,
            created_by=data.created_by,
        )
    # Merge: a moved card sends only what it draws, and must keep the fields it
    # does not know about (its Tafel session, source, turn index).
    stored = load_json(item.data_json, {})
    if not isinstance(stored, dict):
        stored = {}
    merged = {**stored, **data.data}
    if stored.get("tafel_session_id"):  # an item never moves to another session
        merged["tafel_session_id"] = stored["tafel_session_id"]
    item.item_type = data.item_type
    item.data_json = json.dumps(merged, ensure_ascii=False)
    item.updated_at = utc_now()
    return item


async def delete_item(db: AsyncSession, user_id: int, item_id: str) -> None:
    item = await whiteboard_repo.get_item(db, user_id, item_id)
    if item is None:
        raise NotFoundError("Whiteboard item not found")
    await db.delete(item)


async def clear_board(
    db: AsyncSession, user_id: int, scenario_id: str | None, tafel_session_id: str | None
) -> None:
    """Clear what the board shows; notebook entries and review cards stay."""
    if tafel_session_id:
        group = (await load_tafel_sessions(db, user_id)).get(tafel_session_id)
        for item, _ in group.items if group else []:
            await db.delete(item)
        return
    await whiteboard_repo.delete_items(db, user_id, scenario_id)
