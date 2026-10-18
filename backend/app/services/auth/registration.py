"""Invite-only registration and the rules for usernames and passwords."""

import re

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.content.languages import NATIVE_LANGUAGES
from app.core.clock import utc_now
from app.core.errors import ConflictError, InvalidInputError
from app.models.auth import UserRole
from app.models.user import User
from app.repositories import accounts
from app.repositories.learners import create_learner
from app.schemas.auth import RegisterRequest
from app.services.auth.credentials import digest, hash_password, normalize_invite_code
from app.services.auth.sessions import LoginResult, start_session
from app.services.auth.throttle import invite_failures
from app.services.learner.identity import normalize_display_name

MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128
_USERNAME = re.compile(r"[a-z0-9][a-z0-9._-]{2,29}")
INVALID_INVITE = "Dieser Einladungscode ist ungültig, abgelaufen oder schon verwendet."


def normalize_username(value: str) -> str:
    """Lower case, 3–30 characters: letters, digits, dot, dash, underscore."""
    username = (value or "").strip().lower()
    if not _USERNAME.fullmatch(username):
        raise InvalidInputError(
            "Der Benutzername braucht 3–30 Zeichen: Kleinbuchstaben, Ziffern, Punkt, Bindestrich oder Unterstrich."
        )
    return username


def check_password(password: str, username: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise InvalidInputError(f"Das Passwort muss mindestens {MIN_PASSWORD_LENGTH} Zeichen lang sein.")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise InvalidInputError(f"Das Passwort darf höchstens {MAX_PASSWORD_LENGTH} Zeichen lang sein.")
    if password.strip().lower() == username:
        raise InvalidInputError("Das Passwort darf nicht dein Benutzername sein.")


def checked_display_name(value: str) -> str:
    try:
        return normalize_display_name(value)
    except ValueError as err:
        raise InvalidInputError(str(err)) from err


def checked_native_language(code: str) -> str:
    if code not in NATIVE_LANGUAGES:
        raise InvalidInputError("Diese Muttersprache wird nicht unterstützt.")
    return code


async def register(db: AsyncSession, data: RegisterRequest, client: str) -> LoginResult:
    """Create an account with an invite code and log it in.

    The form is validated before the invite is touched, so a typo in the password
    does not use up the invite. The invite use and the account are committed together.
    """
    invite_failures.check(client)
    username = normalize_username(data.username)
    check_password(data.password, username)
    display_name = checked_display_name(data.display_name)
    native_language = checked_native_language(data.native_language)
    code = normalize_invite_code(data.invite_code)
    hashed = await hash_password(data.password)

    if await accounts.user_by_username(db, username) is not None:
        await db.rollback()
        raise ConflictError("Dieser Benutzername ist schon vergeben.")
    invite_id = await accounts.claim_invite(db, digest(code), utc_now()) if code else None
    if invite_id is None:
        await db.rollback()
        invite_failures.failed(client)
        raise InvalidInputError(INVALID_INVITE)
    try:
        user = await create_learner(
            db,
            username=username,
            display_name=display_name,
            native_language=native_language,
            hashed_password=hashed,
            invite_id=invite_id,
        )
    except IntegrityError as err:  # the same name registered a moment ago; the invite use rolls back too
        await db.rollback()
        raise ConflictError("Dieser Benutzername ist schon vergeben.") from err
    invite_failures.succeeded(client)
    return await start_session(db, user)


async def create_account(
    db: AsyncSession,
    *,
    username: str,
    display_name: str,
    native_language: str,
    password: str,
    role: UserRole,
) -> User:
    """An account made by an admin on the command line (no invite)."""
    username = normalize_username(username)
    check_password(password, username)
    if await accounts.user_by_username(db, username) is not None:
        raise ConflictError("Dieser Benutzername ist schon vergeben.")
    return await create_learner(
        db,
        username=username,
        display_name=checked_display_name(display_name),
        native_language=checked_native_language(native_language),
        hashed_password=await hash_password(password),
        role=role,
    )
