"""Settings → Lernprofil: the learner's name and native language reach every prompt."""

import pytest

from app.services.live.prompts import b1_exam_session_config, live_session_config
from app.models.mira import ExamLevel
from app.content.languages import NATIVE_LANGUAGES
from app.services.learner.identity import LearnerIdentity
from app.content.scenarios import CURATED_SCENARIOS
from app.services.tutor.service import mira_service


@pytest.mark.asyncio
async def test_profile_offers_every_native_language_and_matching_explanation_languages(client):
    profile = (await client.get("/api/mira/profile")).json()
    assert {option["code"] for option in profile["native_language_options"]} == set(NATIVE_LANGUAGES)
    assert [o["code"] for o in profile["explanation_language_options"]] == ["en", "pa", "de"]

    updated = (await client.post("/api/mira/profile", json={
        "display_name": "  Aylin   Kaya ", "native_language": "tr", "explanation_language": "tr",
    })).json()
    assert updated["display_name"] == "Aylin Kaya"
    assert updated["native_language"] == "tr" and updated["native_language_name"] == "Türkisch"
    assert updated["explanation_language"] == "tr"
    assert [o["code"] for o in updated["explanation_language_options"]] == ["en", "tr", "de"]

    # "Explain in my native language" follows a new native language.
    moved = (await client.post("/api/mira/profile", json={"native_language": "hi"})).json()
    assert moved["explanation_language"] == "hi"
    character = (await client.get("/api/mira/character")).json()
    assert character["explanation_language"] == "hi"


@pytest.mark.asyncio
async def test_profile_rejects_empty_names_and_unknown_languages(client):
    assert (await client.post("/api/mira/profile", json={"display_name": "   "})).status_code == 422
    assert (await client.post("/api/mira/profile", json={"display_name": "<b>x</b>"})).status_code == 422
    assert (await client.post("/api/mira/profile", json={"native_language": "xx"})).status_code == 422
    # Explanations exist in English, German and the native language (Punjabi here) only.
    assert (await client.post("/api/mira/profile", json={"explanation_language": "fr"})).status_code == 422
    assert (await client.get("/api/mira/profile")).json()["display_name"] == "Sahil"


def test_live_prompts_use_the_learner_name_and_native_language():
    learner = LearnerIdentity(name="Aylin", native_language="tr")
    talk = live_session_config(
        "B1", "tr", CURATED_SCENARIOS["beim_arzt"]["role_description"], "balanced", learner=learner
    )["instructions"]
    assert "conversation with Aylin" in talk and "Turkish (Türkçe)" in talk
    assert "explanation language is Turkish" in talk
    assert "Aylin hat Erkältungssymptome" in talk
    assert "Sahil" not in talk and "Punjabi" not in talk and "{learner}" not in talk

    for mode in ("partner", "teacher"):
        for teil in (1, 2, 3):
            for level in ExamLevel:
                text = b1_exam_session_config(
                    "B1", "en", mode, teil, "Thema", learner=learner, exam_level=level
                )["instructions"]
                assert "Aylin" in text, (mode, teil, level)
                assert "Sahil" not in text and "{learner}" not in text
                assert " his " not in text and " him " not in text


@pytest.mark.asyncio
async def test_typed_turn_gets_the_saved_learner(client, monkeypatch):
    seen = {}

    async def fake_generate_turn(**kwargs):
        seen.update(kwargs)
        return mira_service._generate_deterministic_turn(
            user_text=kwargs["user_text"], mode=kwargs["mode"],
            scenario_info=CURATED_SCENARIOS["flat_hunting"],
            explanation_language=kwargs["explanation_language"], corrections=[],
            learner=kwargs["learner"],
        )

    monkeypatch.setattr(mira_service, "generate_turn", fake_generate_turn)
    await client.post("/api/mira/profile", json={"display_name": "Aylin", "native_language": "tr"})
    await client.post("/api/mira/turn", json={"user_text": "Hallo", "explanation_language": "en"})
    assert seen["learner"] == LearnerIdentity(name="Aylin", native_language="tr")


@pytest.mark.asyncio
async def test_typed_prompt_names_the_learner_and_the_chosen_explanation_language(monkeypatch):
    import httpx


    captured = {}

    async def fake_post(self, url, **kwargs):
        captured["prompt"] = kwargs["json"]["messages"][0]["content"]
        return httpx.Response(500, request=httpx.Request("POST", url), text="offline")

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    await mira_service._call_llm_turn(
        user_text="Warum dem?", mode="conversation",
        scenario_info=CURATED_SCENARIOS["beim_arzt"], sahil_level="B1",
        character_tone="friendly_encouraging", explanation_language="hi", corrections=[],
        history=None, openrouter_api_key="test-key", learner=LearnerIdentity(name="Ravi", native_language="hi"),
    )
    prompt = captured["prompt"]
    assert "speaking with Ravi" in prompt and "native Hindi speaker" in prompt
    assert "explanation language is Hindi ('hi')" in prompt
    assert "ने, को, से" in prompt  # the Hindi grammar bridge
    assert "Ravi hat Erkältungssymptome" in prompt
    assert "Sahil" not in prompt and "Karak" not in prompt


def test_offline_engine_answers_in_english_for_a_native_language_it_has_no_text_for():
    hindi = LearnerIdentity(name="Ravi", native_language="hi")
    assert hindi.asks_in_native_language("मुझे Dativ समझाओ")
    assert not hindi.asks_in_native_language("Akkusativ kyu lagya?")  # romanized Punjabi

    res = mira_service._generate_deterministic_turn(
        user_text="मुझे Dativ समझाओ", mode="guided_practice",
        scenario_info=CURATED_SCENARIOS["flat_hunting"], explanation_language="hi",
        corrections=[], learner=hindi,
    )
    assert res.explanation_language == "en"
    assert "Dative" in res.explanation_text
    assert "Ravi" in res.german_text
    assert "Hindi" in res.next_action


GERMAN_EXPLANATION = (
    "### Teil 1: Kernregel Im Deutschen hat jedes Nomen ein Genus. „Bus“ ist maskulin, deshalb "
    "heißt es im Dativ „mit dem Bus“. Das Genus ist fest und man muss es mit dem Nomen lernen."
)
TURKISH_EXPLANATION = (
    "## Bölüm 1: Temel kural Almancada „mit“ edatı her zaman Dativ ister. „Bus“ kelimesi eril "
    "(der Bus) olduğu için Dativ halinde „dem Bus“ olur. Türkçede cinsiyet yoktur, bu yüzden "
    "artikeli kelimeyle birlikte öğrenmelisin."
)


def test_written_in_recognises_german_but_not_german_examples():
    from app.services.learner.language_check import written_in

    assert not written_in(GERMAN_EXPLANATION, "tr")
    assert written_in(TURKISH_EXPLANATION, "tr")
    assert written_in(
        "In German, every noun has a gender: masculine (der), feminine (die) or neuter (das). "
        "The preposition mit always takes the dative, so we say mit dem Bus in a sentence.", "en"
    )
    assert not written_in(GERMAN_EXPLANATION, "pa")  # no Gurmukhi at all
    assert written_in(GERMAN_EXPLANATION, "de") and written_in("", "tr")


@pytest.mark.asyncio
async def test_explanation_in_german_is_rewritten_once_in_the_chosen_language(monkeypatch):
    import json

    import httpx


    replies = iter([GERMAN_EXPLANATION, TURKISH_EXPLANATION])
    requests = []

    async def fake_post(self, url, **kwargs):
        requests.append(kwargs["json"]["messages"])
        body = {"german_text": "Gute Frage!", "english_translation": "Good question!",
                "explanation_text": next(replies), "explanation_language": "tr"}
        return httpx.Response(200, request=httpx.Request("POST", url), json={
            "choices": [{"message": {"content": json.dumps(body)}}]})

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    result = await mira_service._call_llm_turn(
        user_text="Warum mit dem Bus?", mode="conversation",
        scenario_info=CURATED_SCENARIOS["flat_hunting"], sahil_level="B1",
        character_tone="friendly_encouraging", explanation_language="tr", corrections=[],
        history=None, openrouter_api_key="test-key", learner=LearnerIdentity(name="Aylin", native_language="tr"),
    )
    assert result.explanation_text == TURKISH_EXPLANATION
    assert len(requests) == 2
    assert "must be written in Turkish" in requests[1][-1]["content"]
    assert "Write every heading and every sentence of 'explanation_text' in Turkish (Türkçe)" in requests[0][0]["content"]
