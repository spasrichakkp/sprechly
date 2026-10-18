"""Live voice over OpenRouter audio models (WebSocket)."""

import asyncio
from contextlib import suppress

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.live_access import call_learner_id
from app.core.database import get_db
from app.schemas.live import LiveStart
from app.services.learner.api_keys import MISSING_KEY_MESSAGE
from app.services.live.call_setup import prepare_audio_model_call
from app.services.live.openrouter_call import run_openrouter_audio_call

router = APIRouter(prefix="/api/mira/live", tags=["mira-live"])


@router.websocket("/openrouter")
async def openrouter_call(
    socket: WebSocket, user_id: int = Depends(call_learner_id), db: AsyncSession = Depends(get_db)
) -> None:
    await socket.accept()
    try:
        start = LiveStart.model_validate(await asyncio.wait_for(socket.receive_json(), timeout=15))
        setup = await prepare_audio_model_call(db, user_id, start)
        if not setup.openrouter_key:  # runs only on the learner's own key
            await socket.send_json({"type": "error", "message": MISSING_KEY_MESSAGE, "code": "openrouter_key_missing"})
            return
        await run_openrouter_audio_call(socket, start, setup)
    except (TimeoutError, WebSocketDisconnect):
        pass
    except (ValueError, RuntimeError) as error:
        logger.bind(event="mira_live_session_closed", error_type=type(error).__name__).warning(
            "Live session closed"
        )
    finally:
        with suppress(RuntimeError, WebSocketDisconnect):
            await socket.close()
