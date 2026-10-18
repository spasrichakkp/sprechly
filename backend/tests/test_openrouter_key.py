"""Each account's own OpenRouter key: saved in Settings → Dein Konto, never returned, encrypted."""

import httpx
import pytest
from sqlalchemy import select

from app.core.secrets import decrypt_secret, encrypt_secret
from app.models.user import User
from app.services.learner import api_keys

VALID_KEY = "sk-or-v1-0123456789abcdef0123456789abcdef"
_real_get = httpx.AsyncClient.get
_real_post = httpx.AsyncClient.post


def _openrouter_answers(monkeypatch, status: int) -> list[str]:
    """Fake OpenRouter's GET /key; returns the Authorization headers it saw."""
    seen: list[str] = []

    async def fake_get(self, url, **kwargs):
        if "openrouter.ai" not in str(url):  # the test client's own requests
            return await _real_get(self, url, **kwargs)
        seen.append(kwargs["headers"]["Authorization"])
        assert url.endswith("/key")
        return httpx.Response(status, request=httpx.Request("GET", url), json={"data": {}})

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)
    return seen


def test_secrets_round_trip_and_unreadable_values_read_as_missing():
    token = encrypt_secret(VALID_KEY)
    assert VALID_KEY not in token
    assert decrypt_secret(token) == VALID_KEY
    assert decrypt_secret("not-a-fernet-token") is None
    assert decrypt_secret(None) is None


@pytest.mark.asyncio
async def test_key_is_checked_saved_encrypted_and_never_returned(client, db_session, monkeypatch):
    assert (await client.get("/api/auth/openrouter-key")).json() == {"configured": False, "hint": None}
    assert (await client.get("/api/auth/me")).json()["openrouter_key_configured"] is False

    seen = _openrouter_answers(monkeypatch, 200)
    response = await client.put("/api/auth/openrouter-key", json={"api_key": f"  {VALID_KEY} "})
    assert response.status_code == 200
    assert response.json() == {"configured": True, "hint": "…cdef"}
    assert seen == [f"Bearer {VALID_KEY}"]

    stored = await db_session.scalar(select(User.openrouter_key_encrypted))
    assert stored and VALID_KEY not in stored
    assert decrypt_secret(stored) == VALID_KEY
    me = await client.get("/api/auth/me")
    assert me.json()["openrouter_key_configured"] is True
    assert VALID_KEY not in me.text
    assert VALID_KEY not in (await client.get("/api/auth/openrouter-key")).text
    assert VALID_KEY not in (await client.get("/api/mira/export")).text

    removed = await client.delete("/api/auth/openrouter-key")
    assert removed.json() == {"configured": False, "hint": None}
    assert await db_session.scalar(select(User.openrouter_key_encrypted)) is None


@pytest.mark.asyncio
async def test_rejected_malformed_or_unchecked_keys_are_not_saved(client, db_session, monkeypatch):
    _openrouter_answers(monkeypatch, 401)
    rejected = await client.put("/api/auth/openrouter-key", json={"api_key": VALID_KEY})
    assert rejected.status_code == 422
    assert "abgelehnt" in rejected.json()["detail"]

    malformed = await client.put("/api/auth/openrouter-key", json={"api_key": "abc def"})
    assert malformed.status_code == 422

    async def unreachable(self, url, **kwargs):
        if "openrouter.ai" not in str(url):
            return await _real_get(self, url, **kwargs)
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx.AsyncClient, "get", unreachable)
    offline = await client.put("/api/auth/openrouter-key", json={"api_key": VALID_KEY})
    assert offline.status_code == 503
    assert await db_session.scalar(select(User.openrouter_key_encrypted)) is None


@pytest.mark.asyncio
async def test_key_routes_need_a_login(anon_client):
    assert (await anon_client.get("/api/auth/openrouter-key")).status_code == 401
    assert (await anon_client.put("/api/auth/openrouter-key", json={"api_key": VALID_KEY})).status_code == 401


@pytest.mark.asyncio
async def test_without_a_key_mira_falls_back_offline_and_live_voice_is_unavailable(client, monkeypatch):
    async def no_model_call(self, url, **kwargs):
        if "openrouter.ai" not in str(url):
            return await _real_post(self, url, **kwargs)
        raise AssertionError("no OpenRouter call without the learner's key")

    monkeypatch.setattr(httpx.AsyncClient, "post", no_model_call)
    turn = await client.post("/api/mira/turn", json={"user_text": "Ich gehen heute ins Kino."})
    assert turn.status_code == 200 and turn.json()["german_text"]

    config = (await client.get("/api/mira/live/config")).json()
    assert config["pipecat_configured"] is False
    assert config["livekit_configured"] is False


@pytest.mark.asyncio
async def test_live_call_setup_refuses_without_a_key_and_carries_it_hidden(db_session):
    from app.core.errors import ForbiddenError
    from app.repositories.learners import get_or_create_learner
    from app.schemas.live import LiveStart
    from app.services.live.call_setup import prepare_pipecat_call

    learner = await get_or_create_learner(db_session)
    start = LiveStart.model_validate({"exam_mode": "partner", "exam_teil": 2, "exam_topic": "Thema"})
    with pytest.raises(ForbiddenError, match="Einstellungen"):
        await prepare_pipecat_call(db_session, learner.id, start)

    learner.openrouter_key_encrypted = encrypt_secret(VALID_KEY)
    await db_session.commit()
    setup = await prepare_pipecat_call(db_session, learner.id, start)
    assert setup.openrouter_key == VALID_KEY
    assert VALID_KEY not in repr(setup)


@pytest.mark.asyncio
async def test_command_line_stores_an_accounts_key(db_session, monkeypatch):
    from app.repositories.learners import get_or_create_learner

    learner = await get_or_create_learner(db_session)
    _openrouter_answers(monkeypatch, 200)
    user = await api_keys.set_openrouter_key_for_username(db_session, learner.username, VALID_KEY)
    assert api_keys.openrouter_key_for(user) == VALID_KEY
