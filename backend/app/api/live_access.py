"""Who may open a live call: a logged-in learner, from Sprechly's own page.

Live calls stream to paid providers, so every one needs a login. WebSockets are not
covered by CORS and carry the login cookie, so their ``Origin`` must be this app.
"""

from urllib.parse import urlsplit

from fastapi import WebSocket, WebSocketException, status
from starlette.requests import HTTPConnection

from app.api.session_cookie import session_token
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.services.auth.sessions import user_for_token


def same_origin(conn: HTTPConnection, *, required: bool) -> bool:
    """True when ``Origin`` is this app (or an allowed CORS origin); a missing one passes unless required."""
    origin = conn.headers.get("origin")
    if not origin:
        return not required
    return urlsplit(origin).netloc == conn.url.netloc or origin.rstrip("/") in settings.CORS_ORIGINS


async def call_learner_id(socket: WebSocket) -> int:
    """The logged-in learner opening a live-call socket; anything else is closed (1008).

    Uses its own short database session: the call runs for minutes and must not hold
    a transaction open.
    """
    if not same_origin(socket, required=True):
        raise WebSocketException(status.WS_1008_POLICY_VIOLATION, "Open live voice from the Sprechly app.")
    async with AsyncSessionLocal() as db:
        user = await user_for_token(db, session_token(socket))
        user_id = user.id if user is not None else None
    if user_id is None:
        raise WebSocketException(status.WS_1008_POLICY_VIOLATION, "Bitte melde dich an.")
    return user_id


async def provider_configured(socket: WebSocket, api_key: str | None, key_name: str) -> bool:
    """False (and the socket told and closed) when the provider's API key is missing."""
    if api_key:
        return True
    await socket.send_json({"type": "error", "message": f"Configure {key_name} and restart Mira."})
    await socket.close(code=1008)
    return False
