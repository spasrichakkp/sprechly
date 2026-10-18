"""Typed conversation with Mira (/turn), 'ask Mira' about a board item, and the legacy state socket."""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from loguru import logger

from app.api.deps import CurrentLearner, DbSession, TeacherConfig
from app.schemas.tutor import MiraTurnResponse, TurnRequest
from app.schemas.whiteboard import WhiteboardExplainRequest
from app.services.tutor.service import mira_service
from app.services.tutor.turns import explain_board_item, handle_typed_turn

router = APIRouter(prefix="/api/mira", tags=["mira-tutor"])


@router.post("/turn", response_model=MiraTurnResponse)
async def submit_turn(
    data: TurnRequest, db: DbSession, learner: CurrentLearner, cfg: TeacherConfig
) -> MiraTurnResponse:
    return await handle_typed_turn(db, learner, cfg, data)


@router.post("/whiteboard/explain", response_model=MiraTurnResponse)
async def explain_whiteboard_item(
    data: WhiteboardExplainRequest, db: DbSession, learner: CurrentLearner, cfg: TeacherConfig
) -> MiraTurnResponse:
    """Student clicks 'Ask Mira about this' on a sticky note or sentence bracket on the board."""
    return await explain_board_item(db, learner, cfg, data)


@router.websocket("/ws")
async def mira_websocket(websocket: WebSocket):
    """
    WebSocket endpoint for real-time streaming communication and avatar state synchronization.
    Broadcasts state: 'idle' | 'listening' | 'thinking' | 'speaking'.
    """
    await websocket.accept()
    try:
        # Initial greeting
        await websocket.send_json({
            "type": "status",
            "state": "idle",
            "message": "Connected to Mira."
        })

        while True:
            data = await websocket.receive_json()
            event_type = data.get("type", "")

            if event_type == "state_change":
                # Real-time state change from client (e.g. mic pressed -> listening)
                state = data.get("state", "idle")
                await websocket.send_json({
                    "type": "status",
                    "state": state
                })

            elif event_type == "user_utterance":
                text = data.get("text", "")
                mode = data.get("mode", "conversation")

                # Transition to thinking
                await websocket.send_json({
                    "type": "status",
                    "state": "thinking"
                })

                # Process turn
                res = await mira_service.generate_turn(
                    user_text=text,
                    mode=mode,
                    scenario="flat_hunting"
                )

                # Transition to speaking and return response
                await websocket.send_json({
                    "type": "turn_response",
                    "state": "speaking",
                    "german_text": res.german_text,
                    "english_translation": res.english_translation,
                    "avatar_mood": res.avatar_mood,
                    "corrections": [c.model_dump() for c in res.corrections]
                })

    except WebSocketDisconnect:
        logger.info("Mira WebSocket client disconnected.")
    except Exception as err:
        logger.error(f"Error in Mira WebSocket: {err}")
