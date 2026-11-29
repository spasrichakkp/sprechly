"""Live voice over the Pipecat pipeline (Deepgram STT, OpenRouter, Aura-2/Edge TTS)."""

import asyncio
import json
import time
from contextlib import suppress
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from loguru import logger

from app.api.live_access import call_learner_id
from app.core.database import AsyncSessionLocal
from app.core.errors import DomainError, NotFoundError
from app.schemas.live import LiveStart
from app.services.bausteine.voice import brick_relay
from app.services.live.call_setup import CallSetup, prepare_pipecat_call
from app.services.live.persistence import (
    board_note_saver,
    learner_correction_saver,
    transcript_saver,
)
from app.services.live.pipecat.session import run_pipecat_session

router = APIRouter(prefix="/api/mira/live", tags=["mira-live"])


def _log(event: str, level: str = "info", **fields: Any) -> None:
    """One structured JSON diagnostics line (never transcript text)."""
    getattr(logger, level)(json.dumps({"event": event, **fields}, separators=(",", ":")))


def _session_options(socket: WebSocket, start: LiveStart, setup: CallSetup, session_id: str) -> dict[str, Any]:
    """The browser's start message and the prepared call, as ``run_pipecat_session`` arguments."""
    user_id, conversation_id, thread_history = setup.user_id, setup.conversation_id, setup.thread_history
    bricks = brick_relay(user_id, conversation_id, setup.brick_goals, session_id=session_id, history=thread_history)
    save_transcript = transcript_saver(user_id, conversation_id, "pipecat", session_id)
    return {
        "websocket": socket,
        "instructions": setup.instructions,
        "scenario_id": start.scenario,
        "user_id": user_id,
        "sample_rate": start.sample_rate,
        "pace": start.pace,
        "on_board_action": board_note_saver(user_id, start.scenario, "pipecat"),
        "on_transcript": bricks.listening(save_transcript) if bricks else save_transcript,
        "brick_goals": bricks,
        "on_learner_correction": learner_correction_saver(user_id, start.scenario, start.tafel_session_id),
        "exam_mode": start.exam_mode if start.exam_teil else None,
        "exam_teil": start.exam_teil,
        "exam_topic": start.exam_topic,
        "exam_level": setup.exam_level,
        "learner_name": setup.learner.name,
        "exam_stage": start.exam_stage,
        "exam_stage_elapsed": start.exam_stage_elapsed,
        "exam_step": start.exam_step,
        "exam_full_topics": tuple(start.exam_full_topics or ()),
        "who_starts": "user" if start.resume_session or start.conversation_history else start.who_starts,
        "resume_session": start.resume_session or bool(thread_history),
        "conversation_history": (
            thread_history
            if conversation_id is not None
            else [entry.model_dump() for entry in start.conversation_history]
        ),
        "initial_turn_id": start.initial_turn_id,
        "session_id": session_id,
        "tts_voice": start.tts_voice,
        "tts_rate": start.tts_rate,
        "tts_volume": start.tts_volume,
        "tts_pitch": start.tts_pitch,
        "openrouter_key": setup.openrouter_key,
    }


@router.websocket("/pipecat")
async def pipecat_call(socket: WebSocket, user_id: int = Depends(call_learner_id)) -> None:
    """Pipecat real-time modular voice pipeline with local Silero VAD and synchronized scratchpad."""
    await socket.accept()
    session_id = uuid4().hex[:12]
    started_at = time.monotonic()
    _log("pipecat_websocket_accepted", session_id=session_id)
    try:
        start = LiveStart.model_validate(await asyncio.wait_for(socket.receive_json(), timeout=15))
        _log(
            "pipecat_handshake_received",
            session_id=session_id,
            scenario_id=start.scenario,
            exam_mode=start.exam_mode,
            exam_teil=start.exam_teil,
            sample_rate=start.sample_rate,
            history_items=len(start.conversation_history),
            resumed=start.resume_session,
            teaching_mode=start.teaching_mode,
        )
        async with AsyncSessionLocal() as db:
            try:
                setup = await prepare_pipecat_call(db, user_id, start)
            except NotFoundError:
                await socket.send_json({"type": "error", "message": "Mira conversation not found."})
                await socket.close(code=1008)
                return
            except DomainError as refused:  # e.g. no OpenRouter key saved for this account
                await socket.send_json({"type": "error", "message": refused.detail, "code": "openrouter_key_missing"})
                await socket.close(code=1008)
                return
        if setup.conversation_id is not None:
            await socket.send_json({"type": "conversation_started", "conversation_id": setup.conversation_id})
        await run_pipecat_session(**_session_options(socket, start, setup, session_id))
    except TimeoutError:
        _log("pipecat_handshake_timeout", "warning", session_id=session_id)
    except WebSocketDisconnect as disconnect:
        _log(
            "pipecat_websocket_disconnected",
            session_id=session_id,
            code=disconnect.code,
            duration_ms=round((time.monotonic() - started_at) * 1000),
        )
    except Exception as error:
        _log(
            "pipecat_route_error",
            "error",
            session_id=session_id,
            error_type=type(error).__name__,
            error=str(error)[:500],
            duration_ms=round((time.monotonic() - started_at) * 1000),
        )
        logger.exception(f"Pipecat WebSocket route exception (session_id={session_id})")
        with suppress(Exception):
            await socket.send_json({"type": "error", "message": f"Pipecat Live Fehler: {error}"})
    finally:
        with suppress(RuntimeError, WebSocketDisconnect):
            await socket.close()
