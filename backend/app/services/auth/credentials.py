"""Password hashing, session tokens and invite codes.

Passwords use scrypt from the standard library (memory-hard, salted). Hashes are
stored as ``scrypt$n$r$p$salt$hash`` so the cost can be raised later; an older or
unknown format (like the pre-login placeholder) never verifies. Hashing takes about
50 ms of CPU, so the async helpers run it in a thread.
"""

import asyncio
import base64
import hashlib
import hmac
import re
import secrets

SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
_SALT_BYTES = 16
_KEY_BYTES = 32

# Invite codes: no 0/O, 1/I/L, so they can be read out or typed from a phone.
_INVITE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
INVITE_GROUPS = 3
INVITE_GROUP_LENGTH = 4


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, maxmem=64 * 1024 * 1024, dklen=_KEY_BYTES)


def hash_password_sync(password: str) -> str:
    salt = secrets.token_bytes(_SALT_BYTES)
    key = _scrypt(password, salt, SCRYPT_N, SCRYPT_R, SCRYPT_P)
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${_b64(salt)}${_b64(key)}"


def verify_password_sync(password: str, stored: str | None) -> bool:
    try:
        scheme, n, r, p, salt, key = (stored or "").split("$")
        if scheme != "scrypt":
            return False
        expected = _unb64(key)
        actual = _scrypt(password, _unb64(salt), int(n), int(r), int(p))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


# Verified when the username does not exist, so a wrong name takes as long as a wrong password.
_DUMMY_HASH = hash_password_sync(secrets.token_urlsafe(16))


async def hash_password(password: str) -> str:
    return await asyncio.to_thread(hash_password_sync, password)


async def verify_password(password: str, stored: str | None) -> bool:
    return await asyncio.to_thread(verify_password_sync, password, stored or _DUMMY_HASH)


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def digest(value: str) -> str:
    """SHA-256 hex of a session token or a normalised invite code (what the database stores)."""
    return hashlib.sha256(value.encode()).hexdigest()


def new_invite_code() -> str:
    """``ABCD-EFGH-JKMN``: 12 random characters, about 59 bits."""
    groups = (
        "".join(secrets.choice(_INVITE_ALPHABET) for _ in range(INVITE_GROUP_LENGTH)) for _ in range(INVITE_GROUPS)
    )
    return "-".join(groups)


def normalize_invite_code(code: str) -> str:
    """Upper case without spaces or dashes, so "abcd efgh-jkmn" matches ``ABCD-EFGH-JKMN``."""
    return re.sub(r"[\s\-]+", "", code or "").upper()
