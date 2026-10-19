"""The blind solver lists every defensible option; only exactly [key] confirms an item."""

import pytest

from app.models.mira import ExamLevel
from app.models.mock_exam import MockSection
from app.schemas.mock_exam import SolverReply
from app.services.mock_exam import calls
from app.services.mock_exam.prompts import repair_message, solver_prompt
from app.services.mock_exam.scoring import answer_key
from app.services.mock_exam.verification import ambiguous, disagreements
from tests.test_mock_exam import content, fake_model  # noqa: F401 (fixture)

LESEN_1 = content(MockSection.LESEN_1)
KEY = answer_key(MockSection.LESEN_1, LESEN_1)  # {"1": "d", "2": "a", …}


def solved(**overrides: object) -> dict[str, list[str]]:
    answers = {number: answer for number, answer in KEY.items()} | {k.lstrip("_"): v for k, v in overrides.items()}
    return SolverReply.model_validate({"answers": answers}).answers


@pytest.mark.parametrize(
    ("answer", "options"),
    [("d", ["d"]), (["d"], ["d"]), (["d", "j"], ["d", "j"]), ("d, j", ["d", "j"]), ("r oder f", ["r", "f"]),
     ("?", []), ("", []), (None, []), ([], []), ("d) App für den ÖPNV", ["d) App für den ÖPNV"])],
)
def test_solver_answers_become_lists_of_defensible_options(answer, options):
    assert SolverReply.model_validate({"answers": {"1": answer}}).answers == {"1": options}


def test_an_item_passes_only_when_the_key_is_the_only_defensible_option():
    assert KEY["1"] == "d"
    assert disagreements(MockSection.LESEN_1, LESEN_1, solved(_1=["d"])) == {}
    assert disagreements(MockSection.LESEN_1, LESEN_1, solved(_1="d")) == {}  # a plain string still works

    two = disagreements(MockSection.LESEN_1, LESEN_1, solved(_1=["d", "j"]))
    assert two == {"1": ("d", ["d", "j"])} and ambiguous(two) == ["1"]

    wrong = disagreements(MockSection.LESEN_1, LESEN_1, solved(_1="j", _2="?"))
    assert wrong == {"1": ("d", ["j"]), "2": ("a", [])} and ambiguous(wrong) == []


def test_the_repair_names_every_extra_defensible_option():
    message = repair_message(MockSection.LESEN_1, "{}", {"1": ("d", ["d", "j"]), "2": ("a", []), "3": ("c", ["b"])})
    assert "item 1: options d and j can all be defended from the material; make exactly one fit" in message
    assert "item 2: the key says \"a\", but a careful candidate found no option that fits" in message
    assert "item 3: the key says \"c\", but a careful candidate chose \"b\"" in message


def test_the_solver_is_asked_for_every_defensible_option():
    prompt = solver_prompt(MockSection.LESEN_1, ExamLevel.B1)
    assert "EVERY option" in prompt and "less precise" in prompt and '["<option>", …]' in prompt


@pytest.mark.asyncio
async def test_an_ambiguous_item_is_repaired_before_the_teil_is_served(
    client, monkeypatch, fake_model, learner_openrouter_key  # noqa: F811
):
    repairs: list[str] = []
    original = fake_model.__call__

    async def recording(client_, **kwargs):
        if "disagreed on these items" in kwargs["messages"][1]["content"]:
            repairs.append(kwargs["messages"][1]["content"])
        return await original(client_, **kwargs)

    monkeypatch.setattr(calls, "complete_json", recording)
    await client.post("/api/mira/mock-exam/papers", json={"id": "p-amb", "mode": "practice", "sections": ["lesen_2"]})
    # Options are shuffled before the solver sees them: all three for item 7 always include the key.
    fake_model.solver_overrides = [{"7": ["a", "b", "c"]}]

    res = await client.post("/api/mira/mock-exam/papers/p-amb/sections/lesen_2/prepare")
    assert res.status_code == 200
    assert fake_model.calls == ["generate:lesen_2", "solve", "generate:lesen_2", "solve"]
    assert len(repairs) == 1 and "item 7: options" in repairs[0] and "make exactly one fit" in repairs[0]
