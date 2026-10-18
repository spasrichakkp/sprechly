"""Saving Mira's live board notes and transcripts from any voice provider."""

import json

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.models.mira import MiraWhiteboardItem
from app.repositories.learners import get_or_create_learner
from app.services.live import persistence


@pytest.fixture
async def sessions(test_engine, setup_db, monkeypatch):
    factory = async_sessionmaker(test_engine, expire_on_commit=False)
    monkeypatch.setattr(persistence, "AsyncSessionLocal", factory)
    return factory


@pytest.fixture
async def learner_id(sessions) -> int:
    async with sessions() as db:
        return (await get_or_create_learner(db)).id


async def _items(sessions) -> list[MiraWhiteboardItem]:
    async with sessions() as db:
        return list(await db.scalars(select(MiraWhiteboardItem).order_by(MiraWhiteboardItem.id)))


@pytest.mark.asyncio
async def test_pipeline_board_notes_are_saved_as_mira_items(sessions, learner_id):
    save = persistence.board_note_saver(learner_id, "free_conversation", "pipecat")
    await save({"action": "create_sentence_bracket", "text": "Ich habe Hunger."})
    await save({"action": "create_sticky", "text": "dem Mann"})

    items = sorted(await _items(sessions), key=lambda item: item.item_type)
    assert [item.item_type for item in items] == ["sentence_bracket", "sticky"]
    assert all(item.id.startswith("mira-pipecat-") and item.created_by == "mira" for item in items)
    assert json.loads(items[0].data_json) == {"action": "create_sentence_bracket", "text": "Ich habe Hunger."}


@pytest.mark.asyncio
async def test_relayed_board_notes_reach_the_browser_and_the_tafel(sessions, learner_id):
    sent = []

    async def send(event):
        sent.append(event)

    await persistence.relay_board_notes(
        send, "Ich helfe dem Mann mit dem Koffer.", turn_id=4, user_id=learner_id, scenario_id="free_conversation"
    )

    assert sent and all(event["type"] == "board_action" and event["turn_id"] == 4 for event in sent)
    items = await _items(sessions)
    assert sorted(item.data_json for item in items) == sorted(json.dumps(event["action"]) for event in sent)
    assert all(item.id.startswith("mira-live-4-") for item in items)


@pytest.mark.asyncio
async def test_a_failed_board_save_does_not_end_the_call(monkeypatch):
    def broken_session():
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(persistence, "AsyncSessionLocal", broken_session)
    await persistence.board_note_saver(7, "free_conversation", "livekit")({"action": "create_sticky"})


@pytest.mark.asyncio
async def test_transcripts_without_a_thread_are_not_saved(monkeypatch):
    async def must_not_save(*_args):
        raise AssertionError("no thread, nothing to save")

    monkeypatch.setattr(persistence, "persist_mira_message", must_not_save)
    await persistence.transcript_saver(7, None, "pipecat", "s1")("user", "Hallo")
