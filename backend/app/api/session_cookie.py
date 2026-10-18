"""The login cookie: an HttpOnly, SameSite=Lax cookie holding the random session token."""

from fastapi import Response
from starlette.requests import HTTPConnection

SESSION_COOKIE = "sprechly_session"


def session_token(conn: HTTPConnection) -> str | None:
    return conn.cookies.get(SESSION_COOKIE)


def set_session_cookie(response: Response, conn: HTTPConnection, token: str, max_age_secs: int) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=max_age_secs,
        httponly=True,
        samesite="lax",
        # Secure whenever the app is reached over HTTPS (also behind a proxy uvicorn trusts).
        secure=conn.url.scheme in {"https", "wss"},
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="lax")
