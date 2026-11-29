"""The Tafel is kept per session (one page load) and Mira's notes are stored once."""

from datetime import datetime

import pytest

from app.services.tafel import checks
from app.schemas.tafel import LiveCorrection

SESSION_A = "tafel-1791000000000-aaaaaa"
SESSION_B = "tafel-1791000900000-bbbbbb"


def _fake_analyzer(monkeypatch) -> None:
    async def fake_analyze(text: str, api_key: str | None = None, **given) -> LiveCorrection | None:
        if "gehen" not in text:
            return None
        return LiveCorrection(
            original=text,
            corrected=text.replace("gehen", "gehe"),
            fixes=[{"wrong": "gehen", "right": "gehe", "category": "verb_form",
                    "explanation": "ich gehe", "rule_name": "Verbkonjugation"}],
        )

    monkeypatch.setattr(checks, "analyze_learner_turn", fake_analyze)


@pytest.mark.asyncio
async def test_a_session_counts_its_better_versions_apart_from_mistakes(client):
    for item_id, kind in (("learner-correction-r-1", "rewrite"), ("learner-correction-r-2", "rewrite")):
        await client.post("/api/mira/whiteboard/item", json={
            "id": item_id, "item_type": "learner_correction", "created_by": "mira",
            "data": {"kind": kind, "fixes": [], "source": "live", "tafel_session_id": SESSION_A},
        })

    [session] = (await client.get("/api/mira/tafel/sessions")).json()
    assert (session["correction_count"], session["rewrite_count"], session["fix_count"]) == (2, 2, 0)


@pytest.mark.asyncio
async def test_each_session_has_its_own_tafel(client, monkeypatch):
    _fake_analyzer(monkeypatch)
    typed = await client.post(
        "/api/mira/tafel/check",
        json={"text": "Ich gehen heute ins Kino.", "tafel_session_id": SESSION_A},
    )
    round_check = await client.post(
        "/api/mira/exam/sessions/b1-round-1/tafel-corrections",
        json={"teil": 1, "turns": [{"turn_index": 2, "content": "Ich gehen oft schwimmen."}],
              "tafel_session_id": SESSION_B},
    )
    typed_id = typed.json()["corrections"][0]["id"]
    round_id = round_check.json()["corrections"][0]["id"]

    sessions = (await client.get("/api/mira/tafel/sessions")).json()
    assert [s["id"] for s in sessions] == [SESSION_B, SESSION_A]  # newest first
    by_id = {s["id"]: s for s in sessions}
    assert by_id[SESSION_A]["kinds"] == ["einfach_reden"]
    assert by_id[SESSION_B]["kinds"] == ["b1"]
    assert by_id[SESSION_A]["correction_ids"] == [typed_id]
    assert by_id[SESSION_A]["fix_count"] == 1
    assert by_id[SESSION_A]["rewrite_count"] == 0

    board_a = (await client.get(f"/api/mira/whiteboard?tafel_session_id={SESSION_A}")).json()
    board_b = (await client.get(f"/api/mira/whiteboard?tafel_session_id={SESSION_B}")).json()
    assert [item["id"] for item in board_a] == [typed_id]
    assert [item["id"] for item in board_b] == [round_id]
    assert (await client.get("/api/mira/whiteboard?tafel_session_id=tafel-new")).json() == []

    # Clearing one session leaves the other session's Tafel alone.
    await client.delete(f"/api/mira/whiteboard/clear?tafel_session_id={SESSION_A}")
    assert [s["id"] for s in (await client.get("/api/mira/tafel/sessions")).json()] == [SESSION_B]


@pytest.mark.asyncio
async def test_moving_a_card_keeps_its_session_and_saved_fields(client, monkeypatch):
    _fake_analyzer(monkeypatch)
    typed = await client.post(
        "/api/mira/tafel/check",
        json={"text": "Ich gehen heute ins Kino.", "tafel_session_id": SESSION_A},
    )
    card = typed.json()["corrections"][0]

    # The board sends only what it draws, from whichever session it shows.
    moved = await client.post("/api/mira/whiteboard/item", json={
        "id": card["id"], "item_type": "learner_correction", "created_by": "mira",
        "data": {"original": card["original"], "corrected": card["corrected"], "fixes": card["fixes"],
                 "x": 80, "y": 400, "tafel_session_id": SESSION_B},
    })
    data = moved.json()["data"]
    assert data["tafel_session_id"] == SESSION_A
    assert data["source"] == "text"
    assert (data["x"], data["y"]) == (80, 400)


@pytest.mark.asyncio
async def test_older_items_are_grouped_by_day_and_reply_notes_stay_hidden(client, db_session):
    from app.models.mira import MiraWhiteboardItem
    from app.repositories.learners import get_or_create_learner

    user = await get_or_create_learner(db_session)
    when = datetime(2026, 10, 3, 12, 0)
    for item_id, item_type, data in (
        ("learner-correction-old-1", "learner_correction", '{"fixes": [{"wrong": "a"}], "source": "live"}'),
        ("mira-sticky-1-0", "sticky", '{"title": "Tipp", "text": "V2"}'),
        ("wb-duplicate", "sticky", '{"title": "Tipp", "text": "V2"}'),  # same note saved twice
        ("mira-pipecat-1", "sticky", '{"title": "reply note"}'),  # hidden since live Tafel v2
    ):
        db_session.add(MiraWhiteboardItem(
            id=item_id, user_id=user.id, scenario_id="free_conversation", item_type=item_type,
            data_json=data, created_by="mira", created_at=when, updated_at=when,
        ))
    await db_session.commit()

    sessions = (await client.get("/api/mira/tafel/sessions")).json()
    assert len(sessions) == 1
    legacy = sessions[0]
    assert legacy["legacy"] is True
    assert legacy["id"].startswith("legacy-2026-10-0")
    assert legacy["kinds"] == ["einfach_reden"]
    board = (await client.get(f"/api/mira/whiteboard?tafel_session_id={legacy['id']}")).json()
    assert [item["id"] for item in board] == ["learner-correction-old-1", "mira-sticky-1-0"]


@pytest.mark.asyncio
async def test_typed_turn_notes_are_stored_once_under_the_returned_id(client, db_session, monkeypatch):
    import json

    from sqlalchemy import select

    from app.models.mira import MiraWhiteboardItem
    from app.services.tutor.service import mira_service
    from app.schemas.tutor import BoardAction, MiraTurnResponse

    async def fake_generate_turn(**kwargs):
        return MiraTurnResponse(
            german_text="Schön!",
            english_translation="Nice!",
            board_actions=[BoardAction(action="create_sticky", title="Tipp", text="V2"),
                           BoardAction(action="highlight_item")],
        )

    monkeypatch.setattr(mira_service, "generate_turn", fake_generate_turn)
    response = await client.post(
        "/api/mira/turn", json={"user_text": "Gestern ich bin gegangen.", "tafel_session_id": SESSION_A}
    )
    note_id = response.json()["board_actions"][0]["item_id"]
    assert note_id.startswith("wb-")
    assert response.json()["board_actions"][1]["item_id"] is None  # not a board item

    # The board draws the note under that id and saves its position: still one row.
    await client.post("/api/mira/whiteboard/item", json={
        "id": note_id, "item_type": "sticky", "created_by": "mira",
        "data": {"title": "Tipp", "text": "V2", "x": 740, "y": 80},
    })
    rows = (await db_session.scalars(select(MiraWhiteboardItem))).all()
    assert [row.id for row in rows] == [note_id]
    stored = json.loads(rows[0].data_json)
    assert stored["tafel_session_id"] == SESSION_A
    assert (stored["x"], stored["y"]) == (740, 80)


@pytest.mark.asyncio
async def test_live_corrections_are_saved_with_the_calls_session(monkeypatch):
    from app.services.live import persistence

    saved = []

    async def fake_save(session, *, user_id, scenario_id, correction):
        saved.append(correction)

    monkeypatch.setattr(persistence, "save_learner_correction", fake_save)
    await persistence.learner_correction_saver(1, "free_conversation", SESSION_A)(
        {"id": "learner-correction-s-1", "fixes": []}
    )
    assert saved[0]["tafel_session_id"] == SESSION_A
    assert saved[0]["source"] == "live"


def test_tafel_session_ids_are_validated():
    from pydantic import ValidationError

    from app.schemas.whiteboard import TafelCheckRequest

    with pytest.raises(ValidationError):
        TafelCheckRequest(text="Hallo", tafel_session_id="../../etc")
