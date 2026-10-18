"""Persistence and cross-session learner context for Mira's conversation area."""
import pytest


@pytest.mark.asyncio
async def test_mira_threads_restore_turns_and_feed_prior_context(client, monkeypatch):
    from app.services.tutor.service import mira_service
    from app.schemas.tutor import MiraTurnResponse

    calls = []

    async def fake_generate_turn(**kwargs):
        calls.append(kwargs)
        return MiraTurnResponse(
            german_text="Das klingt gut. Was möchtest du als Nächstes üben?",
            english_translation="That sounds good. What would you like to practise next?",
        )

    monkeypatch.setattr(mira_service, "generate_turn", fake_generate_turn)

    first = await client.post(
        "/api/mira/turn",
        json={"user_text": "Ich lerne Deutsch für die Arbeit.", "mode": "conversation"},
    )
    assert first.status_code == 200
    conversation_id = first.json()["conversation_id"]

    second = await client.post(
        "/api/mira/turn",
        json={
            "user_text": "Ich möchte sicherer sprechen.",
            "mode": "teacher",
            "conversation_id": conversation_id,
        },
    )
    assert second.status_code == 200
    assert calls[1]["mode"] == "guided_practice"
    assert [turn["role"] for turn in calls[1]["history"]] == [
        "user", "assistant"
    ]
    assert calls[1]["history"][0]["content"] == "Ich lerne Deutsch für die Arbeit."

    reopened = await client.get(f"/api/mira/conversations/{conversation_id}")
    assert reopened.status_code == 200
    assert [item["role"] for item in reopened.json()["messages"]] == [
        "user", "assistant", "user", "assistant"
    ]

    # A new thread receives useful recent context from the completed thread.
    third = await client.post(
        "/api/mira/turn",
        json={"user_text": "Heute übe ich im Café.", "mode": "conversation"},
    )
    assert third.status_code == 200
    assert "Ich möchte sicherer sprechen." in calls[2]["learner_context"]

    history = await client.get("/api/mira/conversations")
    assert history.status_code == 200
    assert len(history.json()) == 2
    assert history.json()[0]["message_count"] == 2


@pytest.mark.asyncio
async def test_mira_voice_transcript_is_persisted_without_audio(client):
    text_turn = await client.post(
        "/api/mira/turn",
        json={"user_text": "Ich fahre morgen nach Berlin.", "mode": "conversation"},
    )
    assert text_turn.status_code == 200
    conversation_id = text_turn.json()["conversation_id"]

    saved = await client.post(
        f"/api/mira/conversations/{conversation_id}/messages",
        json={"role": "user", "content": "Ich spreche jetzt über das Mikrofon."},
    )
    assert saved.status_code == 201
    messages = await client.get(f"/api/mira/conversations/{conversation_id}")
    assert messages.status_code == 200
    assert messages.json()["messages"][-1]["content"] == "Ich spreche jetzt über das Mikrofon."

    context = await client.get("/api/mira/learning-context")
    assert context.status_code == 200
    assert context.json()["level"]
    assert "offizielle" in context.json()["level_note"].lower()


def test_pipecat_voice_call_creates_a_durable_thread_with_both_roles(tmp_path, monkeypatch):
    """Regression: the live route flushed but never committed its new conversation,
    so every voice transcript was silently dropped and the thread vanished."""
    import asyncio

    from fastapi import FastAPI
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from sqlalchemy.pool import NullPool
    from starlette.testclient import TestClient

    from app.core.database import Base
    from app.core.secrets import encrypt_secret
    from app.models.chat_history import ChatHistory
    from app.models.conversation import Conversation
    from app.api.live_access import call_learner_id
    from app.api.routes import live_pipecat
    from app.repositories.learners import get_or_create_learner
    from app.services import conversations

    # NullPool: the test client and asyncio.run use different event loops.
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'mira.db'}", poolclass=NullPool)

    sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def create_schema() -> int:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with sessions() as db:
            learner = await get_or_create_learner(db)
            learner.openrouter_key_encrypted = encrypt_secret("sk-or-v1-learner-test-key")
            await db.commit()
            return learner.id

    learner_id = asyncio.run(create_schema())
    monkeypatch.setattr(live_pipecat, "AsyncSessionLocal", sessions)
    monkeypatch.setattr(conversations, "AsyncSessionLocal", sessions)

    async def fake_pipeline(**kwargs) -> None:
        assert kwargs["openrouter_key"] == "sk-or-v1-learner-test-key"
        await kwargs["on_transcript"]("user", "Ich war heute im Park.")
        await kwargs["on_transcript"]("assistant", "Schön! Was hast du dort gemacht?")
        await kwargs["websocket"].send_json({"type": "test_pipeline_done"})

    monkeypatch.setattr(live_pipecat, "run_pipecat_session", fake_pipeline)

    app = FastAPI()
    app.include_router(live_pipecat.router)
    app.dependency_overrides[call_learner_id] = lambda: learner_id
    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50000)) as client:
        with client.websocket_connect(
            "ws://localhost/api/mira/live/pipecat", headers={"origin": "http://localhost"}
        ) as ws:
            ws.send_json({"scenario": "free_conversation", "sample_rate": 16000})
            started = ws.receive_json()
            assert started["type"] == "conversation_started"
            assert ws.receive_json()["type"] == "test_pipeline_done"

    async def stored() -> tuple[list[str], list[tuple[str, str]]]:
        async with sessions() as db:
            sources = list(await db.scalars(select(Conversation.source)))
            rows = await db.execute(
                select(ChatHistory.role, ChatHistory.content)
                .where(ChatHistory.conversation_id == started["conversation_id"])
                .order_by(ChatHistory.id)
            )
            return sources, [tuple(row) for row in rows.all()]

    sources, messages = asyncio.run(stored())
    asyncio.run(engine.dispose())
    assert sources == ["mira_voice"]
    assert messages == [
        ("user", "Ich war heute im Park."),
        ("assistant", "Schön! Was hast du dort gemacht?"),
    ]


@pytest.mark.asyncio
async def test_history_hides_empty_calls_and_titles_placeholder_threads(client, db_session):
    from app.models.chat_history import ChatHistory
    from app.models.conversation import Conversation
    from app.repositories.learners import get_or_create_learner

    user = await get_or_create_learner(db_session)
    empty = Conversation(user_id=user.id, title="Gespräch mit Mira", source="mira_voice", target_language="de")
    livekit = Conversation(
        user_id=user.id, title="Gespräch mit Mira (LiveKit)", source="mira_voice", target_language="de"
    )
    db_session.add_all([empty, livekit])
    await db_session.flush()
    db_session.add_all([
        ChatHistory(user_id=user.id, conversation_id=livekit.id, role="assistant", content="Hallo!", target_language="de"),
        ChatHistory(user_id=user.id, conversation_id=livekit.id, role="user", content="Ich komme aus Indien.", target_language="de"),
        ChatHistory(user_id=user.id, conversation_id=livekit.id, role="user", content="Ich wohne in Berlin.", target_language="de"),
    ])
    await db_session.commit()

    listed = (await client.get("/api/mira/conversations")).json()
    assert [item["id"] for item in listed] == [livekit.id]
    assert listed[0]["title"] == "Ich komme aus Indien."
    assert listed[0]["message_count"] == 3
