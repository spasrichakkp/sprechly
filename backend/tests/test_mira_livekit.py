"""Tests for LiveKit voice integration in Mira AI German Teacher."""

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import jwt
import pytest
from pipecat.frames.frames import (
    InterruptionFrame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMTextFrame,
    TTSTextFrame,
)
from pipecat.processors.frame_processor import FrameDirection

from app.core.config import settings
from app.services.live.livekit import (
    generate_livekit_token,
    get_livekit_session_status,
    is_livekit_configured,
    start_livekit_session,
)
from app.services.live.pipecat.livekit_events import LiveKitEventDispatcher
from app.services.live.pipecat.serializer import MiraBoardActionFrame


def test_generate_livekit_token_claims(monkeypatch):
    """Token generation produces valid JWT with room grants and identity."""
    monkeypatch.setattr(settings, "LIVEKIT_API_KEY", "devkey")
    monkeypatch.setattr(settings, "LIVEKIT_API_SECRET", "secret123456789012345678901234567890")

    token = generate_livekit_token(
        room_name="test-room-42",
        identity="sahil",
        name="Sahil",
        can_publish=True,
        can_subscribe=True,
    )
    assert isinstance(token, str)
    assert len(token) > 20

    # Inspect claims
    claims = jwt.decode(token, options={"verify_signature": False})
    assert claims.get("sub") == "sahil"
    assert claims.get("name") == "Sahil"
    video_grants = claims.get("video", {})
    assert video_grants.get("room") == "test-room-42"
    assert video_grants.get("roomJoin") is True
    assert video_grants.get("canPublish") is True
    assert video_grants.get("canSubscribe") is True


def test_is_livekit_configured(monkeypatch):
    """is_livekit_configured accurately reflects setting presence."""
    monkeypatch.setattr(settings, "LIVEKIT_URL", "")
    monkeypatch.setattr(settings, "LIVEKIT_API_KEY", "")
    monkeypatch.setattr(settings, "LIVEKIT_API_SECRET", "")
    assert is_livekit_configured() is False

    monkeypatch.setattr(settings, "LIVEKIT_URL", "wss://livekit.example.com")
    monkeypatch.setattr(settings, "LIVEKIT_API_KEY", "key123")
    monkeypatch.setattr(settings, "LIVEKIT_API_SECRET", "sec123")
    assert is_livekit_configured() is True


@pytest.mark.asyncio
async def test_livekit_availability_reporting(client, monkeypatch, learner_openrouter_key):
    """GET /api/mira/live/config includes livekit_configured."""
    client.base_url = "http://localhost"

    monkeypatch.setattr(settings, "LIVEKIT_URL", "")
    monkeypatch.setattr(settings, "LIVEKIT_API_KEY", "")
    monkeypatch.setattr(settings, "LIVEKIT_API_SECRET", "")
    res = await client.get("/api/mira/live/config")
    assert res.status_code == 200
    data = res.json()
    assert "livekit_configured" in data
    assert data["livekit_configured"] is False

    monkeypatch.setattr(settings, "LIVEKIT_URL", "wss://test.livekit.cloud")
    monkeypatch.setattr(settings, "LIVEKIT_API_KEY", "key")
    monkeypatch.setattr(settings, "LIVEKIT_API_SECRET", "secret")
    # LiveKit also needs the shared STT/LLM keys; don't depend on a developer's .env.
    monkeypatch.setattr(settings, "DEEPGRAM_API_KEY", "dg-test")
    res2 = await client.get("/api/mira/live/config")
    assert res2.status_code == 200
    data2 = res2.json()
    assert data2["livekit_configured"] is True


@pytest.mark.asyncio
async def test_livekit_token_unconfigured(client, monkeypatch):
    """POST /api/mira/live/livekit/token returns 503 if LiveKit is unconfigured."""
    client.base_url = "http://localhost"

    monkeypatch.setattr(settings, "LIVEKIT_URL", "")
    monkeypatch.setattr(settings, "LIVEKIT_API_KEY", "")
    monkeypatch.setattr(settings, "LIVEKIT_API_SECRET", "")

    payload = {
        "scenario": "free_conversation",
        "pace": "balanced",
    }
    res = await client.post("/api/mira/live/livekit/token", json=payload)
    assert res.status_code == 503
    assert "LiveKit ist nicht konfiguriert" in res.json().get("detail", "")


@pytest.mark.asyncio
async def test_livekit_token_configured(client, monkeypatch, db_session, learner_openrouter_key):
    """POST /api/mira/live/livekit/token returns tokens and room when configured."""
    client.base_url = "http://localhost"

    monkeypatch.setattr(settings, "LIVEKIT_URL", "wss://test.livekit.cloud")
    monkeypatch.setattr(settings, "LIVEKIT_API_KEY", "devkey")
    monkeypatch.setattr(settings, "LIVEKIT_API_SECRET", "secret123456789012345678901234567890")
    monkeypatch.setattr(settings, "DEEPGRAM_API_KEY", "test-deepgram-key")

    with patch("app.api.routes.live_livekit.start_livekit_session") as start_session:
        payload = {
            "scenario": "free_conversation",
            "pace": "balanced",
        }
        res = await client.post("/api/mira/live/livekit/token", json=payload)
        assert res.status_code == 200
        data = res.json()
        assert data["url"] == "wss://test.livekit.cloud"
        assert data["room_name"].startswith("mira-live-")
        assert isinstance(data["token"], str)
        assert len(data["token"]) > 20
        assert data["conversation_id"] is not None
        start_session.assert_called_once()

        # The fallback Pipecat handshake is a new request/session; prove the
        # conversation ID survives beyond the token request's DB transaction.
        from app.models.conversation import Conversation

        conversation_id = data["conversation_id"]
        await db_session.rollback()
        persisted = await db_session.get(Conversation, conversation_id)
        assert persisted is not None
        assert persisted.source == "mira_voice"


@pytest.mark.asyncio
async def test_livekit_worker_start_failure_is_reported_to_local_client(client, db_session, monkeypatch):
    """The browser can see an agent startup failure instead of waiting on an empty room."""
    from app.services.live import livekit as mira_livekit

    async def fail_before_connect(**_kwargs):
        raise RuntimeError("private provider detail")

    monkeypatch.setattr(mira_livekit, "run_livekit_session", fail_before_connect)
    from app.repositories.learners import get_or_create_learner

    learner_id = (await get_or_create_learner(db_session)).id
    session_id = "test-livekit-startup-failure"
    start_livekit_session(session_id, {"user_id": learner_id})
    await asyncio.sleep(0)

    assert get_livekit_session_status(session_id, learner_id + 1) is None  # another learner
    status = get_livekit_session_status(session_id, learner_id)
    assert status == {
        "status": "failed",
        "message": "Mira konnte dem LiveKit-Raum nicht beitreten. Bitte versuche es erneut.",
    }

    client.base_url = "http://localhost"
    response = await client.get(f"/api/mira/live/livekit/session/{session_id}")
    assert response.status_code == 200
    assert response.json() == status
    assert "private provider detail" not in response.text


@pytest.mark.asyncio
async def test_livekit_dispatcher_saves_miras_replies():
    """LiveKit calls used to keep only the learner's side of the conversation."""
    saved = []

    async def persist(role, content):
        saved.append((role, content))

    transport = MagicMock()
    transport.send_message = AsyncMock()
    dispatcher = LiveKitEventDispatcher(transport=transport, session_id="s", on_transcript=persist)
    dispatcher.current_turn_id = 1
    for frame in (
        LLMFullResponseStartFrame(),
        TTSTextFrame(text="Hallo Sahil!", aggregated_by="sentence"),
        LLMFullResponseEndFrame(),
        LLMFullResponseStartFrame(),
        TTSTextFrame(text="Wie war", aggregated_by="sentence"),
    ):
        await dispatcher.process_frame(frame, FrameDirection.DOWNSTREAM)
    await dispatcher.replies.flush()  # the call ended mid-reply

    assert saved == [("assistant", "Hallo Sahil!"), ("assistant", "Wie war")]


@pytest.mark.asyncio
async def test_livekit_event_dispatcher():
    """LiveKitEventDispatcher formats and broadcasts events over transport.send_message."""
    mock_transport = MagicMock()
    mock_transport.send_message = AsyncMock()

    dispatcher = LiveKitEventDispatcher(transport=mock_transport, session_id="test_sess")
    dispatcher.current_turn_id = 3

    # Response start
    await dispatcher.process_frame(LLMFullResponseStartFrame(), FrameDirection.DOWNSTREAM)
    assert mock_transport.send_message.called
    start_payload = json.loads(mock_transport.send_message.call_args[0][0])
    assert start_payload["type"] == "response_start"
    assert start_payload["turn_id"] == 3

    # Transcript delta
    mock_transport.send_message.reset_mock()
    await dispatcher.process_frame(LLMTextFrame(text="Hallo"), FrameDirection.DOWNSTREAM)
    assert mock_transport.send_message.called
    delta_payload = json.loads(mock_transport.send_message.call_args[0][0])
    assert delta_payload["type"] == "transcript"
    assert "Hallo" in delta_payload["delta"]

    # Whiteboard action
    mock_transport.send_message.reset_mock()
    await dispatcher.process_frame(
        MiraBoardActionFrame(action={"action": "add_sticky", "text": "Wohnung"}),
        FrameDirection.DOWNSTREAM,
    )
    assert mock_transport.send_message.called
    action_payload = json.loads(mock_transport.send_message.call_args[0][0])
    assert action_payload["type"] == "board_action"
    assert action_payload["action"]["text"] == "Wohnung"

    # Interrupted
    mock_transport.send_message.reset_mock()
    await dispatcher.process_frame(InterruptionFrame(), FrameDirection.DOWNSTREAM)
    assert mock_transport.send_message.called
    int_payload = json.loads(mock_transport.send_message.call_args[0][0])
    assert int_payload["type"] == "interrupted"

    # Response done
    mock_transport.send_message.reset_mock()
    await dispatcher.process_frame(LLMFullResponseEndFrame(), FrameDirection.DOWNSTREAM)
    assert mock_transport.send_message.called
    done_payload = json.loads(mock_transport.send_message.call_args[0][0])
    assert done_payload["type"] == "response_done"
