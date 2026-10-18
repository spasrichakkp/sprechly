"""Logging in and out, and finding the learner of a session token."""

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import utc_now
from app.core.config import settings
from app.core.errors import ForbiddenError, UnauthorizedError
from app.models.user import User
from app.repositories import accounts
from app.services.auth.credentials import digest, new_session_token, verify_password
from app.services.auth.throttle import login_failures

WRONG_LOGIN = "Benutzername oder Passwort ist falsch."


@dataclass(frozen=True)
class LoginResult:
    user: User
    token: str
    max_age_secs: int


async def start_session(db: AsyncSession, user: User) -> LoginResult:
    """A new login session for ``user`` (committed); the raw token goes into the cookie only."""
    token = new_session_token()
    now = utc_now()
    lifetime = timedelta(days=settings.AUTH_SESSION_DAYS)
    await accounts.delete_expired_sessions(db, now)
    accounts.add_session(db, user.id, digest(token), now + lifetime)
    user.last_login = now
    await db.commit()
    return LoginResult(user, token, int(lifetime.total_seconds()))


async def log_in(db: AsyncSession, username: str, password: str, client: str) -> LoginResult:
    """Check the password and start a session; repeated failures from one client are slowed down."""
    key = f"{client}|{username.strip().lower()}"
    login_failures.check(key)
    user = await accounts.user_by_username(db, username.strip())
    await db.commit()  # end the read before the slow hash (objects stay loaded: expire_on_commit=False)
    if not await verify_password(password, user.hashed_password if user else None) or user is None:
        login_failures.failed(key)
        raise UnauthorizedError(WRONG_LOGIN)
    if not user.is_active:
        raise ForbiddenError("Dieses Konto ist deaktiviert. Bitte wende dich an die Person, die dich eingeladen hat.")
    login_failures.succeeded(key)
    return await start_session(db, user)


async def log_out(db: AsyncSession, token: str | None) -> None:
    if token:
        await accounts.delete_session(db, digest(token))
        await db.commit()


async def user_for_token(db: AsyncSession, token: str | None) -> User | None:
    """The active learner logged in with ``token``; None for a missing, unknown or expired token."""
    if not token:
        return None
    return await accounts.user_for_session(db, digest(token), utc_now())
