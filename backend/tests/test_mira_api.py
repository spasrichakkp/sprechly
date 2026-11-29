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
    assert [card["word"] for card in export["flashcards"]] == ["die Warmmiete", "die Kaltmiete", "die Kaution"]

    # 4. A reset gives the same three starter cards again
    assert (await ac.post("/api/mira/reset")).status_code == 200
    cards = (await ac.get("/api/mira/export")).json()["flashcards"]
    assert [(card["word"], card["definition"]) for card in cards][0] == ("die Warmmiete", "rent including heating/utilities")
    assert [card["word"] for card in cards] == ["die Warmmiete", "die Kaltmiete", "die Kaution"]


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

