"""Live voice over Google Gemini Live (WebSocket proxy)."""

import asyncio
from contextlib import suppress

import websockets
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.live_access import call_learner_id, provider_configured
from app.core.config import settings
from app.core.database import get_db
from app.schemas.live import LiveStart
from app.services.live.call_setup import prepare_audio_model_call
from app.services.live.gemini_call import run_gemini_live_call

router = APIRouter(prefix="/api/mira/live", tags=["mira-live"])


@router.websocket("/gemini")
async def gemini_call(
    socket: WebSocket, user_id: int = Depends(call_learner_id), db: AsyncSession = Depends(get_db)
) -> None:
    await socket.accept()
    if not await provider_configured(socket, settings.GEMINI_API_KEY, "GEMINI_API_KEY"):
        return
    try:
        start = LiveStart.model_validate(await asyncio.wait_for(socket.receive_json(), timeout=15))
        setup = await prepare_audio_model_call(db, user_id, start)
        await run_gemini_live_call(socket, start, setup)
    except (TimeoutError, WebSocketDisconnect):
        pass
    except websockets.exceptions.ConnectionClosed as close_err:
        err_text = close_err.reason or str(close_err)
        logger.bind(event="mira_gemini_connection_closed", error=err_text).warning(
            "Gemini live connection closed by upstream"
        )
        with suppress(Exception):
            await socket.send_json({"type": "error", "message": f"Gemini Live Fehler: {err_text}"})
    except Exception as error:
        logger.bind(event="mira_gemini_session_error", error=str(error)).warning(
            "Gemini live session closed"
        )
        with suppress(Exception):
            await socket.send_json({"type": "error", "message": f"Gemini Live Fehler: {error}"})
    finally:
        with suppress(RuntimeError, WebSocketDisconnect):
            await socket.close()
