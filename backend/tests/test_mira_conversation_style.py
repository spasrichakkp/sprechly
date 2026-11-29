"""Einfach Reden is a conversation: Mira reacts and asks, corrections are written."""

import json

import httpx
import pytest

from app.content.tutor_prompts import ACTIVE_MODE_GUIDANCE
from app.core.secrets import encrypt_secret
from app.models.mira import ExamLevel
from app.repositories import conversations as threads
from app.repositories.learners import get_or_create_learner
from app.schemas.live import LiveStart
from app.schemas.tafel import CorrectionKind
from app.services.conversations import get_recent_thread_history, without_feedback_template
from app.services.learner.context import build_learner_context
from app.services.live.call_setup import prepare_pipecat_call
from app.services.live.prompts import live_session_config
from app.services.tafel.analysis import analyze_learner_turn
from app.services.tafel.prompt import check_messages

KEY = "sk-or-v1-learner"
TEMPLATED = (
    "Das klingt nach einer schönen Routine. Du könntest sagen: „Ich meditiere jeden Tag.“ "
    "„Auch“ betont eine weitere Möglichkeit.\n\nMagst du lieber Yoga oder Meditation?"
)


def _live(mode: str, **options) -> str:
    return live_session_config(
        "B2", "en", "Alltag", "balanced", teaching_mode=mode, exam_level=ExamLevel.B2, **options
    )["instructions"]


@pytest.mark.parametrize("mode", ["partner", "teacher"])
def test_with_written_corrections_mira_only_converses(mode):
    text = _live(mode, written_corrections=True)

    assert "give no spoken feedback" in text and "never say 'Du könntest sagen'" in text
    assert "idiomatic B2 alternatives (e.g. obligatorisch → unverzichtbar)" in text
    assert "never repeat the same feedback template twice in a row" in text
    assert "exactly one follow-up question" in text
    assert "micro-correction" not in text and "Explain briefly" not in text


def test_the_two_modes_still_differ_and_audio_providers_keep_spoken_feedback():
    assert "LEHRER" in _live("teacher", written_corrections=True)
    assert "weakest phrase" in _live("teacher", written_corrections=True)
    assert "weakest phrase" not in _live("partner", written_corrections=True)
    # OpenRouter/Gemini/OpenAI audio calls have no written corrections: Mira still says them.
    spoken = _live("partner")
    assert "micro-correction" in spoken and "give no spoken feedback" not in spoken
    assert "obligatorisch → unverzichtbar" in spoken


def test_typed_modes_keep_corrections_out_of_the_spoken_reply():
    for mode in ("conversation", "guided_practice"):
        assert "follow-up question" in ACTIVE_MODE_GUIDANCE[mode]
    assert "gives the improved sentence" not in ACTIVE_MODE_GUIDANCE["guided_practice"]


@pytest.mark.parametrize(("saved", "sent"), [
    (TEMPLATED, "Magst du lieber Yoga oder Meditation?"),
    ('Müde, das kenne ich. Du könntest sagen: "Mein Tag war langweilig." Was war los?', "Was war los?"),
    ("Du könntest sagen: „Ich bin müde.“", ""),
    ("Das ist schade. Was würdest du ihnen sagen?", "Das ist schade. Was würdest du ihnen sagen?"),
])
def test_the_old_correction_template_is_not_shown_to_the_model_again(saved, sent):
    assert without_feedback_template(saved) == sent


@pytest.mark.asyncio
async def test_a_saved_thread_reaches_a_call_without_the_template(db_session):
    learner = await get_or_create_learner(db_session)
    learner.openrouter_key_encrypted = encrypt_secret("sk-or-v1-" + "a" * 40)
    thread = await threads.new_conversation(db_session, learner.id, "Meditation", "mira_voice")
    # The learner's own words are never rewritten, even if they quote the phrase.
    threads.add_message(db_session, learner.id, thread.id, "user", "Du könntest sagen, ich mag Yoga.")
    threads.add_message(db_session, learner.id, thread.id, "assistant", TEMPLATED)
    await db_session.commit()

    history = await get_recent_thread_history(db_session, learner.id, thread.id)
    assert sorted(turn["content"] for turn in history) == [
        "Du könntest sagen, ich mag Yoga.", "Magst du lieber Yoga oder Meditation?",
    ]
    memory = (await build_learner_context(db_session, learner.id))["prompt"]
    assert "Magst du lieber Yoga" in memory and "Auch“ betont" not in memory

    setup = await prepare_pipecat_call(
        db_session, learner.id, LiveStart.model_validate({"conversation_id": thread.id})
    )
    assert "give no spoken feedback" in setup.instructions
    stored = await threads.thread_messages(db_session, learner.id, thread.id)
    assert TEMPLATED in [message.content for message in stored]


@pytest.mark.asyncio
async def test_a_typed_free_conversation_has_its_own_role(monkeypatch):
    from app.services.tutor.service import mira_service

    sent = []

    class Reply:
        status_code = 200

        def raise_for_status(self): ...

        def json(self):
            return {"choices": [{"message": {"content": '{"german_text": "Schön! Und dann?"}'}}]}

    class Client:
        def __init__(self, *args, **kwargs): ...
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def post(self, url, json=None, headers=None):
            sent.append(json)
            return Reply()

    monkeypatch.setattr(httpx, "AsyncClient", Client)
    await mira_service.generate_turn(
        user_text="Hallo!", scenario="free_conversation", openrouter_api_key=KEY, exam_level="B2"
    )

    system = sent[0]["messages"][0]["content"]
    assert "unterhältst dich frei" in system and "free_conversation" not in system
    assert "idiomatic B2 alternatives" in system


def test_the_check_treats_unnatural_word_choice_as_a_mistake_at_the_level():
    system = check_messages("x", level="B2", spoken=True, said_before="")[0]["content"]

    assert "Word choice counts" in system and "'unverzichtbar'" in system
    assert "idiomatic telc B2 expression" in system and "style alone" not in system


def _checker_replies(monkeypatch, *replies: dict) -> list[dict]:
    queue, calls = list(replies), []

    class Reply:
        status_code = 200

        def __init__(self, body): self._body = body
        def raise_for_status(self): ...
        def json(self):
            return {"choices": [{"message": {"content": json.dumps(self._body)}}]}

    class Client:
        def __init__(self, *args, **kwargs): ...
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def post(self, url, headers=None, json=None):
            calls.append(json)
            return Reply(queue.pop(0))

    monkeypatch.setattr(httpx, "AsyncClient", Client)
    return calls


@pytest.mark.asyncio
async def test_a_version_that_borrows_from_mira_is_checked_again_without_her_question(monkeypatch):
    question = "Was glaubst du, überwiegen die Vorteile oder die Nachteile?"
    calls = _checker_replies(
        monkeypatch,
        {"verdict": "better", "better": "Ich glaube, die Vorteile überwiegen, weil es gut ist."},
        {"verdict": "better", "better": "Ich glaube, das ist unverzichtbar."},
    )

    card = await analyze_learner_turn("Ich glaube, das ist obligatorisch.", KEY, said_before=question)

    assert card is not None and card.kind is CorrectionKind.REWRITE
    assert card.corrected == "Ich glaube, das ist unverzichtbar."
    first, second = (call["messages"][1]["content"] for call in calls)
    assert question in first and question not in second


@pytest.mark.asyncio
async def test_one_misheard_word_may_come_from_mira_s_question(monkeypatch):
    calls = _checker_replies(
        monkeypatch, {"verdict": "better", "better": "Meditation hilft mir sehr."}
    )

    card = await analyze_learner_turn(
        "Mediation hilft mir sehr viel mal.", KEY, spoken=True,
        said_before="Wie hilft dir die Meditation?",
    )

    assert card is not None and card.corrected == "Meditation hilft mir sehr."
    assert len(calls) == 1
