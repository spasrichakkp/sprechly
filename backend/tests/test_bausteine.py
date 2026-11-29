"""Bausteine: the brick content, mastery and reviews, voice matching and the voice-tutor loop."""

import asyncio
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from sqlalchemy import select

from app.content.bausteine import CHUNKS, SETS
from app.core.config import settings
from app.models.bausteine import BrickProgress, BrickSpokenUse
from app.models.user import User
from app.repositories import bausteine as bricks_repo
from app.repositories.learners import get_or_create_learner
from app.schemas.bausteine import Mastery
from app.schemas.live import LiveStart
from app.services.bausteine.matching import find_use
from app.services.bausteine.progress import derive_mastery, goal_ids
from app.services.bausteine.voice import BrickGoalRelay, brick_relay, goal_instructions, known_goals
from app.services.live.call_setup import prepare_pipecat_call

FAMILIES = {"verb", "nomen", "konnektor", "angabe", "redemittel"}
CASES = {"N", "A", "D", "G", "S"}


def _said(chunk_id: str, text: str):
    return find_use(text, CHUNKS[chunk_id]["spoken"])


# ── Content ───────────────────────────────────────────────────────────────


def test_sets_follow_the_design_systems_rules():
    assert len(CHUNKS) == sum(len(brick_set["chunks"]) for brick_set in SETS), "chunk ids are unique"
    sentence_ids = [item["id"] for brick_set in SETS for item in brick_set["sentences"]]
    assert len(sentence_ids) == len(set(sentence_ids))
    for brick_set in SETS:
        assert brick_set["level"] in {"B1", "B2"}
        assert 12 <= len(brick_set["chunks"]) <= 25, brick_set["id"]
        for chunk in brick_set["chunks"]:
            assert chunk["family"] in FAMILIES, chunk["id"]
            assert set(chunk["needs"]) <= CASES, chunk["id"]
            assert "[[" in chunk["example"] and "]]" in chunk["example"], chunk["id"]
            assert chunk["verified_by"] is None, "nothing claims a dictionary check that did not happen"
            if chunk["family"] == "nomen":
                assert chunk["fills"] and chunk["forms"][chunk["fills"]] == chunk["text"], chunk["id"]
            if chunk["partner"]:
                assert chunk["needs"][0] in "ADG", chunk["id"]
            if chunk["clause"]:
                assert chunk["order"] or "S" in chunk["needs"], chunk["id"]


def test_baseplate_sentences_belong_to_their_set_and_have_a_valid_vorfeld():
    for brick_set in SETS:
        chunk_ids = {chunk["id"] for chunk in brick_set["chunks"]}
        for item in brick_set["sentences"]:
            assert item["chunk_id"] in chunk_ids, item["id"]
            assert item["middle"], item["id"]
            if item["kind"] == "main":
                assert item["middle"][item["opens"]]["can_open"], item["id"]
            else:
                assert item["opens"] is None, item["id"]


def test_every_example_and_sentence_is_recognised_when_said():
    for brick_set in SETS:
        for chunk in brick_set["chunks"]:
            sentence = chunk["example"].replace("[[", "").replace("]]", "")
            use = _said(chunk["id"], sentence)
            assert use is not None and use.misfit is None, (chunk["id"], sentence, use)
        for item in brick_set["sentences"]:
            use = _said(item["chunk_id"], item["sentence"].removeprefix("…, "))
            assert use is not None and use.misfit is None, (item["id"], use)


# ── Voice matching ────────────────────────────────────────────────────────


@pytest.mark.parametrize("text", [
    "Morgen nehmen wir an der Diskussion teil.",
    "Ich habe an dem Kurs teilgenommen.",
    "Es ist schön, an einem Kurs teilzunehmen.",
    "Weil ich am Kurs teilnehme.",
    "Daran nehme ich gern teil.",
    "Ich nehme an Deutschkursen teil.",
])
def test_a_chunk_is_found_in_every_form_it_takes(text):
    use = _said("teilnehmen-an", text)
    assert use is not None and use.misfit is None


@pytest.mark.parametrize(("chunk_id", "text", "produced", "phrase"), [
    ("teilnehmen-an", "Wir nehmen an die Diskussion teil.", "A", "an die Diskussion"),
    ("rechnen-mit", "Wir rechnen mit die Kosten.", "A", "mit die Kosten"),
    ("warten-auf", "Ich warte auf der Bus.", "D", "auf der Bus"),
    ("traeumen-von", "Ich träume von ein neues Haus.", "A", "von ein neues Haus"),
    ("sich-freuen-auf", "Ich freue mich auf der Party.", "D", "auf der Party"),
])
def test_a_wrong_case_after_the_preposition_is_a_misfit(chunk_id, text, produced, phrase):
    use = _said(chunk_id, text)
    assert use is not None
    assert (use.misfit, use.phrase) == (produced, phrase)


@pytest.mark.parametrize(("chunk_id", "text"), [
    ("teilnehmen-an", "Wir nehmen an den Kursen teil."),  # dative plural
    ("warten-auf", "Ich warte auf Peter."),  # no article: nothing to judge
    ("warten-auf", "Ich warte an der Haltestelle auf den Bus."),  # the other preposition is free
    ("warten-auf", "Ich warte auf dem Bahnsteig auf den Zug."),  # one place fits
    ("trotz", "Trotz dem Regen gehen wir raus."),  # accepted colloquial dative
    # -m and -n cannot be told apart in speech, so neither direction is corrected.
    ("warten-auf", "Ich warte auf dem Bus."),
    ("teilnehmen-an", "Wir nehmen an den Test teil."),
    ("sich-freuen-auf", "Ich freue mich auf einem Ausflug."),
])
def test_a_sentence_that_can_be_right_is_never_corrected(chunk_id, text):
    use = _said(chunk_id, text)
    assert use is not None and use.misfit is None


@pytest.mark.parametrize(("chunk_id", "text"), [
    ("teilnehmen-an", "Ich nehme den Bus."),  # the verb without prefix
    ("teilnehmen-an", "Ich nehme teil."),  # the preposition is part of the chunk
    ("sorgen-machen-um", "Er macht Sorgen um die Zukunft."),  # reflexive missing
    ("entscheidung-treffen", "Ich treffe einen Freund."),
    ("obwohl", "Obwohl."),  # a lone word is not use
    ("warten-auf", "Ich warte. Der Hund sitzt auf dem Sofa."),  # across sentences
])
def test_incomplete_use_does_not_count(chunk_id, text):
    assert _said(chunk_id, text) is None


def test_two_part_connectors_may_span_sentences():
    assert _said("einerseits-andererseits", "Einerseits ist es schön. Andererseits ist es teuer.")


# ── Mastery and reviews ───────────────────────────────────────────────────


def _progress(reviews: int, interval: int) -> BrickProgress:
    return BrickProgress(reviews=reviews, interval=interval, next_review=date.today())


def test_mastery_is_derived_from_schedule_and_unprompted_speech():
    assert derive_mastery(None, 9, 9) == Mastery.NEW
    assert derive_mastery(_progress(2, 6), 9, 9) == Mastery.LEARNING
    assert derive_mastery(_progress(3, 7), 2, 2) == Mastery.KNOWN
    assert derive_mastery(_progress(3, 15), 3, 1) == Mastery.KNOWN, "one session is not enough"
    assert derive_mastery(_progress(3, 15), 3, 2) == Mastery.AUTOMATIC
    assert derive_mastery(_progress(8, 40), 0, 0) == Mastery.KNOWN, "reviews alone never make it automatic"


def test_goals_start_with_due_bricks_and_skip_automatic_ones():
    from app.schemas.bausteine import BrickState

    states = {
        "new": BrickState(),
        "auto": BrickState(mastery=Mastery.AUTOMATIC),
        "known": BrickState(mastery=Mastery.KNOWN, due=date.today() + timedelta(days=9)),
        "due": BrickState(mastery=Mastery.LEARNING, due=date.today(), is_due=True),
        "learning": BrickState(mastery=Mastery.LEARNING, due=date.today() + timedelta(days=1)),
        "new2": BrickState(),
    }
    assert goal_ids(states) == ["due", "known", "learning", "new", "new2"]


async def _state(client, chunk_id: str) -> dict:
    body = (await client.get("/api/mira/bausteine")).json()
    return next(c for s in body["sets"] for c in s["chunks"] if c["id"] == chunk_id)["state"]


async def _make_due(db_session, chunk_id: str) -> None:
    row = await db_session.scalar(select(BrickProgress).where(BrickProgress.chunk_id == chunk_id))
    row.next_review = date.today()
    await db_session.commit()


async def _review(client, chunk_id: str, outcome: str) -> dict:
    response = await client.post("/api/mira/bausteine/review", json={"chunk_id": chunk_id, "outcome": outcome})
    assert response.status_code == 200, response.text
    return response.json()


async def test_the_sets_follow_the_training_level(client):
    b1 = (await client.get("/api/mira/bausteine")).json()
    assert b1["level"] == "B1"
    assert [s["id"] for s in b1["sets"]] == ["b1-planen", "b1-alltag"]
    chunk = b1["sets"][0]["chunks"][0]
    assert chunk["register"] == "neutral" and chunk["state"]["mastery"] == "new"
    assert len(b1["sets"][0]["goals"]) == b1["goal_limit"] == 5
    await client.post("/api/mira/character", json={"exam_level": "B2"})
    b2 = (await client.get("/api/mira/bausteine")).json()
    assert [s["id"] for s in b2["sets"]] == ["b2-meinung", "b2-loesungen"]


async def test_a_brick_fills_in_only_over_several_days(client, db_session):
    first = await _review(client, "warten-auf", "correct")
    assert (first["mastery"], first["reviews"], first["is_due"]) == ("learning", 1, False)
    # Again at once: free practice, nothing moves.
    again = await _review(client, "warten-auf", "correct")
    assert (again["reviews"], again["due"]) == (1, first["due"])

    await _make_due(db_session, "warten-auf")
    second = await _review(client, "warten-auf", "correct")
    assert (second["mastery"], second["due"]) == ("learning", str(date.today() + timedelta(days=6)))
    await _make_due(db_session, "warten-auf")
    third = await _review(client, "warten-auf", "correct")
    assert (third["mastery"], third["due"]) == ("known", str(date.today() + timedelta(days=15)))


async def test_a_wrong_answer_is_a_lapse_even_before_the_brick_is_due(client, db_session):
    for _ in range(3):
        await _review(client, "warten-auf", "correct")
        await _make_due(db_session, "warten-auf")
    assert (await _state(client, "warten-auf"))["mastery"] == "known"
    row = await db_session.scalar(select(BrickProgress))
    row.next_review = date.today() + timedelta(days=10)
    await db_session.commit()

    lapsed = await _review(client, "warten-auf", "wrong")
    assert lapsed["mastery"] == "learning"
    assert lapsed["due"] == str(date.today() + timedelta(days=1))
    assert (await db_session.scalar(select(BrickProgress))).lapses == 1


async def test_unknown_bricks_and_outcomes_are_refused(client):
    missing = await client.post("/api/mira/bausteine/review", json={"chunk_id": "nope", "outcome": "correct"})
    assert missing.status_code == 404
    bad = await client.post("/api/mira/bausteine/review", json={"chunk_id": "weil", "outcome": "great"})
    assert bad.status_code == 422


async def test_bricks_need_a_login_and_stay_with_their_learner(anon_client, db_session):
    assert (await anon_client.get("/api/mira/bausteine")).status_code == 401
    other = User(email="other@example.com", username="other", display_name="Other", native_language="en",
                 hashed_password="x")
    db_session.add(other)
    await db_session.commit()
    bricks_repo.add_progress(db_session, BrickProgress(
        user_id=other.id, chunk_id="weil", reviews=1, lapses=0, repetitions=1, interval=1,
        ease_factor=2.5, next_review=date.today(),
    ))
    await db_session.commit()
    me = await get_or_create_learner(db_session)
    assert await bricks_repo.progress_rows(db_session, me.id) == []


async def test_export_contains_bricks_and_reset_clears_them(client, db_session):
    await _review(client, "weil", "helped")
    learner = await get_or_create_learner(db_session)
    bricks_repo.add_spoken_use(db_session, BrickSpokenUse(
        user_id=learner.id, chunk_id="weil", conversation_id=7, turn_id=1,
    ))
    await db_session.commit()
    exported = (await client.get("/api/mira/export")).json()
    assert [row["chunk_id"] for row in exported["bausteine"]] == ["weil"]
    assert exported["bausteine_spoken"][0]["conversation_id"] == 7

    assert (await client.post("/api/mira/reset")).status_code == 200
    assert await bricks_repo.progress_rows(db_session, learner.id) == []
    assert await bricks_repo.spoken_counts(db_session, learner.id) == {}


# ── The voice-tutor loop ──────────────────────────────────────────────────


class _Call:
    def __init__(self, goals, history=(), fail: bool = False) -> None:
        self.saved: list[tuple[str, int]] = []
        self.sent: list[dict] = []
        self.fail = fail
        self.relay = BrickGoalRelay(goals, self._save, session_id="test", history=history)

    async def _save(self, chunk_id: str, turn_id: int) -> None:
        if self.fail:
            raise RuntimeError("database is locked")
        self.saved.append((chunk_id, turn_id))

    async def _send(self, event: dict) -> None:
        self.sent.append(event)

    async def learner(self, text: str, turn_id: int = 1) -> None:
        self.relay.heard(text, turn_id, self._send)
        await asyncio.sleep(0)
        await asyncio.sleep(0)


async def test_a_use_counts_only_when_the_learner_said_it_first():
    call = _Call(("warten-auf", "weil"))
    call.relay.mira_said("Worauf wartest du? Ich warte auf den Sommer.")
    await call.learner("Ich warte auf den Bus.")
    assert call.saved == []
    assert call.sent == [{"chunk_id": "warten-auf", "turn_id": 1, "type": "brick_prompted"}]

    await call.learner("Ich bleibe hier, weil es regnet.", 2)
    call.relay.mira_said("Ach so, weil es regnet!")  # after the learner: no longer a prompt
    await call.learner("Und weil ich müde bin.", 3)
    assert call.saved == [("weil", 2), ("weil", 3)]
    assert [event["type"] for event in call.sent[1:]] == ["brick_hit", "brick_hit"]


async def test_a_misfit_is_shown_and_earns_nothing():
    call = _Call(("warten-auf",))
    await call.learner("Ich warte auf der Bus.")
    assert call.saved == []
    assert call.sent == [{"chunk_id": "warten-auf", "turn_id": 1, "type": "brick_misfit",
                          "produced": "D", "phrase": "auf der Bus"}]


async def test_unsaved_credit_is_never_shown():
    call = _Call(("warten-auf",), fail=True)
    await call.learner("Ich warte auf den Bus.")
    assert call.sent == []


async def test_a_reconnected_call_remembers_who_spoke_first():
    history = [
        {"role": "user", "content": "Ich warte auf den Bus."},
        {"role": "assistant", "content": "Du wartest auf den Bus? Ich komme, weil ich Zeit habe."},
    ]
    call = _Call(("warten-auf", "weil"), history=history)
    await call.learner("Ich warte auf den Zug.")
    await call.learner("Ich gehe, weil ich muss.", 2)
    assert [event["type"] for event in call.sent] == ["brick_hit", "brick_prompted"]


async def test_miras_transcript_is_still_saved_while_it_is_heard():
    call = _Call(("weil",))
    saved: list[tuple[str, str]] = []

    async def save(role: str, content: str) -> None:
        saved.append((role, content))

    await call.relay.listening(save)("assistant", "Weil heute Sonntag ist?")
    await call.learner("Ja, weil ich frei habe.")
    assert saved == [("assistant", "Weil heute Sonntag ist?")]
    assert call.sent[0]["type"] == "brick_prompted"


async def test_the_same_turn_is_credited_once(client, db_session, test_engine, monkeypatch):
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from app.services.bausteine import voice

    learner = await get_or_create_learner(db_session)
    await db_session.commit()
    monkeypatch.setattr(voice, "AsyncSessionLocal", async_sessionmaker(test_engine, expire_on_commit=False))
    relay = brick_relay(learner.id, 3, ("warten-auf",), session_id="s")
    sent: list[dict] = []

    async def send(event: dict) -> None:
        sent.append(event)

    for _ in range(2):
        relay.heard("Ich warte auf den Bus.", 4, send)
        await asyncio.gather(*voice._pending)
    assert await bricks_repo.spoken_counts(db_session, learner.id) == {"warten-auf": (1, 1)}


def test_a_call_without_goals_or_thread_has_no_relay():
    assert brick_relay(1, 3, (), session_id="s") is None
    assert brick_relay(1, None, ("weil",), session_id="s") is None


async def test_a_brick_call_gives_mira_hidden_goals(db_session, learner_openrouter_key):
    learner = await get_or_create_learner(db_session)
    start = LiveStart(brick_goals=["teilnehmen-an", "no-such-brick", "teilnehmen-an", "weil"])
    setup = await prepare_pipecat_call(db_session, learner.id, start)
    assert setup.brick_goals == ("teilnehmen-an", "weil")
    assert "teilnehmen an (+ Dativ): to take part in" in setup.instructions
    assert "NEVER say one of these expressions" in setup.instructions

    plain = await prepare_pipecat_call(db_session, learner.id, LiveStart())
    assert plain.brick_goals == () and "HIDDEN SPEAKING GOALS" not in plain.instructions

    exam = LiveStart(brick_goals=["weil"], exam_mode="partner", exam_teil=1)
    assert (await prepare_pipecat_call(db_session, learner.id, exam)).brick_goals == ()


def test_a_call_takes_at_most_five_goals():
    with pytest.raises(ValueError):
        LiveStart(brick_goals=["weil"] * 6)
    assert known_goals(["weil", "x"]) == ("weil",)
    assert "weil: because" in goal_instructions(("weil",))


async def test_a_livekit_brick_call_gets_the_relay(client, monkeypatch, learner_openrouter_key):
    client.base_url = "http://localhost"
    for name, value in (("LIVEKIT_URL", "wss://test.livekit.cloud"), ("LIVEKIT_API_KEY", "devkey"),
                        ("LIVEKIT_API_SECRET", "secret123456789012345678901234567890"),
                        ("DEEPGRAM_API_KEY", "test-deepgram-key")):
        monkeypatch.setattr(settings, name, value)
    with patch("app.api.routes.live_livekit.start_livekit_session") as start_session:
        response = await client.post("/api/mira/live/livekit/token", json={"brick_goals": ["weil"]})
    assert response.status_code == 200, response.text
    options = start_session.call_args.args[1]
    assert options["brick_goals"].goals == ("weil",)
    assert "HIDDEN SPEAKING GOALS" in options["instructions"]


async def test_only_certain_spoken_turns_reach_the_bricks():
    from app.services.live.pipecat.session import PipecatCall, PipecatCallOptions
    from app.services.live.pipecat.stt import UNSURE_END, UNSURE_START

    class Socket:
        client_state = application_state = None

        async def send_json(self, _event: dict) -> None:
            pass

    heard: list[str] = []
    bricks = SimpleNamespace(heard=lambda text, _turn, _send: heard.append(text))
    options = PipecatCallOptions(
        instructions="Sei Mira.", scenario_id="free_conversation", user_id="learner", sample_rate=16000,
        pace="patient", exam_mode=None, exam_teil=None, exam_topic=None, exam_level="B1",
        learner_name="Sahil", exam_stage=None, exam_stage_elapsed=0.0, exam_step=0, who_starts="user",
        resume_session=False, conversation_history=None, initial_turn_id=0,
        tts_voice="de-DE-KatjaNeural", tts_rate="+0%", tts_volume="+0%", tts_pitch="+0Hz",
    )
    call = PipecatCall(Socket(), "bricks", options, None, None, None, bricks)
    call.learner_corrections.check = lambda *args, **kwargs: None
    await call._report_learner_turn("Ich warte auf den Bus.")
    await call._report_learner_turn(f"Ich warte {UNSURE_START}auf dem{UNSURE_END} Bus.")
    call._typed_learner_text("Ich warte auf den Zug.", 3)
    assert heard == ["Ich warte auf den Bus."], "typed and uncertain turns are not speech evidence"
