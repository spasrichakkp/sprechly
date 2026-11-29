"""Modelltest: telc format checks, scoring, generation with a blind solver, and the API."""

import json
import random

import pytest

from app.content.telc_written import SECTION_ORDER, WRITTEN_MAX_SCORE, item_numbers
from app.models.mira import ExamLevel
from app.models.mock_exam import MockExamPaper, MockExamSection, MockSection
from app.models.user import User
from app.schemas.mock_exam import SECTION_CONTENT, WritingCriterionGrade
from app.services.learner.api_keys import MISSING_KEY_MESSAGE
from app.services.mock_exam import calls, sections
from app.services.mock_exam.checks import content_problem
from app.services.mock_exam.scoring import answer_key, score_answers, writing_points
from app.services.mock_exam.shuffle import shuffled
from app.services.mock_exam.views import public_content

L = "abcdefghijklmno"


def words(count: int, stem: str = "Wort") -> str:
    return " ".join(f"{stem}{i}" for i in range(count))


def gap_text(numbers: range, count: int = 150) -> str:
    return words(count) + " " + " ".join(f"[{n}] weiter" for n in numbers)


def clip(
    n_words: int, speakers: tuple[tuple[str, str], ...] = (("Sprecherin", "female"),), turns: int = 1, title: str = "Text"
) -> dict:
    per_line = n_words // turns
    lines = [speakers[i % len(speakers)] for i in range(turns)]
    return {"title": title, "lines": [{"speaker": s, "voice": v, "text": words(per_line)} for s, v in lines]}


def statements(answers: str) -> list[dict]:
    return [{"text": f"Aussage {i}", "answer": a, "explanation": "weil", "evidence": ""} for i, a in enumerate(answers)]


VALID: dict[MockSection, dict] = {
    MockSection.LESEN_1: {
        "headlines": [f"Überschrift {c}" for c in L[:10]],
        "texts": [{"text": words(60), "answer": c, "explanation": "Hauptidee"} for c in "dacbe"],
    },
    MockSection.LESEN_2: {
        "title": "Ein Artikel",
        "text": words(350),
        "questions": [
            {"stem": f"Frage {i}", "options": ["eins", "zwei", "drei"], "answer": a, "explanation": "", "evidence": ""}
            for i, a in enumerate("abcab")
        ],
    },
    MockSection.LESEN_3: {
        "situations": [{"text": f"Situation {i}", "answer": a, "explanation": ""} for i, a in enumerate("abcdefghix")],
        "ads": [{"title": f"Anzeige {c}", "text": words(30)} for c in L[:12]],
    },
    MockSection.SPRACHBAUSTEINE_1: {
        "title": "Brief",
        "text": gap_text(range(21, 31)),
        "gaps": [{"options": ["den", "dem", "des"], "answer": a, "explanation": ""} for a in "abcabcabca"],
    },
    MockSection.SPRACHBAUSTEINE_2: {
        "title": "Text",
        "text": gap_text(range(31, 41)),
        "words": [f"wort{c}" for c in L],
        "gaps": [{"answer": c, "explanation": ""} for c in "jihgfedcba"],
    },
    MockSection.HOEREN_1: {
        "clips": [clip(60, title="Plastikverbot im Supermarkt"), *(clip(60) for _ in range(4))],
        "statements": statements("rfrfr"),
    },
    MockSection.HOEREN_2: {
        "clips": [clip(650, (("Moderatorin", "female"), ("Herr Weber", "male")), turns=20)],
        "statements": statements("rfrfrfrfrf"),
    },
    MockSection.HOEREN_3: {"clips": [clip(50) for _ in range(5)], "statements": statements("ffrrf")},
    MockSection.SCHREIBEN: {
        "tasks": [{
            "title": "E-Mail an eine Freundin",
            "situation": "Ihre Freundin hat Ihnen geschrieben.",
            "task": "Antworten Sie ihr.",
            "leitpunkte": ["Dank", "Neuigkeiten", "Treffen", "Grüße"],
            "formality": "informell",
        }]
    },
}


def content(section: MockSection, data: dict | None = None):
    return SECTION_CONTENT[section].model_validate(data or VALID[section])


def test_valid_teile_follow_the_b1_format():
    for section in SECTION_ORDER:
        assert content_problem(section, ExamLevel.B1, content(section)) is None, section


@pytest.mark.parametrize(
    ("section", "change", "fragment"),
    [
        (MockSection.LESEN_1, lambda d: d["texts"][1].update(answer="d"), "different"),
        (MockSection.LESEN_1, lambda d: d["headlines"].pop(), "headlines"),
        (MockSection.LESEN_3, lambda d: d["situations"][9].update(answer="j"), "answer x"),
        (MockSection.LESEN_3, lambda d: [s.update(answer="x") for s in d["situations"][7:]], "answer x"),
        (MockSection.SPRACHBAUSTEINE_1, lambda d: d.update(text=d["text"].replace("[25]", "")), "gap markers"),
        (MockSection.SPRACHBAUSTEINE_2, lambda d: d["words"].__setitem__(3, "worta"), "different"),
        (MockSection.HOEREN_2, lambda d: [line.update(voice="female") for line in d["clips"][0]["lines"]], "two speakers"),
        (MockSection.HOEREN_1, lambda d: [s.update(answer="r") for s in d["statements"]], "richtig"),
        (MockSection.LESEN_2, lambda d: d.update(text=words(40)), "words"),
    ],
)
def test_format_problems_are_named(section, change, fragment):
    data = json.loads(json.dumps(VALID[section]))
    change(data)
    problem = content_problem(section, ExamLevel.B1, content(section, data))
    assert problem is not None and fragment in problem


def test_telc_points_add_up_to_225_and_writing_follows_criterion_one():
    total = 0.0
    for section in SECTION_ORDER:
        if section is MockSection.SCHREIBEN:
            continue
        key = answer_key(section, content(section))
        assert list(key) == [str(n) for n in item_numbers(section)]
        total += score_answers(section, key, key)
    grades = [WritingCriterionGrade(criterion=c, grade="A") for c in
              ("leitpunkte", "kommunikative_gestaltung", "formale_richtigkeit")]
    assert total + writing_points(grades, ExamLevel.B1) == WRITTEN_MAX_SCORE
    grades[0] = WritingCriterionGrade(criterion="leitpunkte", grade="D")
    assert writing_points(grades, ExamLevel.B1) == 0.0
    grades[0] = WritingCriterionGrade(criterion="leitpunkte", grade="B")
    grades[2] = WritingCriterionGrade(criterion="formale_richtigkeit", grade="C")
    assert writing_points(grades, ExamLevel.B1) == (3 + 5 + 1) * 3
    assert score_answers(MockSection.LESEN_3, {"11": "a", "12": "x"}, {"11": "a", "12": "b"}) == 2.5


def _pools(view: dict) -> list[dict[str, str]]:
    """Per item of a public view: letter → the text that letter stands for."""
    if "headlines" in view:
        return [{h["letter"]: h["text"] for h in view["headlines"]}] * len(view["texts"])
    if "ads" in view:
        return [{a["letter"]: a["title"] for a in view["ads"]} | {"x": "x"}] * len(view["situations"])
    if "words" in view:
        return [{w["letter"]: w["text"] for w in view["words"]}] * len(view["gaps"])
    return [{o["letter"]: o["text"] for o in i["options"]} for i in view.get("questions") or view["gaps"]]


def _numbers(view: dict) -> list[str]:
    items = view.get("texts") or view.get("situations") or view.get("questions") or view["gaps"]
    return [str(item["number"]) for item in items]


def chosen(view: dict, key: dict) -> list[str]:
    return [pool[key[number]] for pool, number in zip(_pools(view), _numbers(view), strict=True)]


def solve_by_text(view: dict, right_texts: list[str]) -> dict[str, str]:
    """A perfect candidate: the letter that stands for the right text in this (shuffled) view."""
    return {
        number: next(letter for letter, text in pool.items() if text == right)
        for pool, number, right in zip(_pools(view), _numbers(view), right_texts, strict=True)
    }


def test_shuffling_keeps_every_key_on_the_same_text():
    for section in (MockSection.LESEN_1, MockSection.LESEN_2, MockSection.LESEN_3,
                    MockSection.SPRACHBAUSTEINE_1, MockSection.SPRACHBAUSTEINE_2):
        original = content(section)
        mixed = shuffled(original, random.Random(7))
        before, after = public_content(section, original, ExamLevel.B1), public_content(section, mixed, ExamLevel.B1)

        assert chosen(before, answer_key(section, original)) == chosen(after, answer_key(section, mixed))


class FirstShuffleKeepsOrder(random.Random):
    """The first ``keep`` shuffles leave the order as it is (all keys stay on "a")."""

    def __init__(self, keep: int) -> None:
        super().__init__(3)
        self.keep = keep

    def shuffle(self, x, *args, **kwargs):
        if self.keep > 0:
            self.keep -= 1
            return
        super().shuffle(x)


def test_a_shuffle_never_puts_every_key_on_one_letter():
    data = json.loads(json.dumps(VALID[MockSection.LESEN_2]))
    for question in data["questions"]:
        question["answer"] = "a"
    original = content(MockSection.LESEN_2, data)
    mixed = shuffled(original, FirstShuffleKeepsOrder(keep=5))
    assert len({q.answer for q in mixed.questions}) > 1
    assert content_problem(MockSection.LESEN_2, ExamLevel.B1, mixed) is None
    view = public_content(MockSection.LESEN_2, original, ExamLevel.B1)
    after = public_content(MockSection.LESEN_2, mixed, ExamLevel.B1)
    assert chosen(view, answer_key(MockSection.LESEN_2, original)) == chosen(after, answer_key(MockSection.LESEN_2, mixed))


def test_public_content_hides_keys_and_transcripts():
    for section in SECTION_ORDER:
        text = json.dumps(public_content(section, content(section), ExamLevel.B1))
        assert '"answer"' not in text and '"explanation"' not in text, section
    hoeren = public_content(MockSection.HOEREN_2, content(MockSection.HOEREN_2), ExamLevel.B1)
    assert "lines" not in hoeren["clips"][0] and words(5) not in json.dumps(hoeren)


class FakeModel:
    """Generator, blind solver and rater in one: replies by the system prompt; records each call."""

    def __init__(self, db_session):
        self.db_session = db_session
        self.calls: list[str] = []
        self.generated: list[dict] = []
        self.solver_overrides: list[dict] = []
        self.solver_raw: list[str] = []  # exact solver replies to send first
        self.solver_preamble = ""  # prose before the solver's JSON
        self.open_transactions = 0

    def section_of(self, system: str) -> MockSection:
        from app.content.telc_written import SECTIONS
        for section, spec in SECTIONS.items():
            if spec["title"] in system:
                return section
        raise AssertionError(system[:80])

    async def __call__(self, client, *, model, messages, api_key, max_tokens=None, **options):
        assert api_key == "sk-or-v1-pytest-learner-key-0000"
        self.open_transactions += int(self.db_session.in_transaction())
        system = messages[0]["content"]
        if "careful, highly proficient candidate" in system:
            self.calls.append("solve")
            material = json.loads(messages[1]["content"])
            section = self.section_of(system)
            original = content(section, self.generated[-1])
            key = answer_key(section, original)
            if "statements" not in material:  # choices are shuffled before the solver sees them
                key = solve_by_text(material, chosen(public_content(section, original, ExamLevel.B1), key))
            assert material and '"answer"' not in messages[1]["content"]
            if self.solver_raw:
                return self.solver_raw.pop(0)
            answers = json.dumps({"answers": self.solver_overrides.pop(0) if self.solver_overrides else key})
            return self.solver_preamble + answers
        if "rater marking the Schriftlicher Ausdruck" in system:
            self.calls.append("rate")
            return json.dumps({
                "criteria": [
                    {"criterion": "leitpunkte", "grade": "A", "comment": "alle Punkte"},
                    {"criterion": "kommunikative_gestaltung", "grade": "B", "comment": ""},
                    {"criterion": "formale_richtigkeit", "grade": "C", "comment": ""},
                ],
                "leitpunkte_covered": [True, True, True, False],
                "corrections": [
                    {"original": "ich habe gegeht", "corrected": "ich bin gegangen", "explanation": "sein"},
                    {"original": "nicht im Text", "corrected": "x", "explanation": ""},
                ],
                "summary": "Gut.",
                "improved_version": "Liebe Anna, …",
            })
        section = self.section_of(system)
        self.calls.append(f"generate:{section.value}")
        data = json.loads(json.dumps(VALID[section]))
        self.generated.append(data)
        return json.dumps(data)


@pytest.fixture
def fake_model(monkeypatch, db_session):
    model = FakeModel(db_session)
    monkeypatch.setattr(calls, "complete_json", model)
    return model


@pytest.mark.asyncio
async def test_without_a_key_preparing_a_teil_explains_how_to_add_one(client):
    paper = (await client.post("/api/mira/mock-exam/papers", json={"id": "p-nokey", "mode": "full"})).json()
    assert paper["level"] == "B1" and paper["max_score"] == 225 and paper["pass_score"] == 135
    assert [s["section"] for s in paper["sections"]] == [s.value for s in SECTION_ORDER]
    assert [b["minutes"] for b in paper["blocks"]] == [90, 30, 30]
    res = await client.post("/api/mira/mock-exam/papers/p-nokey/sections/lesen_1/prepare")
    assert res.status_code == 403 and res.json()["detail"] == MISSING_KEY_MESSAGE


@pytest.mark.asyncio
async def test_an_exhausted_key_limit_answers_403_with_what_to_do(client, monkeypatch, learner_openrouter_key):
    import httpx

    async def limited(client_, **kwargs):
        request = httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions")
        body = {"error": {"message": "Key limit exceeded (total limit).", "code": 403}}
        raise httpx.HTTPStatusError("403", request=request, response=httpx.Response(403, request=request, json=body))

    monkeypatch.setattr(calls, "complete_json", limited)
    await client.post("/api/mira/mock-exam/papers", json={"id": "p-limit", "mode": "full"})
    res = await client.post("/api/mira/mock-exam/papers/p-limit/sections/lesen_1/prepare")
    assert res.status_code == 403 and res.json()["detail"] == calls.KEY_LIMIT


@pytest.mark.asyncio
async def test_full_paper_generates_hides_keys_and_reveals_only_when_finished(client, fake_model, learner_openrouter_key):
    await client.post("/api/mira/mock-exam/papers", json={"id": "p-full", "mode": "full"})
    res = await client.post("/api/mira/mock-exam/papers/p-full/sections/lesen_2/prepare")
    assert res.status_code == 200
    view = res.json()
    assert view["status"] == "ready" and view["first_item"] == 6 and len(view["content"]["questions"]) == 5
    assert '"answer"' not in json.dumps(view["content"])
    assert fake_model.calls == ["generate:lesen_2", "solve"]
    assert fake_model.open_transactions == 0  # no read held open during the model calls

    again = await client.post("/api/mira/mock-exam/papers/p-full/sections/lesen_2/prepare")
    assert again.json()["content"] == view["content"] and len(fake_model.calls) == 2  # stored, not regenerated

    first = view["content"]["questions"][0]
    save = await client.put(
        "/api/mira/mock-exam/papers/p-full/sections/lesen_2/answers",
        json={"revision": 2, "answers": {"6": first["options"][0]["letter"], "99": "a", "7": "z"}},
    )
    assert save.json() == {"revision": 2, "saved": True}
    stale = await client.put(
        "/api/mira/mock-exam/papers/p-full/sections/lesen_2/answers", json={"revision": 1, "answers": {}}
    )
    assert stale.json() == {"revision": 2, "saved": False}

    done = (await client.post(
        "/api/mira/mock-exam/papers/p-full/submit", json={"sections": ["lesen_1", "lesen_2", "lesen_3"]}
    )).json()
    lesen_2 = next(s for s in done["sections"] if s["section"] == "lesen_2")
    assert done["status"] == "open" and done["total_score"] is None
    assert lesen_2["status"] == "scored" and lesen_2["results"] is None and lesen_2["answers"] == {"6": first["options"][0]["letter"]}
    late = await client.put("/api/mira/mock-exam/papers/p-full/sections/lesen_2/answers", json={"revision": 5, "answers": {}})
    assert late.status_code == 409

    rest = [s.value for s in SECTION_ORDER[3:]]
    final = (await client.post("/api/mira/mock-exam/papers/p-full/submit", json={"sections": rest})).json()
    assert final["status"] == "scored" and final["revealed"] is True
    lesen_2 = next(s for s in final["sections"] if s["section"] == "lesen_2")
    assert len(lesen_2["results"]) == 5 and lesen_2["score"] in (0.0, 5.0)
    assert final["total_score"] == lesen_2["score"]  # nothing else was opened
    assert final["passed"] is False
    [summary] = (await client.get("/api/mira/mock-exam/papers")).json()
    assert summary["section_scores"] == {"lesen_2": lesen_2["score"]}  # only the answered Teil counts as practised


@pytest.mark.asyncio
async def test_practice_teil_is_revealed_at_once_with_explanations(client, fake_model, learner_openrouter_key):
    created = await client.post(
        "/api/mira/mock-exam/papers", json={"id": "p-sb2", "mode": "practice", "sections": ["sprachbausteine_2"]}
    )
    assert created.json()["max_score"] == 15 and created.json()["pass_score"] == 9
    view = (await client.post("/api/mira/mock-exam/papers/p-sb2/sections/sprachbausteine_2/prepare")).json()
    assert len(view["content"]["words"]) == 15 and [g["number"] for g in view["content"]["gaps"]] == list(range(31, 41))
    stored = (await client.get("/api/mira/mock-exam/papers/p-sb2")).json()
    assert stored["sections"][0]["content"] == view["content"]

    # Answer with the stored key: a perfect Teil.
    row = await fake_model.db_session.get(MockExamPaper, "p-sb2")
    assert row is not None
    from app.repositories.mock_exams import get_section
    section_row = await get_section(fake_model.db_session, row.user_id, "p-sb2", MockSection.SPRACHBAUSTEINE_2)
    key = answer_key(MockSection.SPRACHBAUSTEINE_2, content(MockSection.SPRACHBAUSTEINE_2, json.loads(section_row.content_json)))
    result = (await client.post("/api/mira/mock-exam/papers/p-sb2/submit", json={
        "sections": ["sprachbausteine_2"],
        "answers": {"sprachbausteine_2": {"revision": 1, "answers": key}},
    })).json()
    assert result["total_score"] == 15 and result["passed"] is True
    assert all(item["correct"] for item in result["sections"][0]["results"])

    history = (await client.get("/api/mira/mock-exam/papers?level=B1")).json()
    assert history[0]["id"] == "p-sb2" and history[0]["total_score"] == 15


@pytest.mark.asyncio
async def test_practice_opens_every_module_and_evaluates_only_what_was_worked_on(client, fake_model, learner_openrouter_key):
    base = "/api/mira/mock-exam/papers/p-open"
    await client.post("/api/mira/mock-exam/papers", json={"id": "p-open", "mode": "practice", "sections": ["hoeren_1"]})
    for section in ("hoeren_1", "lesen_2", "sprachbausteine_1"):  # switching modules writes the Teil
        res = await client.post(f"{base}/sections/{section}/prepare")
        assert res.status_code == 200 and res.json()["status"] == "ready"
    paper = (await client.get(base)).json()
    assert [s["section"] for s in paper["sections"]] == ["lesen_2", "sprachbausteine_1", "hoeren_1"]  # telc order
    assert paper["max_score"] == 25 + 15 + 25

    await client.put(f"{base}/sections/lesen_2/answers", json={"revision": 1, "answers": {"6": "a"}})
    done = (await client.post(f"{base}/submit", json={
        "sections": ["hoeren_1"], "answers": {"hoeren_1": {"revision": 1, "answers": {"41": "r"}}},
    })).json()
    # Lesen 2 has an answer but was not handed in: it stays open. The Teil only looked at is gone.
    assert [(s["section"], s["status"]) for s in done["sections"]] == [("lesen_2", "ready"), ("hoeren_1", "scored")]
    assert done["status"] == "open"
    final = (await client.post(f"{base}/submit", json={"sections": ["lesen_2"]})).json()
    assert final["status"] == "scored" and final["max_score"] == 50

    late = await client.post(f"{base}/sections/lesen_1/prepare")
    assert late.status_code == 409
    assert len((await client.get(base)).json()["sections"]) == 2


@pytest.mark.asyncio
async def test_a_practice_teil_handed_in_while_it_was_written_is_not_stored(client, monkeypatch, fake_model, learner_openrouter_key):
    base = "/api/mira/mock-exam/papers/p-late"
    await client.post("/api/mira/mock-exam/papers", json={"id": "p-late", "mode": "practice", "sections": ["lesen_1"]})
    await client.post(f"{base}/sections/lesen_1/prepare")
    generate = sections.generate_section

    async def hand_in_meanwhile(*args, **kwargs):
        written = await generate(*args, **kwargs)
        res = await client.post(f"{base}/submit", json={"sections": ["lesen_1"]})
        assert res.status_code == 200 and res.json()["status"] == "scored"
        return written

    monkeypatch.setattr(sections, "generate_section", hand_in_meanwhile)
    res = await client.post(f"{base}/sections/lesen_2/prepare")
    assert res.status_code == 409
    assert [s["section"] for s in (await client.get(base)).json()["sections"]] == ["lesen_1"]


@pytest.mark.asyncio
async def test_disagreeing_solver_triggers_a_repair_before_the_teil_is_served(client, fake_model, learner_openrouter_key):
    await client.post("/api/mira/mock-exam/papers", json={"id": "p-fix", "mode": "practice", "sections": ["lesen_2"]})
    # Every option defensible for item 7: a disagreement whatever letters the shuffle gave the keys.
    fake_model.solver_overrides = [{"7": ["a", "b", "c"]}]
    res = await client.post("/api/mira/mock-exam/papers/p-fix/sections/lesen_2/prepare")
    assert res.status_code == 200
    assert fake_model.calls == ["generate:lesen_2", "solve", "generate:lesen_2", "solve"]


@pytest.mark.asyncio
async def test_a_teil_whose_key_stays_doubtful_is_not_served(client, fake_model, learner_openrouter_key):
    await client.post("/api/mira/mock-exam/papers", json={"id": "p-bad", "mode": "practice", "sections": ["hoeren_3"]})
    fake_model.solver_overrides = [{}] * 4
    res = await client.post("/api/mira/mock-exam/papers/p-bad/sections/hoeren_3/prepare")
    assert res.status_code == 503 and "zuverlässig" in res.json()["detail"]
    assert fake_model.calls.count("solve") == 4
    retry_view = (await client.get("/api/mira/mock-exam/papers/p-bad")).json()
    assert retry_view["sections"][0]["status"] == "pending"


@pytest.mark.asyncio
async def test_format_mismatch_is_sent_back_with_the_problem(client, monkeypatch, fake_model, learner_openrouter_key):
    broken = json.loads(json.dumps(VALID[MockSection.LESEN_1]))
    broken["headlines"] = broken["headlines"][:8]
    replies = [json.dumps(broken)]
    original = fake_model.__call__

    async def first_broken(client_, *, model, messages, api_key, max_tokens=None, **options):
        if replies and "Leseverstehen, Teil 1" in messages[0]["content"] and "careful" not in messages[0]["content"]:
            fake_model.generated.append(VALID[MockSection.LESEN_1])
            return replies.pop()
        if len(messages) > 2:
            assert "rejected: headlines: expected exactly 10" in messages[-1]["content"]
        return await original(client_, model=model, messages=messages, api_key=api_key, max_tokens=max_tokens, **options)

    monkeypatch.setattr(calls, "complete_json", first_broken)
    await client.post("/api/mira/mock-exam/papers", json={"id": "p-retry", "mode": "practice", "sections": ["lesen_1"]})
    res = await client.post("/api/mira/mock-exam/papers/p-retry/sections/lesen_1/prepare")
    assert res.status_code == 200 and len(res.json()["content"]["headlines"]) == 10


@pytest.mark.asyncio
async def test_a_usable_teil_is_taken_after_one_rewrite_instead_of_an_error(
    client, monkeypatch, fake_model, learner_openrouter_key
):
    """The writer repeats a short text however often it is asked; the learner got "Noch einmal" each time."""
    await client.post("/api/mira/character", json={"exam_level": "B2"})
    short = json.loads(json.dumps(VALID[MockSection.LESEN_1]))
    for text in short["texts"]:
        text["text"] = words(140)  # B2 asks for 180–260: too short for a first try, still usable
    monkeypatch.setitem(VALID, MockSection.LESEN_1, short)
    await client.post("/api/mira/mock-exam/papers", json={"id": "p-short", "mode": "practice", "sections": ["lesen_1"]})
    res = await client.post("/api/mira/mock-exam/papers/p-short/sections/lesen_1/prepare")
    assert res.status_code == 200 and res.json()["status"] == "ready"
    assert fake_model.calls == ["generate:lesen_1", "generate:lesen_1", "solve"]


@pytest.mark.asyncio
async def test_the_second_fresh_teil_is_written_without_the_b2_traps(
    client, monkeypatch, fake_model, learner_openrouter_key
):
    await client.post("/api/mira/character", json={"exam_level": "B2"})
    long_enough = json.loads(json.dumps(VALID[MockSection.LESEN_1]))
    for text in long_enough["texts"]:
        text["text"] = words(200)
    monkeypatch.setitem(VALID, MockSection.LESEN_1, long_enough)
    prompts = []
    original = fake_model.__call__

    async def spy(client_, *, model, messages, api_key, max_tokens=None, **options):
        if "highly proficient candidate" not in messages[0]["content"]:
            prompts.append(messages[0]["content"])
        return await original(client_, model=model, messages=messages, api_key=api_key, max_tokens=max_tokens, **options)

    monkeypatch.setattr(calls, "complete_json", spy)
    fake_model.solver_overrides = [{}, {}]  # the first Teil and its repair stay doubtful
    await client.post("/api/mira/mock-exam/papers", json={"id": "p-plain", "mode": "practice", "sections": ["lesen_1"]})
    res = await client.post("/api/mira/mock-exam/papers/p-plain/sections/lesen_1/prepare")
    assert res.status_code == 200
    assert ["Near misses" in prompt for prompt in prompts] == [True, True, False]


@pytest.mark.asyncio
async def test_a_solver_reply_without_the_answers_wrapper_is_read(client, fake_model, learner_openrouter_key):
    fake_model.solver_raw = [json.dumps({"41": ["a"]})]  # read, found doubtful, repaired: not "unreadable"
    await client.post("/api/mira/mock-exam/papers", json={"id": "p-bare", "mode": "practice", "sections": ["hoeren_1"]})
    res = await client.post("/api/mira/mock-exam/papers/p-bare/sections/hoeren_1/prepare")
    assert res.status_code == 200
    assert fake_model.calls == ["generate:hoeren_1", "solve", "generate:hoeren_1", "solve"]


@pytest.mark.asyncio
async def test_writing_is_rated_by_telc_criteria_with_quoted_corrections(client, fake_model, learner_openrouter_key):
    await client.post("/api/mira/mock-exam/papers", json={"id": "p-write", "mode": "practice", "sections": ["schreiben"]})
    view = (await client.post("/api/mira/mock-exam/papers/p-write/sections/schreiben/prepare")).json()
    assert view["content"]["tasks"][0]["letter"] == "A" and view["content"]["min_words"] is None  # no B1 target
    letter = "Liebe Anna, danke für deinen Brief. Gestern ich habe gegeht ins Kino " + words(60, "und")
    result = (await client.post("/api/mira/mock-exam/papers/p-write/submit", json={
        "sections": ["schreiben"], "answers": {"schreiben": {"revision": 1, "answers": {"task": "A", "text": letter}}},
    })).json()
    report = result["sections"][0]["writing"]
    # The rater said A for criterion I but marked only three Leitpunkte: B1 counts them (3 → B).
    leitpunkte = report["criteria"][0]
    assert leitpunkte["grade"] == "B" and leitpunkte["comment"] == "alle Punkte"
    assert report["assessed"] is True and report["score"] == (3 + 3 + 1) * 3
    assert report["bonus_variety"] is False and report["bonus_scope"] is False
    assert [c["original"] for c in report["corrections"]] == ["ich habe gegeht"]
    assert result["total_score"] == 21 and fake_model.calls[-1] == "rate"


@pytest.mark.asyncio
async def test_hoeren_audio_is_limited_to_the_telc_plays_in_a_full_paper(client, monkeypatch, fake_model, learner_openrouter_key):
    rendered: list[str] = []

    async def render(cache_key, clip):
        rendered.append(cache_key)
        return b"RIFF-fake"

    monkeypatch.setattr(sections, "render_clip", render)
    await client.post("/api/mira/mock-exam/papers", json={"id": "p-hear", "mode": "full"})
    await client.post("/api/mira/mock-exam/papers/p-hear/sections/hoeren_1/prepare")
    url = "/api/mira/mock-exam/papers/p-hear/sections/hoeren_1/clips/0/audio"
    assert (await client.get(url)).content == b"RIFF-fake"
    assert (await client.get(url)).status_code == 200  # B1 Teil 1 is played once, plus one retry
    assert (await client.get(url)).status_code == 409
    assert (await client.get("/api/mira/mock-exam/papers/p-hear/sections/hoeren_1/clips/9/audio")).status_code == 404
    assert (await client.get("/api/mira/mock-exam/papers/p-hear/sections/lesen_1/clips/0/audio")).status_code == 422


@pytest.mark.asyncio
async def test_papers_are_scoped_by_learner(client, db_session):
    other = User(username="other", email="other@example.com", hashed_password="x", display_name="Other", native_language="en")
    db_session.add(other)
    await db_session.commit()
    db_session.add(MockExamPaper(id="p-other", user_id=other.id, level=ExamLevel.B1, mode="full"))
    db_session.add(MockExamSection(paper_id="p-other", user_id=other.id, section=MockSection.LESEN_1))
    await db_session.commit()
    assert (await client.get("/api/mira/mock-exam/papers/p-other")).status_code == 404
    assert (await client.post("/api/mira/mock-exam/papers", json={"id": "p-other"})).status_code == 404
    assert (await client.post("/api/mira/mock-exam/papers/p-other/sections/lesen_1/prepare")).status_code == 404
    assert (await client.get("/api/mira/mock-exam/papers")).json() == []


@pytest.mark.asyncio
async def test_b2_level_gives_two_writing_tasks_and_single_plays(client, fake_model, learner_openrouter_key, monkeypatch):
    await client.post("/api/mira/character", json={"exam_level": "B2"})
    paper = (await client.post("/api/mira/mock-exam/papers", json={"id": "p-b2", "mode": "full"})).json()
    assert paper["level"] == "B2" and [b["minutes"] for b in paper["blocks"]] == [90, 20, 30]
    assert {s["section"]: s["plays"] for s in paper["sections"] if s["skill"] == "hoeren"} == {
        "hoeren_1": 1, "hoeren_2": 1, "hoeren_3": 1,
    }
    single = json.loads(json.dumps(VALID[MockSection.SCHREIBEN]))
    problem = content_problem(MockSection.SCHREIBEN, ExamLevel.B2, content(MockSection.SCHREIBEN, single))
    assert problem == "tasks: expected exactly 2, got 1"


def test_replies_with_a_sentence_before_the_json_are_read():
    from app.services.llm.openrouter import parse_json_object

    assert parse_json_object('Kurz gesagt: {"answers": {"21": "b"}}') == {"answers": {"21": "b"}}
    assert parse_json_object('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_object("no json {here") is None
    assert parse_json_object('[1, 2]') is None


@pytest.mark.asyncio
async def test_a_solver_that_wraps_its_json_in_prose_still_confirms_the_key(client, fake_model, learner_openrouter_key):
    fake_model.solver_preamble = "Ich habe alle Texte gelesen.\n"
    await client.post("/api/mira/mock-exam/papers", json={"id": "p-prose", "mode": "practice", "sections": ["lesen_1"]})
    res = await client.post("/api/mira/mock-exam/papers/p-prose/sections/lesen_1/prepare")
    assert res.status_code == 200 and fake_model.calls == ["generate:lesen_1", "solve"]


@pytest.mark.asyncio
async def test_an_unreadable_solver_is_asked_again_and_never_triggers_repairs(client, fake_model, learner_openrouter_key):
    fake_model.solver_raw = ["Ich kann das nicht lösen.", "Leider nein."]
    await client.post("/api/mira/mock-exam/papers", json={"id": "p-mute", "mode": "practice", "sections": ["lesen_1"]})
    res = await client.post("/api/mira/mock-exam/papers/p-mute/sections/lesen_1/prepare")
    assert res.status_code == 503 and "geprüft" in res.json()["detail"]
    assert fake_model.calls == ["generate:lesen_1", "solve", "solve"]
