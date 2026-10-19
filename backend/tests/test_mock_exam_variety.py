"""Later Teile of a paper avoid the people and towns of earlier ones; Sprachbausteine 2 what Teil 1 tested."""

import asyncio
import json

import pytest

from app.models.mock_exam import MockSection
from app.services.mock_exam import calls, sections
from app.services.mock_exam.variety import PaperContext, paper_context, structures_tested
from tests.test_mock_exam import VALID, content, fake_model, words  # noqa: F401 (fixture)


def lesen_1_with_people() -> dict:
    data = json.loads(json.dumps(VALID[MockSection.LESEN_1]))
    data["texts"][0]["text"] = words(50) + " Frau Kaya aus Freiburg und Herr Berger aus Deutschland eröffnen ein Café."
    return data


def sprachbausteine_1() -> dict:
    data = json.loads(json.dumps(VALID[MockSection.SPRACHBAUSTEINE_1]))
    data["text"] = words(140) + " Ich freue mich [21] die Einladung. " + " ".join(f"[{n}] weiter" for n in range(22, 31))
    data["gaps"][0] = {"options": ["über", "auf", "an"], "answer": "a", "explanation": ""}
    return data


def test_the_context_lists_surnames_towns_and_speakers_but_not_countries():
    hoeren = json.loads(json.dumps(VALID[MockSection.HOEREN_2]))
    others = [
        (MockSection.LESEN_1, content(MockSection.LESEN_1, lesen_1_with_people())),
        (MockSection.HOEREN_2, content(MockSection.HOEREN_2, hoeren)),  # speaker "Herr Weber"
    ]
    context = paper_context(MockSection.LESEN_3, others)
    assert context.people == ("Kaya", "Berger", "Weber") and context.places == ("Freiburg",)
    assert context.tested == ()
    assert paper_context(MockSection.LESEN_1, others[:1]) == PaperContext()  # a Teil never avoids itself


def test_sprachbausteine_2_learns_what_teil_1_tested():
    teil_1 = content(MockSection.SPRACHBAUSTEINE_1, sprachbausteine_1())
    assert structures_tested(teil_1)[0] == "Ich freue mich [über] die Einladung."
    context = paper_context(MockSection.SPRACHBAUSTEINE_2, [(MockSection.SPRACHBAUSTEINE_1, teil_1)])
    assert len(context.tested) == 10 and "Ich freue mich [über]" in context.prompt_lines()
    assert paper_context(MockSection.HOEREN_1, [(MockSection.SPRACHBAUSTEINE_1, teil_1)]).tested == ()


@pytest.mark.asyncio
async def test_a_later_teil_is_told_what_earlier_teile_used(
    client, monkeypatch, fake_model, learner_openrouter_key  # noqa: F811
):
    monkeypatch.setitem(VALID, MockSection.LESEN_1, lesen_1_with_people())
    monkeypatch.setitem(VALID, MockSection.SPRACHBAUSTEINE_1, sprachbausteine_1())
    prompts: dict[str, str] = {}
    original = fake_model.__call__

    async def recording(client_, **kwargs):
        system = kwargs["messages"][0]["content"]
        if "careful, highly proficient candidate" not in system:
            prompts[fake_model.section_of(system).value] = system
        return await original(client_, **kwargs)

    monkeypatch.setattr(calls, "complete_json", recording)
    teile = ["lesen_1", "sprachbausteine_1", "sprachbausteine_2"]
    await client.post("/api/mira/mock-exam/papers", json={"id": "p-var", "mode": "practice", "sections": teile})
    for teil in teile:
        assert (await client.post(f"/api/mira/mock-exam/papers/p-var/sections/{teil}/prepare")).status_code == 200

    assert "already use" not in prompts["lesen_1"]
    assert "choose different ones: Kaya, Berger" in prompts["sprachbausteine_1"] and "Freiburg" in prompts["sprachbausteine_1"]
    assert "Sprachbausteine Teil 1 already tested" not in prompts["sprachbausteine_1"]
    assert "Ich freue mich [über] die Einladung" in prompts["sprachbausteine_2"]


@pytest.mark.asyncio
async def test_sprachbausteine_2_waits_for_teil_1_only_while_it_is_written(monkeypatch):
    name = "p-wait:sprachbausteine_1"
    await sections._wait_while_written(name)  # nothing running: returns at once

    order: list[str] = []

    async def teil_1() -> None:
        async with sections._lock(name):
            await asyncio.sleep(0.05)
            order.append("teil 1 written")

    writing = asyncio.create_task(teil_1())
    await asyncio.sleep(0)
    await sections._wait_while_written(name)
    order.append("teil 2 starts")
    await writing
    assert order == ["teil 1 written", "teil 2 starts"]

    monkeypatch.setattr(sections, "WAIT_FOR_TEIL", 0.01)
    stuck = asyncio.Event()

    async def hanging() -> None:
        async with sections._lock(name):
            await stuck.wait()

    task = asyncio.create_task(hanging())
    await asyncio.sleep(0)
    await sections._wait_while_written(name)  # gives up instead of blocking Teil 2
    stuck.set()
    await task
