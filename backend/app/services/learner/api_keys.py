"""The learner's own OpenRouter key (Settings → Dein Konto).

Every OpenRouter call (typed replies, live calls, Tafel, exam evaluation, Satzmaschine)
runs on the key of the account it serves; there is no server-wide key. The key is
stored encrypted and never sent back to the browser: only whether one is saved and
its last four characters.
"""

import re
from dataclasses import dataclass

import httpx
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import (
    ForbiddenError,
    InvalidInputError,
    NotFoundError,
    ServiceUnavailableError,
)
from app.core.secrets import decrypt_secret, encrypt_secret
from app.models.user import User
from app.repositories import accounts

MISSING_KEY_MESSAGE = (
    "Für Mira brauchst du einen eigenen OpenRouter-Schlüssel. "
    "Hinterlege ihn unter Einstellungen → Dein Konto."
)
_KEY_PATTERN = re.compile(r"[A-Za-z0-9_\-]{20,200}")


@dataclass(frozen=True, slots=True)
class OpenRouterKeyStatus:
    configured: bool
    hint: str | None = None  # "…abcd"


def openrouter_key_for(user: User | None) -> str | None:
    """The account's OpenRouter key, or None when it has none (or it no longer decrypts)."""
    return decrypt_secret(user.openrouter_key_encrypted) if user is not None else None


def require_openrouter_key(user: User) -> str:
    """The account's key for a feature that cannot work without it (live calls)."""
    key = openrouter_key_for(user)
    if key is None:
        raise ForbiddenError(MISSING_KEY_MESSAGE)
    return key


async def learner_openrouter_key(db: AsyncSession, user_id: int) -> str | None:
    return openrouter_key_for(await accounts.get_user(db, user_id))


def key_status(user: User) -> OpenRouterKeyStatus:
    key = openrouter_key_for(user)
    return OpenRouterKeyStatus(configured=True, hint=f"…{key[-4:]}") if key else OpenRouterKeyStatus(False)


async def verify_openrouter_key(key: str) -> None:
    """Ask OpenRouter whether the key is valid (``GET /key``); raises if it is not."""
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0)) as client:
            response = await client.get(
                f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/key",
                headers={"Authorization": f"Bearer {key}"},
            )
    except httpx.HTTPError as err:
        logger.warning(f'{{"event": "openrouter_key_check_unreachable", "error_type": "{type(err).__name__}"}}')
        raise ServiceUnavailableError(
            "OpenRouter ist gerade nicht erreichbar. Bitte versuche es gleich noch einmal."
        ) from err
    if response.status_code in (401, 403):
        raise InvalidInputError("OpenRouter hat diesen Schlüssel abgelehnt. Bitte prüfe ihn.")
    if not response.is_success:
        raise ServiceUnavailableError(
            f"OpenRouter konnte den Schlüssel nicht prüfen (HTTP {response.status_code}). "
            "Bitte versuche es gleich noch einmal."
        )


def _clean(raw: str) -> str:
    key = raw.strip()
    if not _KEY_PATTERN.fullmatch(key):
        raise InvalidInputError("Das sieht nicht wie ein OpenRouter-Schlüssel aus (z. B. sk-or-v1-…).")
    return key


async def save_openrouter_key(db: AsyncSession, user: User, raw: str) -> OpenRouterKeyStatus:
    """Check the key with OpenRouter, then store it encrypted for this account."""
    key = _clean(raw)
    await db.commit()  # no open transaction during the OpenRouter check
    await verify_openrouter_key(key)
    user.openrouter_key_encrypted = encrypt_secret(key)
    await db.commit()
    return key_status(user)


async def remove_openrouter_key(db: AsyncSession, user: User) -> OpenRouterKeyStatus:
    user.openrouter_key_encrypted = None
    await db.commit()
    return key_status(user)


async def set_openrouter_key_for_username(
    db: AsyncSession, username: str, raw: str, *, verify: bool = True
) -> User:
    """Command line: store an account's OpenRouter key (checked with OpenRouter unless ``verify`` is off)."""
    user = await accounts.user_by_username(db, username.strip())
    if user is None:
        raise NotFoundError(f"Kein Konto mit dem Benutzernamen {username!r}.")
    key = _clean(raw)
    if verify:
        await db.commit()
        await verify_openrouter_key(key)
    user.openrouter_key_encrypted = encrypt_secret(key)
    await db.commit()
    return user
