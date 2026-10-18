"""Live voice protocol, provider streaming, and credential boundaries (no network)."""

import asyncio
import base64
import io
import json
import wave
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from starlette.requests import Request
from starlette.testclient import TestClient

from app.api.live_access import call_learner_id, same_origin
from app.api.routes import live_gemini, live_openrouter
from app.core.config import settings
from app.core.database import get_db
from app.core.secrets import encrypt_secret
from app.services.live import call_setup, gemini_call, openrouter_call
from app.services.live.gemini import (
    make_client_text_payload,
    make_realtime_audio_payload,
    make_setup_payload,
)
from app.services.live.openrouter_audio import pcm_message, stream_audio_reply


@pytest.mark.parametrize(
    "host,origin,required,allowed",
    [
        ("localhost", "http://localhost", True, True),
        ("sprechly.example", "https://sprechly.example", True, True),
        ("localhost", "https://malicious.example", True, False),
        ("localhost", "https://malicious.example", False, False),
        ("localhost", None, True, False),
        ("localhost", None, False, True),
    ],
)
def test_live_origin_boundary(host, origin, required, allowed):
    headers = [(b"host", host.encode())]
    if origin:
        headers.append((b"origin", origin.encode()))
    request = Request(
        {
            "type": "http",
            "scheme": "https" if "example" in host else "http",
            "path": "/",
            "headers": headers,
            "client": ("203.0.113.9", 1),
        }
    )
    assert same_origin(request, required=required) is allowed


def test_pcm_audio_preserves_sample_rate_and_samples():
    pcm = b"\x00\x00\xff\x7f\x00\x80" * 100
    message = pcm_message(pcm, 24000)
    audio = base64.b64decode(message["content"][0]["input_audio"]["data"])
    with wave.open(io.BytesIO(audio), "rb") as wav:
        assert wav.getframerate() == 24000
        assert wav.getnchannels() == 1
        assert wav.readframes(300) == pcm


@pytest.mark.asyncio
async def test_audio_is_yielded_before_upstream_finishes():
    release = asyncio.Event()

    class Stream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b'data: {"choices":[{"delta":{"audio":{"data":"AAAA","transcript":"Hallo"}}}]}\n\n'
            await release.wait()
            yield b"data: [DONE]\n\n"

    def handler(request):
        body = json.loads(request.content)
        assert body["stream"] is True
        assert body["audio"]["format"] == "pcm16"
        assert body["modalities"] == ["text", "audio"]
        return httpx.Response(200, stream=Stream())

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        stream = stream_audio_reply(client, "test-key", "openai/gpt-audio", "nova", [])
        assert (await anext(stream))["delta"] == "Hallo"
        assert (await asyncio.wait_for(anext(stream), 0.5))["data"] == "AAAA"
        release.set()
        with pytest.raises(StopAsyncIteration):
            await anext(stream)


@pytest.mark.asyncio
async def test_provider_stream_errors_are_not_successful_replies():
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, text='data: {"error":{"code":429}}\n\n')
        )
    ) as client:
        with pytest.raises(ValueError):
            async for _ in stream_audio_reply(client, "test", "audio-model", "nova", []):
                pass


@pytest.mark.asyncio
async def test_config_does_not_expose_keys_and_secondary_requires_api_key(client, monkeypatch, learner_openrouter_key):
    client.base_url = "http://localhost"
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "")
    response = await client.get("/api/mira/live/config")
    assert response.status_code == 200
    assert response.json()["configured"] is True
    assert response.json()["openai_configured"] is False
    assert "secret-router-key" not in response.text
    response = await client.post("/api/mira/live/call", json={"sdp": "v=0\r\nexample-offer"})
    assert response.status_code == 503


@pytest.mark.asyncio
async def test_direct_handshake_keeps_credentials_on_server(client, monkeypatch):
    client.base_url = "http://localhost"
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "server-secret")
    provider_client = AsyncMock()
    provider_client.post.return_value = httpx.Response(201, content=b"v=0\r\nanswer")
    context = AsyncMock()
    context.__aenter__.return_value = provider_client
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: context)
    response = await client.post(
        "/api/mira/live/call", json={"sdp": "v=0\r\nexample-offer", "pace": "patient"}
    )
    assert response.status_code == 200
    assert response.text == "v=0\r\nanswer"
    assert response.headers["cache-control"] == "no-store"
    request = provider_client.post.call_args.kwargs
    assert request["headers"]["Authorization"] == "Bearer server-secret"
    config = json.loads(request["files"]["session"][1])
    assert config["audio"]["input"]["turn_detection"]["silence_duration_ms"] == 850
    assert config["audio"]["input"]["turn_detection"]["interrupt_response"] is True


def _openrouter_socket_app(db: object) -> FastAPI:
    async def database():
        yield db

    app = FastAPI()
    app.include_router(live_openrouter.router)
    app.dependency_overrides[get_db] = database
    app.dependency_overrides[call_learner_id] = lambda: 1
    return app


def test_openrouter_websocket_streams_and_cancels_on_interrupt(monkeypatch):
    learner = SimpleNamespace(
        id=1, display_name="Sahil", native_language="pa",
        openrouter_key_encrypted=encrypt_secret("sk-or-v1-learners-own-key-1234"),
    )
    monkeypatch.setattr(call_setup, "get_user", AsyncMock(return_value=learner))
    cancelled = []
    captured = []
    keys = []

    async def stream(*args):
        keys.append(args[1])
        captured.append(args[-1])
        try:
            yield {"type": "audio", "data": "AAAA"}
            await asyncio.sleep(60)
        finally:
            cancelled.append(True)

    monkeypatch.setattr(openrouter_call, "stream_audio_reply", stream)
    db = SimpleNamespace(scalar=AsyncMock(return_value=None), rollback=AsyncMock())
    app = _openrouter_socket_app(db)
    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50000)) as client:
        with client.websocket_connect(
            "ws://localhost/api/mira/live/openrouter", headers={"origin": "http://localhost"}
        ) as ws:
            ws.send_json({"sample_rate": 24000})
            assert ws.receive_json()["type"] == "ready"
            ws.send_json({"type": "speech_start", "turn_id": 1})
            ws.send_bytes(b"\x01\x00" * 5000)
            ws.send_json({"type": "commit", "turn_id": 1})
            assert ws.receive_json() == {"type": "response_start", "turn_id": 1}
            assert ws.receive_json()["type"] == "audio"
            ws.send_json({"type": "cancel", "turn_id": 1})
            ws.send_json({"type": "ping"})
            assert ws.receive_json()["type"] == "pong"
            assert cancelled
            assert captured[0][-1]["content"][0]["type"] == "input_audio"
            assert keys == ["sk-or-v1-learners-own-key-1234"]  # the learner's key, never a server one


def test_openrouter_websocket_without_a_learner_key_asks_for_one(monkeypatch):
    learner = SimpleNamespace(id=1, display_name="Sahil", native_language="pa", openrouter_key_encrypted=None)
    monkeypatch.setattr(call_setup, "get_user", AsyncMock(return_value=learner))
    db = SimpleNamespace(scalar=AsyncMock(return_value=None), rollback=AsyncMock())
    with TestClient(_openrouter_socket_app(db), base_url="http://localhost") as client:
        with client.websocket_connect(
            "ws://localhost/api/mira/live/openrouter", headers={"origin": "http://localhost"}
        ) as ws:
            ws.send_json({"sample_rate": 24000})
            event = ws.receive_json()
            assert event["type"] == "error"
            assert event["code"] == "openrouter_key_missing"
            assert "Einstellungen" in event["message"]


def test_gemini_payload_helpers():
    setup = make_setup_payload("models/gemini-2.5-flash-native-audio-latest", "Aoede", "Speak German")
    assert setup["setup"]["model"] == "models/gemini-2.5-flash-native-audio-latest"
    assert setup["setup"]["generationConfig"]["responseModalities"] == ["AUDIO"]
    assert setup["setup"]["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"] == "Aoede"
    assert "outputAudioTranscription" in setup["setup"]

    audio_payload = make_realtime_audio_payload(b"\x00\x00" * 100, 24000)
    assert audio_payload["realtimeInput"]["mediaChunks"][0]["mimeType"] == "audio/pcm;rate=24000"

    text_payload = make_client_text_payload("Hallo")
    assert text_payload["clientContent"]["turns"][0]["parts"][0]["text"] == "Hallo"


@pytest.mark.asyncio
async def test_config_reflects_gemini_readiness(client, monkeypatch):
    client.base_url = "http://localhost"
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "")
    response = await client.get("/api/mira/live/config")
    assert response.status_code == 200
    data = response.json()
    assert data["configured"] is True
    assert data["gemini_configured"] is True
    assert data["preferred_provider"] == "gemini"
    assert "Google Gemini" in data["message"]
    assert "test-gemini-key" not in response.text


def test_gemini_websocket_proxy(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "server-gemini-secret")
    monkeypatch.setattr(
        call_setup,
        "get_user",
        AsyncMock(return_value=SimpleNamespace(id=1, display_name="Sahil", native_language="pa", openrouter_key_encrypted=None)),
    )

    class MockGeminiWs:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            pass

        async def send(self, data):
            pass

        async def recv(self):
            return json.dumps({"setupComplete": {}})

        def __aiter__(self):
            async def gen():
                yield json.dumps({
                    "serverContent": {
                        "outputTranscription": {"text": "Hallo Sahil!"},
                        "modelTurn": {
                            "parts": [{"inlineData": {"mimeType": "audio/pcm;rate=24000", "data": "AAAA"}}]
                        },
                        "turnComplete": True,
                    }
                })
                await asyncio.sleep(60)
            return gen()

    monkeypatch.setattr(gemini_call.websockets, "connect", lambda *args, **kwargs: MockGeminiWs())
    db = SimpleNamespace(scalar=AsyncMock(return_value=None), rollback=AsyncMock())

    async def database():
        yield db

    app = FastAPI()
    app.include_router(live_gemini.router)
    app.dependency_overrides[get_db] = database
    app.dependency_overrides[call_learner_id] = lambda: 1

    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50000)) as client:
        with client.websocket_connect(
            "ws://localhost/api/mira/live/gemini", headers={"origin": "http://localhost"}
        ) as ws:
            ws.send_json({"sample_rate": 24000})
            init_ready = ws.receive_json()
            assert init_ready["type"] == "ready"
            assert init_ready["provider"] == "gemini"
            ws.send_bytes(b"\x00\x00" * 480)
            received_types = []
            for _ in range(4):
                msg = ws.receive_json()
                received_types.append(msg["type"])
            assert "transcript" in received_types
            assert "audio" in received_types
            assert "response_done" in received_types


@pytest.mark.asyncio
async def test_prepare_audio_model_call_does_not_expire_learner(db_session):
    from app.repositories.learners import get_or_create_learner
    from app.schemas.live import LiveStart

    user = await get_or_create_learner(db_session)
    user_id = user.id
    start = LiveStart(scenario="cafe")
    setup = await call_setup.prepare_audio_model_call(db_session, user_id, start)
    assert setup.user_id == user_id
    assert len(setup.instructions) > 0


