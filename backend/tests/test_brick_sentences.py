"""Bausteine sentences: plates from a model's reply, proofread swaps, and the three ways a
sentence arrives (typed, generated, collected from the Tafel). The model is faked."""

import json
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.clock import utc_now
from app.models.bausteine import BrickSentence
from app.models.user import User
from app.repositories import whiteboard as whiteboard_repo
from app.repositories.learners import get_or_create_learner
from app.schemas.brick_sentences import ReplySentence
from app.services.bausteine import writer
from app.services.bausteine.plates import (
    SplitProblem,
    broken_sentence,
    build_plates,
    sentence_with,
    well_punctuated,
)


def b(text, family="angabe", **labels):
    return {"text": text, "family": family, **labels}


def alts(*texts):
    return [{"text": text, "gloss": f"meaning of {text}"} for text in texts]


def reply(sentence, *bricks, gloss="gloss"):
    return {"sentence": sentence, "gloss": gloss, "bricks": list(bricks)}


COURSE = "Ich nehme an dem Kurs teil, weil ich mein Deutsch verbessern möchte."
COURSE_REPLY = reply(
    COURSE,
    b("Ich", "nomen", starts="main", fills="N", alternatives=alts("Wir")),
    b("nehme", "verb", verb="finite"),
    b("an", "verb", needs="D", alternatives=alts("in")),
    b("dem Kurs", "nomen", fills="D", alternatives=alts("dem Seminar", "die Sitzung", "dem Kurs", "dem Workshop")),
    b("teil", "verb", verb="end"),
    b("weil", "konnektor", starts="sub", alternatives=alts("da", "denn", "obwohl")),
    b("ich", "nomen", fills="N"),
    b("mein Deutsch", "nomen", fills="A", alternatives=alts("mein Englisch")),
    b("verbessern", "verb"),
    b("möchte", "verb", verb="finite"),
)
HOME = "Heute bleibe ich zu Hause."
HOME_REPLY = reply(
    HOME,
    b("Heute", starts="main", alternatives=alts("Morgen", "Jetzt")),
    b("bleibe", "verb", verb="finite"),
    b("ich", "nomen", fills="N"),
    b("zu", needs="D"),
    b("Hause", "nomen", fills="D"),
)


def plates_of(data):
    return build_plates(data["sentence"], ReplySentence.model_validate(data))


def cells(plates, clause=0):
    return {name: [plates.bricks[i].text for i in indexes]
            for name, indexes in plates.clauses[clause].fields.items() if indexes}


def brick(plates, text):
    return next(item for item in plates.bricks if item.text == text)


# ── Plates ────────────────────────────────────────────────────────────────


def test_the_fields_follow_from_where_the_verbs_stand():
    plates = plates_of(COURSE_REPLY)
    assert [clause.kind for clause in plates.clauses] == ["main", "sub"]
    assert cells(plates, 0) == {"vf": ["Ich"], "lk": ["nehme"], "mf": ["an", "dem Kurs"], "rk": ["teil"]}
    assert cells(plates, 1) == {"lk": ["weil"], "mf": ["ich", "mein Deutsch"], "rk": ["verbessern", "möchte"]}
    assert brick(plates, "teil").tail == "," and brick(plates, "möchte").tail == "."


@pytest.mark.parametrize("opener", ["wenn", "weil"])
def test_a_conjunction_before_a_nebensatz_takes_its_position_zero(opener):
    plates = plates_of(reply(
        f"Aber {opener} es regnet, bleiben wir hier.",
        b("Aber", "konnektor", starts="main"),
        b(opener, "konnektor", starts="sub" if opener == "wenn" else ""),
        b("es", "nomen"), b("regnet", "verb", verb="finite"),
        b("bleiben", "verb", starts="main", verb="finite"), b("wir", "nomen"), b("hier"),
    ))
    assert [clause.kind for clause in plates.clauses] == ["sub", "main"]
    assert cells(plates) == {"p0": ["Aber"], "lk": [opener], "mf": ["es"], "rk": ["regnet"]}


def test_a_clause_without_its_verb_is_refused():
    with pytest.raises(SplitProblem):
        plates_of(reply("Heute und morgen.", b("Heute", starts="main"), b("und", "konnektor"), b("morgen")))


def test_coordinating_connector_question_and_leading_nebensatz():
    first = plates_of(reply(
        "Aber kommst du morgen?",
        b("Aber", "konnektor", starts="question"), b("kommst", "verb", verb="finite"),
        b("du", "nomen"), b("morgen"),
    ))
    assert first.clauses[0].kind == "question"
    assert cells(first) == {"p0": ["Aber"], "lk": ["kommst"], "mf": ["du", "morgen"]}
    assert first.bricks[0].order == "zero"
    second = plates_of(reply(
        "Weil es regnet, bleiben wir hier.",
        b("Weil", "konnektor"), b("es", "nomen"), b("regnet", "verb", verb="finite"),
        b("bleiben", "verb", starts="main", verb="finite"), b("wir", "nomen"), b("hier"),
    ))
    assert [(clause.kind, clause.leads) for clause in second.clauses] == [("sub", False), ("main", True)]


@pytest.mark.parametrize("connector", ["dass", "damit"])
def test_a_clause_start_marked_one_brick_late_moves_to_its_connector(connector):
    plates = plates_of(reply(
        f"Ich komme früh, {connector} wir anfangen.",
        b("Ich", "nomen", starts="main"), b("komme", "verb", verb="finite"), b("früh"),
        b(connector, "konnektor"), b("wir", "nomen", starts="sub"), b("anfangen", "verb", verb="finite"),
    ))
    assert [clause.kind for clause in plates.clauses] == ["main", "sub"]
    assert cells(plates, 1) == {"lk": [connector], "mf": ["wir"], "rk": ["anfangen"]}


def test_damit_meaning_with_that_stays_in_its_main_clause():
    plates = plates_of(reply(
        "Damit löst du das.",
        b("Damit", starts="main"), b("löst", "verb", verb="finite"), b("du", "nomen"), b("das", "nomen"),
    ))
    assert [clause.kind for clause in plates.clauses] == ["main"]


def test_infinitive_with_zu_closes_its_clause():
    plates = plates_of(reply(
        "Ich lerne viel, um mein Deutsch zu verbessern.",
        b("Ich", "nomen", starts="main"), b("lerne", "verb", verb="finite"), b("viel"),
        b("um", "konnektor", starts="sub"), b("mein Deutsch", "nomen", fills="A"), b("zu"),
        b("verbessern", "verb", verb="end"),
    ))
    assert cells(plates, 1) == {"lk": ["um"], "mf": ["mein Deutsch"], "rk": ["zu", "verbessern"]}


def test_a_merged_preposition_is_split_and_coupled():
    plates = plates_of(reply(
        "Wir sprechen über den Plan auf jeden Fall.",
        b("Wir", "nomen", starts="main"), b("sprechen", "verb", verb="finite"),
        b("über den Plan", "angabe", fills="A", alternatives=alts("über die Miete", "von dem Chef")),
        b("auf jeden Fall"),
    ))
    assert [item.text for item in plates.bricks] == ["Wir", "sprechen", "über", "den Plan", "auf jeden Fall"]
    assert brick(plates, "über").needs == ["A"] and brick(plates, "den Plan").fills == "A"
    assert [option.text for option in brick(plates, "den Plan").options] == ["die Miete"]


def test_a_contraction_carries_its_case_to_the_noun():
    plates = plates_of(reply(
        "Wir gehen im Park zum See.",
        b("Wir", "nomen", starts="main"), b("gehen", "verb", verb="finite"),
        b("im", alternatives=alts("am")), b("Park", "nomen"), b("zum"), b("See", "nomen", fills="A"),
    ))
    assert [brick(plates, word).needs for word in ("im", "zum")] == [["D"], ["D"]]
    assert [brick(plates, word).fills for word in ("Park", "See")] == ["D", "D"]
    assert brick(plates, "im").options == []


def test_an_unsettled_case_gets_no_coupling():
    plates = plates_of(reply(
        "Wir warten auf den Plan.",
        b("Wir", "nomen", starts="main"), b("warten", "verb", verb="finite"), b("auf"), b("den Plan", "nomen"),
    ))
    # "den" can be Akkusativ or Dativ and nothing else says which.
    assert brick(plates, "auf").needs == [] and brick(plates, "den Plan").fills is None


def test_an_article_sent_apart_joins_its_noun_but_a_pronoun_does_not():
    plates = plates_of(reply(
        "Ich gebe ihm Geld für das Auto.",
        b("Ich", "nomen", starts="main"), b("gebe", "verb", verb="finite"), b("ihm", "nomen", fills="D"),
        b("Geld", "nomen", fills="A"), b("für"), b("das", "nomen", fills="A"),
        b("Auto", "nomen", alternatives=alts("Fahrrad", "den Urlaub")),
    ))
    assert [item.text for item in plates.bricks] == ["Ich", "gebe", "ihm", "Geld", "für", "das Auto"]
    assert brick(plates, "das Auto").fills == "A"
    # A swap without an article cannot take the place of a whole noun phrase.
    assert [option.text for option in brick(plates, "das Auto").options] == ["den Urlaub"]


def test_german_decides_cases_and_verb_order_where_it_can():
    plates = plates_of(reply(
        "Das ist für den Kurs gut, deshalb komme ich.",
        b("Das", "nomen", starts="main"), b("ist", "verb", verb="finite"), b("für", needs="D"),
        b("den Kurs", "nomen", fills="D"), b("gut", "nomen"),
        b("deshalb", "angabe", starts="main"), b("komme", "verb", verb="finite"), b("ich", "nomen"),
    ))
    assert brick(plates, "für").needs == ["A"] and brick(plates, "den Kurs").fills == "A"
    assert brick(plates, "gut").family == "angabe"
    assert (brick(plates, "deshalb").family, brick(plates, "deshalb").order) == ("konnektor", "invert")


def test_swaps_the_rules_exclude_never_reach_the_proofreader():
    plates = plates_of(COURSE_REPLY)
    assert brick(plates, "Ich").options == [], "the verb agrees with a subject pronoun"
    assert brick(plates, "an").options == []
    # "die Sitzung" cannot be Dativ; the original is no swap.
    assert [option.text for option in brick(plates, "dem Kurs").options] == ["dem Seminar", "dem Workshop"]
    # "denn" leaves the verb in place, so it cannot replace "weil".
    assert [option.text for option in brick(plates, "weil").options] == ["da", "obwohl"]


def test_bricks_must_be_exactly_the_sentences_words():
    with pytest.raises(SplitProblem):
        plates_of(reply(HOME, *HOME_REPLY["bricks"][:-1]))
    with pytest.raises(SplitProblem):
        plates_of(reply(HOME, *HOME_REPLY["bricks"], b("morgen")))


def test_a_swap_keeps_punctuation_and_capitalises_the_first_word():
    plates = plates_of(HOME_REPLY)
    assert sentence_with(plates, 0, "am Abend") == "Am Abend bleibe ich zu Hause."
    assert broken_sentence(plates) == "Heute ich zu Hause bleibe"


def test_a_reply_that_closed_a_sentence_early_is_repaired():
    items = [
        {"sentence": COURSE, "bricks": COURSE_REPLY["bricks"][:5]},
        {"kind": "sub", "bricks": COURSE_REPLY["bricks"][5:]},
    ]
    parsed = writer.parse_reply(json.dumps({"sentences": items}))
    assert len(parsed) == 1 and len(parsed[0].bricks) == len(COURSE_REPLY["bricks"])
    assert writer.parse_reply("no json") == []


# ── The faked model ───────────────────────────────────────────────────────


class FakeModel:
    """Answers split requests with ``sentences`` and proofreads: it rejects the broken
    variants and every line containing one of ``wrong``."""

    def __init__(self, *sentences, wrong=(), reads=True):
        self.sentences = list(sentences)
        self.wrong = list(wrong)
        self.reads = reads
        self.tasks = []
        self.proofread = []

    async def __call__(self, client, *, model, messages, api_key, max_tokens):
        system, user = messages[0]["content"], messages[1]["content"]
        if "proofreader" not in system:
            self.tasks.append(user)
            return json.dumps({"sentences": self.sentences})
        lines = [line.split(". ", 1) for line in user.splitlines()]
        self.proofread.append([text for _, text in lines])
        broken = set()
        if self.reads:
            for data in self.sentences:
                try:
                    broken.add(broken_sentence(plates_of(data)))
                except SplitProblem:
                    pass
        return json.dumps({"wrong": [
            int(number) for number, text in lines if text in broken or any(part in text for part in self.wrong)
        ]})


@pytest.fixture
def model(monkeypatch):
    def install(*sentences, **options):
        fake = FakeModel(*sentences, **options)
        monkeypatch.setattr(writer, "complete_json", fake)
        return fake

    return install


@pytest.mark.parametrize(("sentence", "fine"), [
    ("Ich komme, wenn du willst.", True),
    ("Ich komme wenn du willst.", False),
    ("Ich komme, wenn du willst", False),
])
def test_written_sentences_need_their_punctuation(sentence, fine):
    plates = plates_of(reply(
        sentence, b("Ich", "nomen", starts="main"), b("komme", "verb", verb="finite"),
        b("wenn", "konnektor"), b("du", "nomen"), b("willst", "verb", verb="finite"),
    ))
    assert [clause.kind for clause in plates.clauses] == ["main", "sub"]
    assert well_punctuated(plates) is fine


async def test_only_proofread_swaps_are_kept(model):
    model(COURSE_REPLY, wrong=["dem Workshop"])
    plates = plates_of(COURSE_REPLY)
    await writer.proofread([plates], "key")
    assert plates.checked and not plates.doubted
    assert [option.text for option in brick(plates, "dem Kurs").options] == ["dem Seminar"]


async def test_a_rejected_sentence_is_marked_as_doubted(model):
    model(HOME_REPLY, wrong=["Heute bleibe"])
    plates = plates_of(HOME_REPLY)
    await writer.proofread([plates], "key")
    assert plates.checked and plates.doubted


async def test_a_proofreader_that_misses_the_broken_sentence_is_not_trusted(model):
    model(COURSE_REPLY, reads=False)
    plates = plates_of(COURSE_REPLY)
    await writer.proofread([plates], "key")
    assert not plates.checked and all(item.options == [] for item in plates.bricks)


async def test_swaps_nobody_could_proofread_are_dropped(monkeypatch):
    async def unreachable(*args, **kwargs):
        raise TimeoutError

    monkeypatch.setattr(writer, "complete_json", unreachable)
    plates = plates_of(HOME_REPLY)
    await writer.proofread([plates], "key")
    assert not plates.checked and plates.bricks[0].options == []


# ── API ───────────────────────────────────────────────────────────────────

URL = "/api/mira/bausteine/sentences"


async def _set_level(client, level="B2"):
    assert (await client.post("/api/mira/character", json={"exam_level": level})).status_code == 200


async def _correction(db, item_id, corrected, *, original="falsch", age=timedelta()):
    user = await get_or_create_learner(db)
    item = whiteboard_repo.add_item(
        db, item_id=item_id, user_id=user.id, scenario_id="free_conversation",
        item_type="learner_correction", data={"corrected": corrected, "original": original}, created_by="mira")
    item.created_at = utc_now() - age
    await db.commit()


async def test_a_typed_sentence_is_corrected_split_and_kept(client, model, learner_openrouter_key):
    fake = model(HOME_REPLY)
    response = await client.post(URL, json={"text": "Heute ich bleibe zu Hause."})
    assert response.status_code == 200
    body = response.json()
    assert body["sentence"] == HOME and body["original"] == "Heute ich bleibe zu Hause."
    assert body["plates"]["checked"] and body["plates"]["bricks"][0]["options"]
    assert "Correct only its mistakes" in fake.tasks[0]
    again = await client.post(URL, json={"text": HOME})
    assert again.json()["id"] == body["id"] and len(fake.tasks) == 1, "a known sentence costs no model call"
    listed = (await client.get(URL, params={"source": "typed"})).json()
    assert [item["id"] for item in listed["sentences"]] == [body["id"]]


async def test_a_typed_text_that_comes_back_as_something_else_is_refused(client, model, learner_openrouter_key):
    model(HOME_REPLY)
    response = await client.post(URL, json={"text": "I would like a coffee please"})
    assert response.status_code == 422
    assert (await client.post(URL, json={"text": "Hallo"})).status_code == 422


async def test_typed_sentences_need_the_learners_key(client, model):
    fake = model(HOME_REPLY)
    assert (await client.post(URL, json={"text": HOME})).status_code == 403
    assert fake.tasks == []


async def test_an_unreachable_model_saves_nothing(client, db_session, monkeypatch, learner_openrouter_key):
    async def unreachable(*args, **kwargs):
        raise TimeoutError

    monkeypatch.setattr(writer, "complete_json", unreachable)
    assert (await client.post(URL, json={"text": HOME})).status_code == 503
    assert (await db_session.scalars(select(BrickSentence))).all() == []


async def test_generated_sentences_follow_the_set_and_are_not_repeated(client, model, learner_openrouter_key):
    await _set_level(client)
    fake = model(COURSE_REPLY, HOME_REPLY, reply("Kaputt.", b("Etwas")))
    body = {"set_id": "b2-meinung", "count": 5}
    first = await client.post(f"{URL}/write", json=body)
    assert first.status_code == 200
    assert [item["sentence"] for item in first.json()] == [COURSE, HOME], "the unusable one is left out"
    assert "eine Entscheidung treffen" in fake.tasks[0]
    second = await client.post(f"{URL}/write", json=body)
    assert (second.status_code, second.json()) == (200, []), "nothing new is not a failure"
    assert "Do not repeat these" in fake.tasks[1] and HOME in fake.tasks[1]
    assert (await client.post(f"{URL}/write", json={"set_id": "b1-alltag"})).status_code == 404


async def test_a_written_sentence_the_proofreader_rejects_is_not_shown(client, model, learner_openrouter_key):
    await _set_level(client)
    model(COURSE_REPLY, HOME_REPLY, wrong=["Heute bleibe"])
    response = await client.post(f"{URL}/write", json={"set_id": "b2-meinung"})
    assert [item["sentence"] for item in response.json()] == [COURSE]


async def test_tafel_corrections_are_collected_once(client, db_session, model, learner_openrouter_key):
    await _correction(db_session, "c1", HOME, original="Heute ich bleibe zu Hause.")
    await _correction(db_session, "c2", HOME)  # the same sentence again
    await _correction(db_session, "c3", COURSE, age=timedelta(days=2))
    waiting = (await client.get(URL, params={"source": "tafel"})).json()
    assert (waiting["pending"], waiting["earlier"], waiting["sentences"]) == (1, 1, [])

    fake = model(HOME_REPLY)
    collected = (await client.post(f"{URL}/collect")).json()
    assert (collected["pending"], collected["earlier"]) == (0, 1)
    assert [item["sentence"] for item in collected["sentences"]] == [HOME]
    await client.post(f"{URL}/collect")
    assert len(fake.tasks) == 1

    model(COURSE_REPLY)
    older = (await client.post(f"{URL}/collect", params={"earlier": True})).json()
    assert older["earlier"] == 0
    assert [item["sentence"] for item in older["sentences"]] == [HOME, COURSE], "newest talk first"


async def test_a_removed_tafel_sentence_stays_removed(client, db_session, model, learner_openrouter_key):
    await _correction(db_session, "c1", HOME)
    model(HOME_REPLY)
    sentence_id = (await client.post(f"{URL}/collect")).json()["sentences"][0]["id"]
    assert (await client.delete(f"{URL}/{sentence_id}")).status_code == 200
    after = (await client.get(URL, params={"source": "tafel"})).json()
    assert (after["sentences"], after["pending"]) == ([], 0)


async def test_a_sentence_that_cannot_be_split_is_shown_and_can_be_retried(
        client, db_session, model, learner_openrouter_key):
    await _correction(db_session, "c1", HOME)
    fake = model(reply(HOME, b("Heute", starts="main")))
    item = (await client.post(f"{URL}/collect")).json()["sentences"][0]
    assert item["plates"] is None and item["sentence"] == HOME
    assert len(fake.tasks) == 2 and "rejected" in fake.tasks[1]
    assert (await client.post(f"{URL}/{item['id']}/split")).status_code == 422
    model(HOME_REPLY)
    again = await client.post(f"{URL}/{item['id']}/split")
    assert again.status_code == 200 and again.json()["plates"]["clauses"][0]["fields"]["lk"] == [1]


async def test_sentences_stay_with_their_learner(client, db_session, model, learner_openrouter_key):
    other = User(email="other@example.com", username="other", display_name="Other", native_language="en",
                 hashed_password="x")
    db_session.add(other)
    await db_session.flush()
    theirs = BrickSentence(user_id=other.id, source="typed", text_key="k", sentence=HOME)
    db_session.add(theirs)
    await db_session.commit()
    assert (await client.delete(f"{URL}/{theirs.id}")).status_code == 404
    assert (await client.post(f"{URL}/{theirs.id}/split")).status_code == 404
    assert (await client.get(URL, params={"source": "typed"})).json()["sentences"] == []


async def test_sentences_need_a_login(anon_client):
    assert (await anon_client.get(URL, params={"source": "typed"})).status_code == 401
    assert (await anon_client.post(f"{URL}/collect")).status_code == 401


async def test_export_contains_sentences_and_reset_keeps_them(client, model, learner_openrouter_key):
    model(HOME_REPLY)
    await client.post(URL, json={"text": HOME})
    exported = (await client.get("/api/mira/export")).json()
    assert exported["bausteine_sentences"][0]["sentence"] == HOME
    assert (await client.post("/api/mira/reset")).status_code == 200
    assert (await client.get(URL, params={"source": "typed"})).json()["sentences"]
