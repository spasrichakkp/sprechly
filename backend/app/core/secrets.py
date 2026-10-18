"""Encryption at rest for secrets learners store in the database (their OpenRouter key).

Fernet (AES-128-CBC + HMAC-SHA256) with a key derived from ``SECRET_KEY``. A stored
value that no longer decrypts (``SECRET_KEY`` changed) reads as missing, so the
learner is asked to save the secret again instead of the app failing.
"""

import base64
import hashlib
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


@lru_cache(maxsize=1)
def _fernet(secret_key: str) -> Fernet:
    digest = hashlib.sha256(f"sprechly-secrets:{secret_key}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(plain: str) -> str:
    return _fernet(settings.SECRET_KEY).encrypt(plain.encode()).decode("ascii")


def decrypt_secret(token: str | None) -> str | None:
    """The plain secret, or None when there is none or it cannot be decrypted."""
    if not token:
        return None
    try:
        return _fernet(settings.SECRET_KEY).decrypt(token.encode("ascii")).decode()
    except (InvalidToken, ValueError):
        return None
