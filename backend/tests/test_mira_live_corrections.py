"""Live Tafel corrections of the learner's own sentence."""

import asyncio
import json

import pytest

import httpx

from app.schemas.tafel import MAX_FIXES, CorrectionKind, LiveCorrection
from app.services.tafel.analysis import analyze_learner_turn, should_check_learner_turn
from app.services.live.pipecat.corrections import LearnerCorrectionRelay, last_reply


class _FakeResponse:
    status_code = 200
    text = ""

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


LEARNER_KEY = "sk-or-v1-learner-test-key"


@pytest.fixture
def openrouter_key():
    """The learner's own key, passed to every check (there is no server-wide key)."""
    return LEARNER_KEY


@pytest.mark.asyncio
async def test_learner_sentence_mistakes_are_returned_as_quoted_fixes(monkeypatch, openrouter_key):
    client, calls = _fake_client([{
        "verdict": "correct",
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
    monkeypatch.setattr(httpx, "AsyncClient", client)

    result = await analyze_learner_turn("Ich gehen fruh am Morgen ins Cafe", LEARNER_KEY)

    assert isinstance(result, LiveCorrection)
    assert result.kind is CorrectionKind.FIX
    assert result.original == "Ich gehen fruh am Morgen ins Cafe"
    assert [(f.wrong, f.right) for f in result.fixes] == [("gehen", "gehe"), ("fruh", "früh")]
    assert calls[0]["temperature"] == 0.1
    assert calls[0]["response_format"] == {"type": "json_object"}


@pytest.mark.asyncio
async def test_correct_sentence_and_malformed_output_produce_no_tafel_card(monkeypatch, openrouter_key):
    client, calls = _fake_client(["not json", {"verdict": "ok"}])
    monkeypatch.setattr(httpx, "AsyncClient", client)

    assert await analyze_learner_turn("Am Morgen gehe ich früh ins Café.", LEARNER_KEY) is None
    assert len(calls) == 2  # one retry after the schema mismatch


@pytest.mark.asyncio
async def test_provider_failure_falls_back_to_no_correction(monkeypatch, openrouter_key):
    class _Broken:
        def __init__(self, *args, **kwargs):
            raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx, "AsyncClient", _Broken)
    assert await analyze_learner_turn("Ich gehen fruh am Morgen ins Cafe", LEARNER_KEY) is None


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

    async def fake_analyze(text, api_key=None, **options):
        return correction

    monkeypatch.setattr("app.services.live.pipecat.corrections.analyze_learner_turn", fake_analyze)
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
    # Long enough that eight local mistakes still leave it the learner's own sentence.
    said = (
        "Ich habe nicht Zeit, weil ich muss arbeiten morgen, und danach möchte ich mit meiner "
        "Familie essen gehen, weil meine Mutter Geburtstag hat und wir wollen zusammen in einem "
        "kleinen Restaurant feiern, das ich sehr mag."
    )
    client, _ = _fake_client([{
        "verdict": "correct",
        "corrected": said.replace("muss arbeiten morgen", "morgen arbeiten muss"),
        "fixes": [fix] * 10,
    }])
    monkeypatch.setattr(httpx, "AsyncClient", client)

    result = await analyze_learner_turn(said, LEARNER_KEY)

    assert result is not None and result.kind is CorrectionKind.FIX
    assert len(result.fixes) == MAX_FIXES
    assert result.fixes[0].rule_name == "Nebensatz: Verb am Ende"
    assert result.fixes[0].example.startswith("Ich bleibe")


def _fix(wrong: str, right: str, category: str = "verb_form") -> dict:
    return {"wrong": wrong, "right": right, "category": category, "explanation": "So ist es richtig."}


async def _analysed(monkeypatch, said: str, reply: dict, **options) -> LiveCorrection | None:
    client, _ = _fake_client([reply])
    monkeypatch.setattr(httpx, "AsyncClient", client)
    return await analyze_learner_turn(said, LEARNER_KEY, **options)


@pytest.mark.asyncio
async def test_a_jumbled_sentence_gets_a_better_version_instead_of_a_mistake_list(monkeypatch):
    result = await _analysed(monkeypatch, "Wochenende Training ich abbrechen und weil voll immer so", {
        "verdict": "Better",
        "better": "Am Wochenende muss ich mein Training oft abbrechen, weil es zu voll ist.",
        "tip": "Muster: „Ich muss …, weil …“ " + "x" * 300,
        # A mistake list sent along is ignored, even a broken one.
        "fixes": [{"wrong": "voll"}],
    })

    assert result is not None and result.kind is CorrectionKind.REWRITE
    assert result.fixes == []
    assert result.corrected.startswith("Am Wochenende muss ich")
    assert result.tip.startswith("Muster:") and len(result.tip) == 200


@pytest.mark.parametrize(("said", "corrected", "fixes"), [
    pytest.param(  # the model itself calls the sentence badly built
        "Ich denke dass gut das ist für uns alle", "Ich denke, dass das für uns alle gut ist.",
        [_fix("gut das ist", "das gut ist", "clause_structure")], id="clause-structure"),
    pytest.param(  # four mistakes in nine words
        "Institut halten Goldstandard deutsche Kenntnisse und ist gut bekannt",
        "Das Institut hält den Goldstandard für Deutschkenntnisse und ist gut bekannt.",
        [_fix("Institut", "Das Institut"), _fix("halten", "hält"), _fix("Goldstandard", "den Goldstandard"),
         _fix("deutsche Kenntnisse", "Deutschkenntnisse")], id="dense"),
    pytest.param(  # most of it had to be replaced
        "Seit den ganzen letzten drei Tagen", "Ich habe seit drei Tagen nicht gearbeitet.",
        [_fix("Seit den ganzen letzten drei Tagen", "Ich habe seit drei Tagen nicht gearbeitet")], id="replaced"),
])
@pytest.mark.asyncio
async def test_marking_stops_when_the_sentence_is_no_longer_the_learners(monkeypatch, said, corrected, fixes):
    result = await _analysed(monkeypatch, said, {"verdict": "correct", "corrected": corrected, "fixes": fixes})

    assert result is not None and result.kind is CorrectionKind.REWRITE
    assert result.corrected == corrected  # no separate better version was sent
    assert result.fixes == []


@pytest.mark.asyncio
async def test_stutters_and_the_transcribers_spelling_are_not_mistakes(monkeypatch):
    stutter = {"verdict": "correct", "corrected": "Ich würde gern mehr üben.",
               "fixes": [_fix("Ich ich", "Ich", "other"), _fix("uben", "üben", "spelling")]}
    said = "Ich ich würde gern mehr uben"
    assert await _analysed(monkeypatch, said, stutter, spoken=True) is None

    typed = await _analysed(monkeypatch, said, stutter)  # typed: the spelling is the learner's
    assert typed is not None and [fix.wrong for fix in typed.fixes] == ["uben"]

    only_stutter = {"verdict": "better", "better": "Ich würde gern mehr üben."}
    assert await _analysed(monkeypatch, "Ich ich würde gern mehr üben", only_stutter) is None
    assert await _analysed(monkeypatch, said, {"verdict": "better", "better": ""}) is None


@pytest.mark.asyncio
async def test_the_check_knows_the_level_the_question_and_whether_it_was_spoken(monkeypatch):
    client, calls = _fake_client([{"verdict": "ok"}, {"verdict": "ok"}])
    monkeypatch.setattr(httpx, "AsyncClient", client)

    await analyze_learner_turn(
        "Seit drei Tagen schon", LEARNER_KEY, level="B2", spoken=True,
        said_before="Wie lange\nbist du krank?",
    )
    await analyze_learner_turn("Seit drei Tagen schon", LEARNER_KEY)

    spoken_system, spoken_user = (message["content"] for message in calls[0]["messages"])
    assert "telc German B2 exam" in spoken_system and "speech recognition" in spoken_system
    assert "Wie lange bist du krank?" in spoken_user
    typed_system, typed_user = (message["content"] for message in calls[1]["messages"])
    assert "telc German B1 exam" in typed_system and "typed by the learner" in typed_system
    assert typed_user == "Learner turn (data): Seit drei Tagen schon"


@pytest.mark.asyncio
async def test_the_live_check_passes_on_the_level_and_what_mira_said(monkeypatch):
    seen = {}

    async def fake_analyze(text, api_key=None, **options):
        seen.update(options)
        return None

    monkeypatch.setattr("app.services.live.pipecat.corrections.analyze_learner_turn", fake_analyze)

    class Context:
        def get_messages(self):
            return [
                {"role": "system", "content": "Du bist Mira."},
                {"role": "assistant", "content": "Wie lange bist du krank?"},
                {"role": "user", "content": "Seit drei Tagen schon"},
            ]

    async def send(event):
        raise AssertionError("nothing to show")

    relay = LearnerCorrectionRelay(session_id="s5", send_event=send, level="B2")
    relay.check("Seit drei Tagen schon", 1, said_before=last_reply(Context()))
    for _ in range(3):
        await asyncio.sleep(0)

    assert seen == {"level": "B2", "spoken": True, "said_before": "Wie lange bist du krank?"}
    assert last_reply(None) == ""


@pytest.mark.asyncio
async def test_a_better_version_is_kept_on_the_tafel_but_not_drilled(db_session):
    from sqlalchemy import select

    from app.models.flashcard import Flashcard
    from app.models.mira import MiraMistake, MiraWhiteboardItem
    from app.repositories.learners import get_or_create_learner
    from app.services.tafel.notebook import TAFEL_CARD_SOURCE, save_learner_correction

    user = await get_or_create_learner(db_session)
    await save_learner_correction(
        db_session, user_id=user.id, scenario_id="s",
        correction={"id": "learner-correction-s11-1", "kind": "rewrite", "original": "Ein Unterricht vor visuell",
                    "corrected": "Mein Unterricht findet online statt.", "fixes": [], "tip": ""},
    )

    card = await db_session.get(MiraWhiteboardItem, "learner-correction-s11-1")
    assert json.loads(card.data_json)["kind"] == "rewrite"
    assert (await db_session.scalars(select(MiraMistake))).all() == []
    assert (await db_session.scalars(select(Flashcard).where(Flashcard.source == TAFEL_CARD_SOURCE))).all() == []


def _correction_payload(**overrides) -> dict:
    payload = {
        "original": "Gestern ich gehen ins Kino",
        "corrected": "Gestern bin ich ins Kino gegangen",
        "fixes": [
            {
                "wrong": "ich gehen",
                "right": "bin ich gegangen",
                "category": "word_order",
                "explanation": "Nach 'Gestern' steht das Verb auf Position 2.",
                "rule_name": "Verbzweitstellung (V2)",
                "rule": "Im Hauptsatz steht das konjugierte Verb an Position 2.",
                "example": "Heute gehe ich ins Kino.",
            },
            {
                "wrong": "gehen",
                "right": "gegangen",
                "category": "verb_form",
                "explanation": "Für die Vergangenheit: Perfekt mit sein.",
            },
        ],
        "sentence_structure": "",
        "turn_id": 4,
        "id": "learner-correction-s9-4",
    }
    payload.update(overrides)
    return payload


@pytest.mark.asyncio
async def test_live_correction_reaches_notebook_and_review_cards(client, db_session):
    from sqlalchemy import select

    from app.models.flashcard import Flashcard
    from app.models.mira import MiraMistake, MiraWhiteboardItem
    from app.repositories.learners import get_or_create_learner
    from app.services.tafel.notebook import TAFEL_CARD_SOURCE, save_learner_correction

    user = await get_or_create_learner(db_session)
    await save_learner_correction(
        db_session, user_id=user.id, scenario_id="free_conversation", correction=_correction_payload()
    )

    assert await db_session.get(MiraWhiteboardItem, "learner-correction-s9-4")
    mistakes = (
        await db_session.scalars(
            select(MiraMistake)
            .where(MiraMistake.user_id == user.id)
            .order_by(MiraMistake.id)
        )
    ).all()
    assert [(m.category, m.original_text, m.corrected_text) for m in mistakes] == [
        ("word_order", "ich gehen", "bin ich gegangen"),
        ("verb_form", "gehen", "gegangen"),
    ]
    assert mistakes[0].reason_english.startswith("Verbzweitstellung (V2): ")
    assert mistakes[0].retry_prompt == "Heute gehe ich ins Kino."

    cards = (
        await db_session.scalars(
            select(Flashcard).where(Flashcard.source == TAFEL_CARD_SOURCE).order_by(Flashcard.id)
        )
    ).all()
    assert [(c.word, c.definition) for c in cards] == [
        ("ich gehen", "bin ich gegangen"),
        ("gehen", "gegangen"),
    ]
    assert cards[0].translation == "Gestern ich gehen ins Kino"
    assert "📘 Verbzweitstellung (V2) – Im Hauptsatz" in cards[0].example_sentence
    assert "✓ Heute gehe ich ins Kino." in cards[0].example_sentence

    due = (await client.get("/api/mira/srs/due")).json()
    tafel_cards = [c for c in due["cards"] if c["source"] == TAFEL_CARD_SOURCE]
    assert {c["word"] for c in tafel_cards} == {"ich gehen", "gehen"}
    assert tafel_cards[0]["context"] == "Gestern ich gehen ins Kino"
    assert due["mistakes"][0]["original"] in {"ich gehen", "gehen"}


@pytest.mark.asyncio
async def test_returning_live_mistake_reopens_it_instead_of_duplicating(db_session):
    from datetime import date, timedelta

    from sqlalchemy import func, select

    from app.models.flashcard import Flashcard
    from app.models.mira import MiraMistake
    from app.repositories.learners import get_or_create_learner
    from app.services.tafel.notebook import TAFEL_CARD_SOURCE, save_learner_correction

    user = await get_or_create_learner(db_session)
    await save_learner_correction(
        db_session, user_id=user.id, scenario_id="s", correction=_correction_payload()
    )
    for mistake in await db_session.scalars(select(MiraMistake)):
        mistake.mastered = True
    for card in await db_session.scalars(select(Flashcard).where(Flashcard.source == TAFEL_CARD_SOURCE)):
        card.repetitions, card.interval = 3, 15
        card.next_review = date.today() + timedelta(days=15)
    await db_session.commit()

    # Same mistake in a later call, with different casing/punctuation.
    await save_learner_correction(
        db_session,
        user_id=user.id,
        scenario_id="s",
        correction=_correction_payload(
            id="learner-correction-s10-2", original="Gestern Ich Gehen ins Kino!",
            fixes=[{**_correction_payload()["fixes"][1], "wrong": "Gehen"}],
        ),
    )

    assert await db_session.scalar(select(func.count(MiraMistake.id))) == 2
    verb_mistake = await db_session.scalar(select(MiraMistake).where(MiraMistake.category == "verb_form"))
    assert verb_mistake.mastered is False
    cards = {
        c.word: c
        for c in await db_session.scalars(select(Flashcard).where(Flashcard.source == TAFEL_CARD_SOURCE))
    }
    assert len(cards) == 2
    assert (cards["gehen"].repetitions, cards["gehen"].interval) == (0, 0)
    assert cards["gehen"].next_review == date.today()
    assert cards["ich gehen"].next_review > date.today()  # not part of the new correction


@pytest.mark.asyncio
async def test_correction_is_saved_after_the_call_has_ended(monkeypatch):
    correction = LiveCorrection(
        original="Ich gehen ins Kino",
        corrected="Ich gehe ins Kino",
        fixes=[{"wrong": "gehen", "right": "gehe", "category": "verb_form", "explanation": "ich gehe"}],
    )
    analysis_may_finish = asyncio.Event()

    async def slow_analyze(text, api_key=None, **options):
        await analysis_may_finish.wait()
        return correction

    monkeypatch.setattr("app.services.live.pipecat.corrections.analyze_learner_turn", slow_analyze)
    sent, saved = [], []

    async def closed_socket(event):
        sent.append(event)
        raise RuntimeError("socket closed")

    relay = LearnerCorrectionRelay(session_id="s3", send_event=closed_socket, on_correction=saved.append)
    relay.check("Ich gehen ins Kino", 5)
    relay.close()  # learner hung up while the sentence was still being checked
    relay.check("Noch ein Satz danach", 6)
    analysis_may_finish.set()
    for _ in range(5):
        await asyncio.sleep(0)

    assert sent == []  # nothing is sent to a finished call
    assert [item["id"] for item in saved] == ["learner-correction-s3-5"]

    # A socket that fails while the call is still open does not lose the correction either.
    open_relay = LearnerCorrectionRelay(session_id="s4", send_event=closed_socket, on_correction=saved.append)
    open_relay.check("Ich gehen ins Kino", 1)
    for _ in range(5):
        await asyncio.sleep(0)
    assert saved[-1]["id"] == "learner-correction-s4-1"


@pytest.mark.asyncio
async def test_a_tafel_mistake_is_mastered_after_three_correct_reviews(client, db_session):
    from sqlalchemy import select

    from app.models.flashcard import Flashcard
    from app.models.mira import MiraMistake
    from app.repositories.learners import get_or_create_learner
    from app.services.tafel.notebook import TAFEL_CARD_SOURCE, save_learner_correction

    user = await get_or_create_learner(db_session)
    await save_learner_correction(
        db_session, user_id=user.id, scenario_id="s", correction=_correction_payload()
    )
    card = (await db_session.scalars(
        select(Flashcard).where(Flashcard.source == TAFEL_CARD_SOURCE, Flashcard.word == "gehen")
    )).one()

    results = [
        (await client.post("/api/mira/srs/review", json={"card_id": card.id, "quality": 4})).json()
        for _ in range(3)
    ]
    assert [r["mastery_progress"] for r in results] == [1, 2, 3]
    assert [r["mistake_mastered"] for r in results] == [False, False, True]

    due = (await client.get("/api/mira/srs/due")).json()
    assert [m["original"] for m in due["mistakes"]] == ["ich gehen"]  # "gehen" left the list
    assert due["mistakes"][0]["review_progress"] == 0
    assert due["mastered_count"] == 1

    # Forgetting the card again reopens the mistake.
    await client.post("/api/mira/srs/review", json={"card_id": card.id, "quality": 1})
    mistake = (await db_session.scalars(
        select(MiraMistake).where(MiraMistake.original_text == "gehen")
    )).one()
    await db_session.refresh(mistake)
    assert mistake.mastered is False


@pytest.mark.asyncio
async def test_a_model_that_cannot_switch_off_reasoning_is_asked_once_more(monkeypatch):
    """openrouter/auto may pick a reasoning-only model: retry with minimal reasoning instead of failing."""
    from app.services.llm.openrouter import complete_json

    payloads = []

    async def fake_post(self, url, **kwargs):
        payloads.append(kwargs["json"])
        request = httpx.Request("POST", url)
        if len(payloads) == 1:
            return httpx.Response(400, request=request, json={"error": {"message": "Reasoning is mandatory for this endpoint and cannot be disabled."}})
        return httpx.Response(200, request=request, json={"choices": [{"message": {"content": "{}"}}]})

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    async with httpx.AsyncClient() as client:
        assert await complete_json(client, model="openrouter/auto", messages=[], api_key=LEARNER_KEY, max_tokens=300) == "{}"
    assert payloads[0]["reasoning"] == {"enabled": False}
    assert payloads[1]["reasoning"] == {"effort": "low", "exclude": True}
    assert payloads[1]["max_tokens"] == 1500
