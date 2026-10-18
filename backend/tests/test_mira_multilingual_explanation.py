"""Tests for Mira Multilingual Explanation Bridge (German + English + Punjabi)."""
import pytest
from app.services.tutor.service import mira_service
from app.content.scenarios import CURATED_SCENARIOS


def test_deterministic_punjabi_gurmukhi_explanation():
    """Verify deterministic pedagogical engine explains Kasus using Punjabi Karak markers."""
    query = "ਮੈਨੂੰ ਸਮਝਾਓ Dativ ਕਦੋਂ ਲੱਗਦਾ ਹੈ ਅਤੇ Akkusativ ਨਾਲ ਕੀ ਫਰਕ ਹੈ?"
    res = mira_service._generate_deterministic_turn(
        user_text=query,
        mode="guided_practice",
        scenario_info=CURATED_SCENARIOS["flat_hunting"],
        explanation_language="pa",
        corrections=[]
    )
    assert res.explanation_text is not None
    # Linguistic bridge to Punjabi Karak
    assert "ਕਾਰਕ" in res.explanation_text or "ਕਿਸ" in res.explanation_text
    assert "Akkusativ" in res.explanation_text
    assert "Dativ" in res.explanation_text
    # Spoken German turn
    assert "Kasus" in res.german_text or "Akkusativ" in res.german_text
    # Board actions created
    assert len(res.board_actions) >= 2
    actions = [ba.action for ba in res.board_actions]
    assert "create_sticky" in actions
    assert "create_sentence_bracket" in actions


def test_deterministic_punjabi_romanized_explanation():
    """Verify deterministic engine detects Romanized Punjabi grammar inquiry."""
    query = "Akkusativ kyu lagya aithe? Samjhao please"
    res = mira_service._generate_deterministic_turn(
        user_text=query,
        mode="guided_practice",
        scenario_info=CURATED_SCENARIOS["flat_hunting"],
        explanation_language="pa",
        corrections=[]
    )
    assert res.explanation_text is not None
    assert len(res.board_actions) > 0


def test_deterministic_english_grammar_explanation():
    """Verify deterministic engine explains preposition case in English."""
    query = "Why do we use den instead of dem with warten auf?"
    res = mira_service._generate_deterministic_turn(
        user_text=query,
        mode="guided_practice",
        scenario_info=CURATED_SCENARIOS["flat_hunting"],
        explanation_language="en",
        corrections=[]
    )
    assert res.explanation_text is not None
    assert "Accusative" in res.explanation_text or "Akkusativ" in res.explanation_text
    assert len(res.board_actions) > 0


@pytest.mark.asyncio
async def test_api_turn_multilingual_integration(client, monkeypatch):
    """Test API endpoint /api/mira/turn handling multilingual explanation request."""
    # Ensure offline test stability by bypassing external HTTP
    async def mock_call_llm(*args, **kwargs):
        return None  # Triggers deterministic fallback cleanly

    monkeypatch.setattr(mira_service, "_call_llm_turn", mock_call_llm)

    turn_res = await client.post("/api/mira/turn", json={
        "user_text": "ਮੈਨੂੰ ਸਮਝਾਓ Dativ kithon aunda?",
        "mode": "guided_practice",
        "explanation_language": "pa"
    })
    assert turn_res.status_code == 200
    data = turn_res.json()
    assert "german_text" in data
    assert data["explanation_text"] is not None
    assert len(data["board_actions"]) > 0
