"""Every router of the API, in the order they are mounted, and who may call it.

Sprechly is invite-only: every router except ``PUBLIC_ROUTERS`` needs a login.
``PROTECTED_ROUTERS`` get the login check on the router; the live-call routers with
WebSockets check it per endpoint (``CurrentLearner`` for HTTP, ``call_learner_id``
for sockets), because a router-level HTTP dependency cannot serve a WebSocket.
"""

from fastapi import APIRouter, Depends, FastAPI

from app.api.deps import require_login
from app.api.routes import (
    auth,
    bausteine,
    conversations,
    exam,
    exam_sessions,
    grammatik,
    health,
    learner,
    learner_data,
    live_gemini,
    live_livekit,
    live_openrouter,
    live_pipecat,
    live_realtime,
    mock_exam,
    progress,
    satzmaschine,
    scenarios,
    speech,
    srs,
    tutor,
    whiteboard,
)

PUBLIC_ROUTERS: tuple[APIRouter, ...] = (health.router, auth.router)

PROTECTED_ROUTERS: tuple[APIRouter, ...] = (
    learner.router,
    conversations.router,
    tutor.router,
    srs.router,
    learner_data.router,
    speech.router,
    scenarios.router,
    whiteboard.router,
    live_realtime.router,
    exam.router,
    exam_sessions.router,
    satzmaschine.router,
    mock_exam.router,
    progress.router,
    bausteine.router,
    grammatik.router,
)

LIVE_SOCKET_ROUTERS: tuple[APIRouter, ...] = (
    live_openrouter.router,
    live_gemini.router,
    live_pipecat.router,
    live_livekit.router,
)

ROUTERS: tuple[APIRouter, ...] = PUBLIC_ROUTERS + PROTECTED_ROUTERS + LIVE_SOCKET_ROUTERS


def include_routers(app: FastAPI) -> None:
    for router in PUBLIC_ROUTERS + LIVE_SOCKET_ROUTERS:
        app.include_router(router)
    for router in PROTECTED_ROUTERS:
        app.include_router(router, dependencies=[Depends(require_login)])
