"""Learner corrections reach the Tafel from typed chat and finished B1 rounds."""

import pytest

from app.services.tafel import checks
from app.schemas.tafel import LiveCorrection
from app.services.tafel.checks import split_for_correction


def _fake_analyzer(monkeypatch, wrong_word: str = "gehen", options: list[dict] | None = None) -> list[str]:
    """Correct `wrong_word` → 'gehe' wherever it occurs; record every analysed text."""
    analysed: list[str] = []

    async def fake_analyze(text: str, api_key: str | None = None, **given) -> LiveCorrection | None:
        analysed.append(text)
        if options is not None:
            options.append(given)
        if wrong_word not in text:
            return None
        return LiveCorrection(
            original=text,
            corrected=text.replace(wrong_word, "gehe"),
            fixes=[{"wrong": wrong_word, "right": "gehe", "category": "verb_form",
                    "explanation": "ich gehe", "rule_name": "Verbkonjugation"}],
        )

    monkeypatch.setattr(checks, "analyze_learner_turn", fake_analyze)
    return analysed


@pytest.mark.asyncio
async def test_tafel_shows_corrections_whatever_scenario_is_active(client):
    for item in (
        {"id": "learner-correction-s1-1", "item_type": "learner_correction",
         "scenario_id": "free_conversation", "data": {"fixes": []}},
        {"id": "wb-note-other", "item_type": "sticky", "scenario_id": "free_conversation",
         "data": {"text": "other scenario"}},
        {"id": "wb-note-here", "item_type": "sticky", "scenario_id": "goethe_b1_praesentation",
         "data": {"text": "this scenario"}},
    ):
        assert (await client.post("/api/mira/whiteboard/item", json=item)).status_code == 200

    board = (await client.get("/api/mira/whiteboard?scenario_id=goethe_b1_praesentation")).json()
    assert {item["id"] for item in board} == {"learner-correction-s1-1", "wb-note-here"}

    await client.delete("/api/mira/whiteboard/clear?scenario_id=goethe_b1_praesentation")
    left = (await client.get("/api/mira/whiteboard")).json()
    assert [item["id"] for item in left] == ["wb-note-other"]


@pytest.mark.asyncio
async def test_typed_sentence_is_checked_and_saved_for_the_tafel(client, db_session, monkeypatch):
    from sqlalchemy import select

    from app.models.mira import MiraMistake

    _fake_analyzer(monkeypatch)
    response = await client.post(
        "/api/mira/tafel/check", json={"text": "Ich gehen heute ins Kino.", "scenario_id": "flat_hunting"}
    )
    corrections = response.json()["corrections"]
    assert len(corrections) == 1
    assert corrections[0]["id"].startswith("learner-correction-text-")
    assert corrections[0]["source"] == "text"
    assert corrections[0]["fixes"][0]["right"] == "gehe"

    board = (await client.get("/api/mira/whiteboard?scenario_id=anything")).json()
    assert [item["id"] for item in board] == [corrections[0]["id"]]
    assert (await db_session.scalars(select(MiraMistake.corrected_text))).all() == ["gehe"]

    correct = await client.post("/api/mira/tafel/check", json={"text": "Ich gehe heute ins Kino."})
    assert correct.json()["corrections"] == []


@pytest.mark.asyncio
async def test_tafel_checks_run_on_the_learners_own_openrouter_key(client, monkeypatch, learner_openrouter_key):
    keys: list[str | None] = []

    async def fake_analyze(text: str, api_key: str | None = None, **given) -> LiveCorrection | None:
        keys.append(api_key)
        return None

    monkeypatch.setattr(checks, "analyze_learner_turn", fake_analyze)
    await client.post("/api/mira/tafel/check", json={"text": "Ich gehen heute ins Kino."})
    assert keys == [learner_openrouter_key]


@pytest.mark.asyncio
async def test_finished_b1_round_puts_each_turns_mistakes_on_the_tafel_once(client, monkeypatch):
    analysed = _fake_analyzer(monkeypatch)
    body = {
        "teil": 2,
        "turns": [
            {"turn_index": 2, "content": "Ich gehen jeden Tag zur Arbeit."},
            {"turn_index": 4, "content": "Das finde ich sehr gut und wichtig."},
            {"turn_index": 6, "content": "Ja."},  # too short to check
        ],
    }
    first = await client.post("/api/mira/exam/sessions/b1-1791-abc/tafel-corrections", json=body)
    corrections = first.json()["corrections"]
    assert [(c["turn_index"], c["id"]) for c in corrections] == [
        (2, "learner-correction-b1-b1-1791-abc-2-0")
    ]
    assert corrections[0]["source"] == "b1"
    assert len(analysed) == 2  # "Ja." is not sent to the model

    # A retry (e.g. after a reload) returns the saved card without analysing again.
    again = await client.post("/api/mira/exam/sessions/b1-1791-abc/tafel-corrections", json=body)
    assert [c["id"] for c in again.json()["corrections"]] == ["learner-correction-b1-b1-1791-abc-2-0"]
    assert len(analysed) == 3  # only the correct sentence is checked again

    bad = await client.post("/api/mira/exam/sessions/bad id!/tafel-corrections", json=body)
    assert bad.status_code == 422


@pytest.mark.asyncio
async def test_typed_and_round_checks_use_the_level_practised(client, monkeypatch):
    options: list[dict] = []
    _fake_analyzer(monkeypatch, options=options)
    await client.put(
        "/api/mira/exam/sessions/b1-level-round",
        json={"teil": 2, "level": "B1", "revision": 1, "status": "ended", "turns": []},
    )
    assert (await client.post("/api/mira/character", json={"exam_level": "B2"})).status_code == 200

    await client.post("/api/mira/tafel/check", json={"text": "Ich gehen heute ins Kino."})
    for round_id in ("b1-level-round", "b1-not-saved-yet"):
        await client.post(
            f"/api/mira/exam/sessions/{round_id}/tafel-corrections",
            json={"teil": 2, "turns": [{"turn_index": 2, "content": "Ich gehen jeden Tag zur Arbeit."}]},
        )

    assert [(given["level"], given["spoken"]) for given in options] == [
        ("B2", False),  # typed, at the current level
        ("B1", True),  # the level the saved round was practised at
        ("B2", True),
    ]


@pytest.mark.asyncio
async def test_no_database_transaction_is_held_while_the_model_runs(db_session, monkeypatch):
    from app.repositories.learners import get_or_create_learner
    from app.services.tafel.checks import check_learner_sentences

    open_during_analysis = []

    async def fake_analyze(text, api_key=None, **given):
        open_during_analysis.append(db_session.in_transaction())
        return None

    monkeypatch.setattr(checks, "analyze_learner_turn", fake_analyze)
    user = await get_or_create_learner(db_session)
    await check_learner_sentences(
        db_session, user_id=user.id, scenario_id="s",
        sentences=[("learner-correction-x-0", "Ich gehen heute ins Kino.", {})],
    )
    assert open_during_analysis == [False]


def test_long_turns_are_split_into_whole_sentences():
    sentence = "Ich wohne seit drei Jahren in Berlin und arbeite dort gern. "
    chunks = split_for_correction(sentence * 12, limit=200)
    assert all(len(chunk) <= 200 for chunk in chunks)
    assert all(chunk.endswith("gern.") for chunk in chunks)
    assert " ".join(chunks) == (sentence * 12).strip()
    assert split_for_correction("wort " * 120, limit=100)[0].endswith("wort")


@pytest.mark.asyncio
async def test_app_files_are_always_revalidated(client):
    response = await client.get("/js/app.js")
    assert response.headers["cache-control"] == "no-cache"


@pytest.mark.asyncio
async def test_text_turn_holds_no_transaction_while_mira_thinks(client, db_session, monkeypatch):
    """A typed reply can take 30 s; the Tafel check beside it must be able to save."""
    from app.services.tutor.service import mira_service
    from app.schemas.tutor import MiraTurnResponse

    open_during_reply = []

    async def fake_generate_turn(**kwargs):
        open_during_reply.append(db_session.in_transaction())
        return MiraTurnResponse(german_text="Schön!", english_translation="Nice!")

    monkeypatch.setattr(mira_service, "generate_turn", fake_generate_turn)
    response = await client.post("/api/mira/turn", json={"user_text": "Ich gehen ins Kino."})
    assert response.status_code == 200
    assert response.json()["conversation_id"]  # the new thread was committed first
    assert open_during_reply == [False]


@pytest.mark.asyncio
async def test_text_turn_leaves_the_notebook_to_the_tafel_check(client, db_session, monkeypatch):
    """A typed mistake is saved once: by /tafel/check, not again by /turn."""
    from sqlalchemy import select

    from app.models.mira import MiraMistake
    from app.services.tutor.service import mira_service
    from app.schemas.tutor import CorrectionItem, MiraTurnResponse

    async def fake_generate_turn(**kwargs):
        return MiraTurnResponse(
            german_text="Schön!",
            english_translation="Nice!",
            corrections=[CorrectionItem(original="ich gehen", corrected="ich gehe", reason="ich gehe",
                                        category="verb_form", retry_question="")],
        )

    monkeypatch.setattr(mira_service, "generate_turn", fake_generate_turn)
    checked = await client.post("/api/mira/turn", json={"user_text": "Ich gehen ins Kino.", "tafel_checked": True})
    assert checked.json()["corrections"][0]["corrected"] == "ich gehe"  # still shown in the reply
    assert (await db_session.scalars(select(MiraMistake.corrected_text))).all() == []

    # Without a Tafel check (e.g. exam simulation) /turn keeps saving its own corrections.
    await client.post("/api/mira/turn", json={"user_text": "Ich gehen ins Kino.", "mode": "exam_simulation"})
    assert (await db_session.scalars(select(MiraMistake.corrected_text))).all() == ["ich gehe"]
