"""Live voice: provider availability and the direct OpenAI Realtime WebRTC call."""

import json

import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from loguru import logger

from app.api.deps import CurrentLearner, DbSession
from app.core.config import settings
from app.repositories.learners import get_teacher_config
from app.schemas.live import LiveAvailability, LiveOffer
from app.services.learner.api_keys import MISSING_KEY_MESSAGE, key_status
from app.services.learner.identity import learner_identity
from app.services.live.call_setup import FREE_CONVERSATION, scenario_role
from app.services.live.livekit import is_livekit_configured
from app.services.live.prompts import live_session_config
from app.services.llm.openrouter import model_chain

router = APIRouter(prefix="/api/mira/live", tags=["mira-live"])


@router.get("/config", response_model=LiveAvailability)
async def availability(learner: CurrentLearner) -> LiveAvailability:
    """Which live providers this learner can use: OpenRouter ones need their own key."""
    gemini_configured = bool(settings.GEMINI_API_KEY)
    openrouter_configured = key_status(learner).configured
    openai_configured = bool(settings.OPENAI_API_KEY)
    pipecat_configured = bool(openrouter_configured and settings.DEEPGRAM_API_KEY)
    livekit_configured = bool(
        is_livekit_configured()
        and openrouter_configured
        and settings.DEEPGRAM_API_KEY
    )
    configured = (
        gemini_configured
        or openrouter_configured
        or openai_configured
        or pipecat_configured
        or livekit_configured
    )
    preferred = (
        "pipecat"
        if pipecat_configured
        else (
            "livekit"
            if livekit_configured
            else (
                "openrouter"
                if openrouter_configured
                else ("gemini" if gemini_configured else "openai")
            )
        )
    )
    model = (
        f"pipecat+{model_chain(settings.MIRA_PIPECAT_MODEL)[0]}"
        if pipecat_configured
        else (
            f"livekit+{model_chain(settings.MIRA_PIPECAT_MODEL)[0]}"
            if livekit_configured
            else (
                settings.MIRA_OPENROUTER_AUDIO_MODEL
                if openrouter_configured
                else (
                    settings.MIRA_GEMINI_LIVE_MODEL
                    if gemini_configured
                    else settings.MIRA_REALTIME_MODEL
                )
            )
        )
    )
    if pipecat_configured and livekit_configured:
        msg = "Ready for live spoken conversation with Pipecat (Deepgram Nova-3 + Mira's selected replay voice + OpenRouter, Primary) and LiveKit (WebRTC)."
    elif pipecat_configured:
        msg = "Ready for live spoken conversation with Pipecat (Deepgram Nova-3 + Mira's selected replay voice + OpenRouter)."
    elif livekit_configured:
        msg = (
            "Ready for live spoken conversation with LiveKit WebRTC (Deepgram Nova-3 + OpenRouter)."
        )
    elif openrouter_configured:
        msg = "Ready for live spoken conversation with OpenRouter Audio."
    elif gemini_configured:
        msg = "Ready for live spoken conversation with Google Gemini Realtime."
    elif not openrouter_configured:
        msg = MISSING_KEY_MESSAGE
    else:
        msg = "Live voice needs DEEPGRAM_API_KEY (or GEMINI_API_KEY) in server .env."

    return LiveAvailability(
        configured=configured,
        model=model,
        openai_configured=openai_configured,
        gemini_configured=gemini_configured,
        pipecat_configured=pipecat_configured,
        livekit_configured=livekit_configured,
        preferred_provider=preferred,
        message=msg,
    )


@router.post("/call")
async def create_call(data: LiveOffer, user: CurrentLearner, db: DbSession) -> Response:
    if not settings.OPENAI_API_KEY:
        raise HTTPException(503, "Configure OPENAI_API_KEY on the server and restart Mira.")
    if not data.sdp.startswith("v=0"):
        raise HTTPException(422, "Invalid WebRTC offer.")

    cfg = await get_teacher_config(db, user.id)
    role = await scenario_role(db, user.id, data.scenario)
    if role is None:
        if data.scenario != FREE_CONVERSATION:
            raise HTTPException(404, "Conversation scenario not found.")
        role = "Have an everyday German conversation. Start by asking about their day."

    session = live_session_config(
        cfg.cefr_level if cfg else "A2",
        cfg.explanation_language if cfg else "en",
        role,
        data.pace,
        learner=learner_identity(user),
    )
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=5.0)) as client:
            result = await client.post(
                "https://api.openai.com/v1/realtime/calls",
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                files={
                    "sdp": (None, data.sdp, "application/sdp"),
                    "session": (None, json.dumps(session), "application/json"),
                },
            )
    except httpx.HTTPError as error:
        logger.bind(event="mira_live_connect_failed", error_type=type(error).__name__).warning(
            "Live voice provider unreachable"
        )
        raise HTTPException(
            502, "Could not reach live voice. Check the connection and try again."
        ) from error
    if not result.is_success:
        logger.bind(event="mira_live_provider_rejected", status=result.status_code).warning(
            "Live voice handshake rejected"
        )
        message = {
            401: "The server's OpenAI API key was rejected.",
            403: "This OpenAI project does not have access to the configured Realtime model.",
            429: "Live voice quota or rate limit reached. Check OpenAI API billing and limits.",
        }.get(
            result.status_code,
            "Live voice could not start. Check the configured Realtime model and retry.",
        )
        raise HTTPException(502, message)
    return Response(
        result.content, media_type="application/sdp", headers={"Cache-Control": "no-store"}
    )
