"""Live Tafel corrections of the learner's own sentence."""

import asyncio
import json

import pytest

from app.services import mira_live_corrections
from app.services.mira_live_corrections import (
    LiveCorrection,
    analyze_learner_turn,
    should_check_learner_turn,
)
from app.services.mira_pipecat import LearnerCorrectionRelay


class _FakeResponse:
    def __init__(self, payload: dict):
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return {"choices": [{"message": {"content": json.dumps(self._payload)}}]}


def _fake_client(payloads: list):
    calls = []

    class _Client:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def post(self, url, **kwargs):
            calls.append(kwargs["json"])
            payload = payloads.pop(0)
            if isinstance(payload, str):
                return _RawResponse(payload)
            return _FakeResponse(payload)

    return _Client, calls


class _RawResponse(_FakeResponse):
    def __init__(self, raw: str):
        self._raw = raw

    def json(self) -> dict:
        return {"choices": [{"message": {"content": self._raw}}]}


@pytest.fixture
def openrouter_key(monkeypatch):
    monkeypatch.setattr(mira_live_corrections.settings, "OPENROUTER_API_KEY", "test-key")


@pytest.mark.asyncio
async def test_learner_sentence_mistakes_are_returned_as_quoted_fixes(monkeypatch, openrouter_key):
    client, calls = _fake_client([{
        "has_errors": True,
        "corrected": "Ich gehe früh am Morgen ins Café.",
        "fixes": [
            {"wrong": "gehen", "right": "gehe", "category": "verb_form",
             "explanation": "Nach ich: gehe."},
            {"wrong": "fruh", "right": "früh", "category": "spelling",
             "explanation": "früh mit ü."},
            # Accent-only "fix" and an invented word are not shown on the Tafel.
            {"wrong": "Cafe", "right": "Café", "category": "spelling", "explanation": "Akzent."},
            {"wrong": "Kaffee", "right": "Café", "category": "vocabulary", "explanation": "x"},
        ],
    }])
    monkeypatch.setattr(mira_live_corrections.httpx, "AsyncClient", client)

    result = await analyze_learner_turn("Ich gehen fruh am Morgen ins Cafe")

    assert isinstance(result, LiveCorrection)
    assert result.original == "Ich gehen fruh am Morgen ins Cafe"
    assert [(f.wrong, f.right) for f in result.fixes] == [("gehen", "gehe"), ("fruh", "früh")]
    assert calls[0]["temperature"] == 0.1
    assert calls[0]["response_format"] == {"type": "json_object"}


@pytest.mark.asyncio
async def test_correct_sentence_and_malformed_output_produce_no_tafel_card(monkeypatch, openrouter_key):
    client, calls = _fake_client(["not json", {"has_errors": False, "corrected": "", "fixes": []}])
    monkeypatch.setattr(mira_live_corrections.httpx, "AsyncClient", client)

    assert await analyze_learner_turn("Am Morgen gehe ich früh ins Café.") is None
    assert len(calls) == 2  # one retry after the schema mismatch


@pytest.mark.asyncio
async def test_provider_failure_falls_back_to_no_correction(monkeypatch, openrouter_key):
    class _Broken:
        def __init__(self, *args, **kwargs):
            raise mira_live_corrections.httpx.ConnectError("offline")

    monkeypatch.setattr(mira_live_corrections.httpx, "AsyncClient", _Broken)
    assert await analyze_learner_turn("Ich gehen fruh am Morgen ins Cafe") is None


def test_short_answers_and_internal_prompts_are_not_checked():
    assert should_check_learner_turn("Ja, gerne.") is False
    assert should_check_learner_turn("[B1 speaking practice opener]") is False
    assert should_check_learner_turn("Ich gehen fruh ins Cafe") is True


@pytest.mark.asyncio
async def test_relay_sends_and_persists_correction_but_stays_silent_in_exams(monkeypatch):
    correction = LiveCorrection(
        original="Ich gehen ins Kino",
        corrected="Ich gehe ins Kino",
        fixes=[{"wrong": "gehen", "right": "gehe", "category": "verb_form", "explanation": "ich gehe"}],
    )

    async def fake_analyze(text):
        return correction

    monkeypatch.setattr("app.services.mira_pipecat.analyze_learner_turn", fake_analyze)
    sent, saved = [], []

    async def send(event):
        sent.append(event)

    relay = LearnerCorrectionRelay(session_id="s1", send_event=send, on_correction=saved.append)
    relay.check("Ich gehen ins Kino", 3)
    await asyncio.sleep(0)
    await asyncio.sleep(0)

    assert sent[0]["type"] == "learner_correction"
    assert sent[0]["correction"]["id"] == "learner-correction-s1-3"
    assert sent[0]["correction"]["fixes"][0]["category"] == "verb_form"
    assert saved == [sent[0]["correction"]]

    exam_sent = []

    async def exam_send(event):
        exam_sent.append(event)

    exam_relay = LearnerCorrectionRelay(session_id="s2", send_event=exam_send, enabled=False)
    exam_relay.check("Ich gehen ins Kino", 1)
    await asyncio.sleep(0)
    assert exam_sent == []


@pytest.mark.asyncio
async def test_each_fix_carries_its_grammar_rule_and_extra_fixes_are_truncated(
    monkeypatch, openrouter_key
):
    fix = {
        "wrong": "muss arbeiten morgen", "right": "morgen arbeiten muss",
        "category": "word_order", "explanation": "Verb ans Ende.",
        "rule_name": "Nebensatz: Verb am Ende",
        "rule": "Nach weil steht das konjugierte Verb am Ende.",
        "example": "Ich bleibe zu Hause, weil ich lernen muss.",
    }
    client, _ = _fake_client([{
        "has_errors": True,
        "corrected": "Ich habe keine Zeit, weil ich morgen arbeiten muss.",
        "sentence_structure": "Ein weil-Satz ist ein Nebensatz.",
        "fixes": [fix] * 10,
    }])
    monkeypatch.setattr(mira_live_corrections.httpx, "AsyncClient", client)

    result = await analyze_learner_turn("Ich habe nicht Zeit, weil ich muss arbeiten morgen")

    assert result is not None
    assert len(result.fixes) == mira_live_corrections.MAX_FIXES
    assert result.fixes[0].rule_name == "Nebensatz: Verb am Ende"
    assert result.fixes[0].example.startswith("Ich bleibe")
    assert result.sentence_structure == "Ein weil-Satz ist ein Nebensatz."
