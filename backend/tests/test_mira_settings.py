"""Settings that change how Mira teaches actually reach her prompts."""

import pytest

from app.services.live.prompts import live_session_config
from app.content.tutor_prompts import MIRA_TONES
from app.services.tutor.prompts import tone_guidance


def test_chosen_personality_reaches_the_live_prompt():
    direct = live_session_config("B1", "en", "Alltag", "balanced", tone="direct_structured")
    assert MIRA_TONES["direct_structured"] in direct["instructions"]
    # Older saved values ("warm_demanding") fall back to the default personality.
    assert tone_guidance("warm_demanding") == MIRA_TONES["friendly_encouraging"]


@pytest.mark.asyncio
async def test_personality_is_saved_and_used_for_typed_replies(client, monkeypatch):
    from app.services.tutor.service import mira_service
    from app.schemas.tutor import MiraTurnResponse

    saved = await client.post("/api/mira/character", json={"tone": "berlin_colloquial"})
    assert saved.json()["tone"] == "berlin_colloquial"

    used = []

    async def fake_generate_turn(**kwargs):
        used.append(kwargs["character_tone"])
        return MiraTurnResponse(german_text="Na, wie geht's?", english_translation="How are you?")

    monkeypatch.setattr(mira_service, "generate_turn", fake_generate_turn)
    await client.post("/api/mira/turn", json={"user_text": "Hallo Mira!"})
    assert used == ["berlin_colloquial"]


def test_an_explanation_that_recommends_another_form_is_dropped():
    from app.services.tutor.corrections import consistent_reason

    reason = "Nach der Präposition 'mit' steht der Dativ; 'Freund' ist maskulin, daher 'meinen' (Dativ Singular)."
    assert consistent_reason("mit meine Freund", "mit meinem Freund", reason) == (
        "Nach der Präposition 'mit' steht der Dativ."
    )
    # Explanations that quote the learner's or the corrected words stay untouched.
    fine = "Bei 'ich' endet 'gehen' auf -e: 'gehe'."
    assert consistent_reason("ich gehen", "ich gehe", fine) == fine
    assert consistent_reason("meine", "meinem", "Hier 'meinen'.") == "Richtig ist: meinem."


def test_typed_reply_prompt_names_the_active_mode_and_quality_rules():
    from app.content.tutor_prompts import ACTIVE_MODE_GUIDANCE, LANGUAGE_QUALITY_RULES

    assert "SprachPartner" in ACTIVE_MODE_GUIDANCE["conversation"]
    assert "follow-up question" in ACTIVE_MODE_GUIDANCE["conversation"]
    assert "'du'" in LANGUAGE_QUALITY_RULES
    live = live_session_config("B1", "en", "Alltag", "balanced")["instructions"]
    assert "Never call a sentence good" in live


@pytest.mark.asyncio
async def test_the_active_mode_reaches_the_typed_prompt(monkeypatch):
    import httpx

    from app.services.tutor.service import mira_service

    sent = []

    class FakeResponse:
        status_code = 200

        def raise_for_status(self): ...

        def json(self):
            return {"choices": [{"message": {"content": '{"german_text": "Super!", "english_translation": "Great!", "corrections": [{"original": "mit meine Freund", "corrected": "mit meinem Freund", "reason": "Dativ; daher \'meinen\'.", "category": "case"}]}'}}]}

    class FakeClient:
        def __init__(self, *args, **kwargs): ...
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def post(self, url, json=None, headers=None):
            sent.append(json)
            authorizations.append(headers["Authorization"])
            return FakeResponse()

    authorizations = []
    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    result = await mira_service.generate_turn(
        user_text="Ich war mit meine Freund da.", mode="conversation", openrouter_api_key="sk-or-v1-learner"
    )
    assert authorizations == ["Bearer sk-or-v1-learner"]  # the learner's own key

    system_prompt = sent[0]["messages"][0]["content"]
    assert "ACTIVE MODE NOW: SprachPartner" in system_prompt
    assert result.corrections[0].reason == "Dativ."  # "daher 'meinen'" contradicted the fix


@pytest.mark.asyncio
async def test_tafel_check_uses_its_own_model_without_hidden_reasoning(monkeypatch):
    from app.core.config import settings
    import httpx

    from app.services.tafel import analysis

    sent = []

    class FakeResponse:
        def raise_for_status(self): ...
        def json(self):
            return {"choices": [{"message": {"content": '{"has_errors": false, "corrected": "", "fixes": []}'}}]}

    class FakeClient:
        def __init__(self, *args, **kwargs): ...
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def post(self, url, headers=None, json=None):
            sent.append(json)
            return FakeResponse()

    monkeypatch.setattr(settings, "MIRA_TAFEL_MODEL", "openrouter/auto")
    monkeypatch.setattr(settings, "MIRA_EXAM_MODEL", "openai/gpt-4.1")
    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    await analysis.analyze_learner_turn("Ich gehe heute ins Kino mit meinem Freund.", "test-key")

    assert sent[0]["model"] == "openrouter/auto"  # B1 evaluation keeps MIRA_EXAM_MODEL
    assert sent[0]["reasoning"] == {"enabled": False}
