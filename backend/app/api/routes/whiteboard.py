"""The Tafel: sessions, board items, and Tafel checks of typed sentences."""

from fastapi import APIRouter

from app.api.deps import CurrentLearner, DbSession
from app.core.serialization import load_json
from app.schemas.whiteboard import (
    TafelCheckRequest,
    TafelCorrectionsResponse,
    TafelSessionSummary,
    WhiteboardItemCreate,
    WhiteboardItemResponse,
)
from app.services.tafel.board import (
    board_items,
    clear_board,
    delete_item,
    item_response,
    save_item,
    session_summaries,
)
from app.services.tafel.checks import check_typed_text

router = APIRouter(prefix="/api/mira", tags=["mira-tafel"])


@router.get("/tafel/sessions", response_model=list[TafelSessionSummary])
async def list_tafel_sessions(db: DbSession, learner: CurrentLearner) -> list[TafelSessionSummary]:
    """Every Tafel session that has something on it, newest first."""
    return await session_summaries(db, learner.id)


@router.get("/whiteboard", response_model=list[WhiteboardItemResponse])
async def get_whiteboard_items(
    db: DbSession,
    learner: CurrentLearner,
    scenario_id: str | None = None,
    tafel_session_id: str | None = None,
) -> list[WhiteboardItemResponse]:
    return await board_items(db, learner.id, scenario_id, tafel_session_id)


@router.post("/whiteboard/item", response_model=WhiteboardItemResponse)
async def save_whiteboard_item(
    data: WhiteboardItemCreate, db: DbSession, learner: CurrentLearner
) -> WhiteboardItemResponse:
    item = await save_item(db, learner.id, data)
    await db.commit()
    await db.refresh(item)
    return item_response(item, load_json(item.data_json, {}))


@router.delete("/whiteboard/item/{item_id}", response_model=None)
async def delete_whiteboard_item(item_id: str, db: DbSession, learner: CurrentLearner) -> dict[str, str]:
    await delete_item(db, learner.id, item_id)
    await db.commit()
    return {"status": "deleted", "id": item_id}


@router.delete("/whiteboard/clear", response_model=None)
async def clear_whiteboard(
    db: DbSession,
    learner: CurrentLearner,
    scenario_id: str | None = None,
    tafel_session_id: str | None = None,
) -> dict[str, str]:
    await clear_board(db, learner.id, scenario_id, tafel_session_id)
    await db.commit()
    return {"status": "cleared"}


@router.post("/tafel/check", response_model=TafelCorrectionsResponse)
async def check_typed_sentence_for_tafel(
    data: TafelCheckRequest, db: DbSession, learner: CurrentLearner
) -> TafelCorrectionsResponse:
    """Check a typed Einfach Reden message for the Tafel (live calls do this themselves).

    Runs beside /turn, so Mira's reply is never delayed by the correction check.
    """
    corrections = await check_typed_text(db, learner.id, data.text, data.scenario_id, data.tafel_session_id)
    return TafelCorrectionsResponse(corrections=corrections)
