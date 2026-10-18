"""LiveKit calls: room tokens and the background agent worker for each call.

The worker runs Mira's Pipecat pipeline in the room (see
app.services.live.pipecat.livekit_session); the browser polls its status here.
"""

import asyncio
import datetime
import time
from typing import Any

from loguru import logger

from app.core.config import settings
from app.services.live.pipecat.livekit_session import run_livekit_session

try:
    from livekit import api as lk_api
    from pipecat.transports.livekit.transport import (
        LiveKitTransport,  # noqa: F401  (the agent's transport)
    )

    LIVEKIT_AVAILABLE = True
except ImportError as err:
    logger.warning(f"[MiraLiveKit] LiveKit library not fully available: {err}")
    LIVEKIT_AVAILABLE = False


_livekit_session_states: dict[str, dict[str, Any]] = {}
_livekit_session_tasks: set[asyncio.Task[None]] = set()


def get_livekit_session_status(session_id: str, user_id: int) -> dict[str, str] | None:
    """Return the current worker state without exposing internal exception details.

    Only the learner who started the call sees it; for anyone else it does not exist.
    """
    state = _livekit_session_states.get(session_id)
    if state is None or state.get("user_id") != user_id:
        return None
    return {"status": str(state["status"]), "message": str(state["message"])}


def start_livekit_session(session_id: str, session_kwargs: dict[str, Any]) -> None:
    """Retain the Pipecat worker and make startup failures observable to the UI."""
    now = time.time()
    for old_id, old_state in tuple(_livekit_session_states.items()):
        if now - float(old_state.get("created_at", now)) > 900:
            _livekit_session_states.pop(old_id, None)

    owner = session_kwargs.get("user_id")
    _livekit_session_states[session_id] = {
        "status": "starting",
        "message": "Mira verbindet sich mit dem LiveKit-Raum.",
        "created_at": now,
        "user_id": owner,
    }

    def set_status(status: str) -> None:
        messages = {
            "connected": "Mira ist mit dem LiveKit-Raum verbunden.",
            "ended": "Die LiveKit-Sitzung wurde beendet.",
        }
        _livekit_session_states[session_id] = {
            "status": status,
            "message": messages.get(status, "LiveKit-Sitzung wird gestartet."),
            "created_at": now,
            "user_id": owner,
        }

    async def supervise() -> None:
        try:
            await run_livekit_session(**session_kwargs, on_status=set_status)
        except asyncio.CancelledError:
            set_status("ended")
            raise
        except Exception:
            logger.exception(f"[MiraLiveKit] Agent worker failed (session_id={session_id})")
            _livekit_session_states[session_id] = {
                "status": "failed",
                "message": "Mira konnte dem LiveKit-Raum nicht beitreten. Bitte versuche es erneut.",
                "created_at": now,
                "user_id": owner,
            }
        else:
            state = _livekit_session_states.get(session_id, {})
            if state.get("status") == "starting":
                _livekit_session_states[session_id] = {
                    "status": "failed",
                    "message": "Miras LiveKit-Verbindung endete, bevor sie bereit war.",
                    "created_at": now,
                    "user_id": owner,
                }
                logger.warning(
                    f"[MiraLiveKit] Agent ended before transport connected (session_id={session_id})"
                )
            elif state.get("status") == "connected":
                set_status("ended")

    task = asyncio.create_task(supervise(), name=f"mira-livekit-{session_id}")
    _livekit_session_tasks.add(task)
    task.add_done_callback(_livekit_session_tasks.discard)


def is_livekit_configured() -> bool:
    """Return True if LiveKit server URL and credentials are configured."""
    return bool(
        LIVEKIT_AVAILABLE
        and settings.LIVEKIT_URL
        and settings.LIVEKIT_API_KEY
        and settings.LIVEKIT_API_SECRET
    )


def generate_livekit_token(
    room_name: str,
    identity: str,
    name: str | None = None,
    can_publish: bool = True,
    can_subscribe: bool = True,
    ttl_seconds: int = 3600,
) -> str:
    """Generate a LiveKit JWT access token for a participant or bot."""
    if not LIVEKIT_AVAILABLE:
        raise RuntimeError("LiveKit SDK is not installed.")
    if not (settings.LIVEKIT_API_KEY and settings.LIVEKIT_API_SECRET):
        raise ValueError("LIVEKIT_API_KEY and LIVEKIT_API_SECRET must be set.")

    token = (
        lk_api.AccessToken(settings.LIVEKIT_API_KEY, settings.LIVEKIT_API_SECRET)
        .with_identity(identity)
        .with_name(name or identity)
        .with_grants(
            lk_api.VideoGrants(
                room_join=True,
                room=room_name,
                can_publish=can_publish,
                can_subscribe=can_subscribe,
                can_update_own_metadata=True,
            )
        )
        .with_ttl(datetime.timedelta(seconds=ttl_seconds))
    )
    return token.to_jwt()
