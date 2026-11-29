"""Live voice over LiveKit WebRTC, with the Pipecat WebSocket as fallback."""

from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, WebSocket

from app.api.deps import CurrentLearner, DbSession
from app.api.live_access import call_learner_id
from app.api.routes.live_pipecat import pipecat_call
from app.core.config import settings
from app.schemas.live import LiveStart
from app.services.bausteine.voice import brick_relay
from app.services.live.call_setup import prepare_livekit_call
from app.services.live.livekit import (
    generate_livekit_token,
    get_livekit_session_status,
    is_livekit_configured,
    start_livekit_session,
)
from app.services.live.persistence import (
    board_note_saver,
    learner_correction_saver,
    transcript_saver,
)

router = APIRouter(prefix="/api/mira/live", tags=["mira-live"])


@router.post("/livekit/token")
async def livekit_token(start: LiveStart, learner: CurrentLearner, db: DbSession) -> dict[str, Any]:
    """Generate LiveKit room tokens and launch Mira voice agent in the room."""
    if not is_livekit_configured():
        raise HTTPException(
            503,
            "LiveKit ist nicht konfiguriert. Bitte trage LIVEKIT_URL, LIVEKIT_API_KEY und LIVEKIT_API_SECRET in die .env-Datei ein.",
        )
    if not settings.DEEPGRAM_API_KEY:
        raise HTTPException(503, "LiveKit Voice Agent benötigt DEEPGRAM_API_KEY.")

    session_id = uuid4().hex[:12]
    room_name = f"mira-live-{session_id}"
    setup = await prepare_livekit_call(db, learner.id, start)
    user_id, learner, conversation_id = setup.user_id, setup.learner, setup.conversation_id
    thread_history, instructions = setup.thread_history, setup.instructions

    client_token = generate_livekit_token(
        room_name=room_name,
        identity="learner",
        name=learner.name,
        can_publish=True,
        can_subscribe=True,
    )
    agent_token = generate_livekit_token(
        room_name=room_name,
        identity="mira-agent",
        name="Mira (Deutschlehrerin)",
        can_publish=True,
        can_subscribe=True,
    )

    bricks = brick_relay(user_id, conversation_id, setup.brick_goals, session_id=session_id, history=thread_history)
    save_transcript = transcript_saver(user_id, conversation_id, "livekit", session_id)

    # Keep a strong reference to the worker and expose its connection state to the client.
    start_livekit_session(
        session_id,
        {
            "room_name": room_name,
            "agent_token": agent_token,
            "instructions": instructions,
            "scenario_id": start.scenario,
            "user_id": user_id,
            "pace": start.pace,
            "on_board_action": board_note_saver(user_id, start.scenario, "livekit"),
            "on_transcript": bricks.listening(save_transcript) if bricks else save_transcript,
            "brick_goals": bricks,
            "on_learner_correction": learner_correction_saver(user_id, start.scenario, start.tafel_session_id),
            "conversation_history": thread_history
            or [entry.model_dump() for entry in start.conversation_history],
            "resume_session": start.resume_session or bool(thread_history),
            "initial_turn_id": start.initial_turn_id,
            "session_id": session_id,
            "tts_voice": start.tts_voice,
            "tts_rate": start.tts_rate,
            "tts_volume": start.tts_volume,
            "tts_pitch": start.tts_pitch,
            "exam_topic": start.exam_topic,
            "learner_name": learner.name,
            "openrouter_key": setup.openrouter_key,
            "exam_level": setup.exam_level,
        },
    )

    return {
        "url": settings.LIVEKIT_URL,
        "room_name": room_name,
        "token": client_token,
        "conversation_id": conversation_id,
        "session_id": session_id,
    }


@router.get("/livekit/session/{session_id}")
async def livekit_session_status(session_id: str, learner: CurrentLearner) -> dict[str, str]:
    """Return the local Pipecat agent's LiveKit startup state for the learner's current call."""
    status = get_livekit_session_status(session_id, learner.id)
    if status is None:
        raise HTTPException(404, "LiveKit-Sitzung wurde nicht gefunden.")
    return status


@router.websocket("/livekit")
async def livekit_call_fallback(socket: WebSocket, user_id: int = Depends(call_learner_id)) -> None:
    """LiveKit WebSocket endpoint providing direct fallback or testing capability."""
    await pipecat_call(socket, user_id)
