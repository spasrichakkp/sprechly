"""Tests for Mira AI German Teacher endpoints and pedagogical logic."""
import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_mira_profile_and_character_workflow(client):
    ac = client
    # 1. Get initial profile for Sahil
    res = await ac.get("/api/mira/profile")
    assert res.status_code == 200
    profile = res.json()
    assert profile["name"] == "sahil"
    assert profile["display_name"] == "Sahil"
    assert profile["native_language"] == "pa"
    assert profile["current_level"] == "A2"
    assert "flat_hunting" in profile["learning_goals"]

    # 2. Update profile to B1
    res = await ac.post("/api/mira/profile", json={"current_level": "B1", "bio": "Senior Engineer in Berlin"})
    assert res.status_code == 200
    updated = res.json()
    assert updated["current_level"] == "B1"
    assert updated["bio"] == "Senior Engineer in Berlin"

    # 3. Get character config for Mira
    res = await ac.get("/api/mira/character")
    assert res.status_code == 200
    char_cfg = res.json()
    assert char_cfg["name"] == "Mira"
    assert char_cfg["tone"] == "warm_demanding"
    assert char_cfg["correction_mode"] == "conversation"

    # 4. Update teacher correction mode to guided_practice
    res = await ac.post("/api/mira/character", json={"correction_mode": "guided_practice"})
    assert res.status_code == 200
    assert res.json()["correction_mode"] == "guided_practice"


@pytest.mark.asyncio
async def test_mira_teaching_turns_and_corrections(client):
    ac = client
    # Turn 1: Valid German introduction
    res = await ac.post("/api/mira/turn", json={
        "user_text": "Guten Tag! Ich interessiere mich sehr für die Wohnung.",
        "mode": "conversation",
        "scenario": "flat_hunting"
    })
    assert res.status_code == 200
    data = res.json()
    assert len(data["german_text"]) > 0
    assert len(data["english_translation"]) > 0

    # Turn 2: German sentence with preposition/case mistake ('warte auf dem Vermieter')
    res = await ac.post("/api/mira/turn", json={
        "user_text": "Ich stehe vor dem Haus und ich warte auf dem Vermieter.",
        "mode": "guided_practice",
        "scenario": "flat_hunting"
    })
    assert res.status_code == 200
    data = res.json()
    assert len(data["corrections"]) > 0
    corr = data["corrections"][0]
    assert corr["category"] == "case"
    assert "auf den" in corr["corrected"]
    assert "Akkusativ" in corr["reason"] or "accusative" in corr["reason"].lower()

    # Turn 3: Sentence with 'weil' verb order mistake
    res = await ac.post("/api/mira/turn", json={
        "user_text": "Ich nehme die Wohnung, weil ich arbeite in Berlin.",
        "mode": "conversation",
        "scenario": "flat_hunting"
    })
    assert res.status_code == 200
    data = res.json()
    weil_corr = next((c for c in data["corrections"] if c["category"] == "word_order"), None)
    assert weil_corr is not None
    assert "arbeite" in weil_corr["corrected"]


@pytest.mark.asyncio
async def test_mira_structured_b1_lesson_and_hint_ladder(client):
    ac = client
    # 1. Fetch structured lesson
    res = await ac.get("/api/mira/lesson")
    assert res.status_code == 200
    lesson = res.json()
    assert lesson["id"] == "b1-berlin-wohnungssuche"
    assert len(lesson["exercises"]) == 3
    assert len(lesson["vocabulary"]) >= 6

    # Check Hint Ladder has 3 steps
    ex1 = lesson["exercises"][0]
    assert len(ex1["hints"]) == 3
    assert ex1["hints"][0]["type"] == "grammar_clue"
    assert ex1["hints"][1]["type"] == "structural_frame"
    assert ex1["hints"][2]["type"] == "worked_example"

    # 2. Submit incorrect answer to exercise 1
    res = await ac.post("/api/mira/exercise", json={
        "exercise_id": "ex-1",
        "student_answer": "in der Küche / auf den Balkon"
    })
    assert res.status_code == 200
    result = res.json()
    assert result["correct"] is False
    assert result["mistake_logged"] is True

    # 3. Submit correct answer
    res = await ac.post("/api/mira/exercise", json={
        "exercise_id": "ex-1",
        "student_answer": "in die Küche / auf dem Balkon"
    })
    assert res.status_code == 200
    assert res.json()["correct"] is True


@pytest.mark.asyncio
async def test_mira_srs_review_and_data_export(client):
    ac = client
    # 1. Fetch due SRS items
    res = await ac.get("/api/mira/srs/due")
    assert res.status_code == 200
    data = res.json()
    assert "cards" in data
    assert len(data["cards"]) > 0
    card_id = data["cards"][0]["id"]

    # 2. Review flashcard with quality 5 (easy)
    res = await ac.post("/api/mira/srs/review", json={"card_id": card_id, "quality": 5})
    assert res.status_code == 200
    reviewed = res.json()
    assert reviewed["repetitions"] == 1
    assert reviewed["interval"] == 1
    assert reviewed["ease_factor"] >= 2.5

    # 3. Export data
    res = await ac.get("/api/mira/export")
    assert res.status_code == 200
    export = res.json()
    assert export["learner"]["display_name"] == "Sahil"
    assert len(export["flashcards"]) > 0


@pytest.mark.asyncio
async def test_mira_neural_tts_and_openrouter_routing(client):
    ac = client
    # 1. Test neural TTS endpoint
    res = await ac.get("/api/mira/tts?text=Hallo+Sahil&voice=de-DE-KatjaNeural")
    assert res.status_code == 200
    assert res.headers["content-type"] == "audio/mpeg"
    assert len(res.content) > 1000

    # 2. Test turn endpoint accepts OpenRouter configuration
    res = await ac.post("/api/mira/turn", json={
        "user_text": "Guten Tag!",
        "openrouter_api_key": "mock_or_key",
        "openrouter_model": "meta-llama/llama-3.3-70b-instruct"
    })
    assert res.status_code == 200
    assert len(res.json()["german_text"]) > 0

