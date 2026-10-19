"""Modelltest quality checks beyond the format: stale years and copied wording."""

import json
from datetime import date

import pytest

from app.models.mira import ExamLevel
from app.models.mock_exam import MockSection
from app.services.mock_exam.checks import content_problem
from app.services.mock_exam.prompts import generation_prompt
from tests.test_mock_exam import VALID, content, words


def lesen_1_with(sentence: str):
    data = json.loads(json.dumps(VALID[MockSection.LESEN_1]))
    data["texts"][2]["text"] = f"{words(50)}. {sentence} {words(10, 'Ende')}"
    return content(MockSection.LESEN_1, data)


@pytest.mark.parametrize(
    "sentence",
    [
        "Die Regierung plant, den Plastikverbrauch bis 2025 weiter zu senken.",
        "Bis Ende 2024 sollen alle Busse elektrisch fahren.",
        "Ab 2025 gilt die neue Regel für alle Mieter.",
        "Im Jahr 2025 soll die Halle fertig sein.",
        "Die Stadt wird 2023 einen neuen Park eröffnen.",
    ],
)
def test_a_plan_or_deadline_in_a_past_year_is_rejected(sentence):
    problem = content_problem(MockSection.LESEN_1, ExamLevel.B1, lesen_1_with(sentence), 2026)
    assert problem is not None and "already past" in problem and "nächstes Jahr" in problem


@pytest.mark.parametrize(
    "sentence",
    [
        "Seit 2019 gibt es im Viertel einen Markt.",
        "Seit 2019 wird das Programm jedes Jahr angeboten.",
        "Im Jahr 2019 wurde die Brücke gebaut.",
        "Die Regierung plant, den Verbrauch bis 2028 zu senken.",
        "Bis 2026 sollen alle Busse elektrisch fahren.",  # the current year is not past
        "Der Verein hat 2021 rund 400 Mitglieder gehabt.",
    ],
)
def test_past_facts_and_future_plans_pass(sentence):
    assert content_problem(MockSection.LESEN_1, ExamLevel.B1, lesen_1_with(sentence), 2026) is None


def test_every_text_field_is_checked_and_without_a_year_nothing_is():
    data = json.loads(json.dumps(VALID[MockSection.HOEREN_3]))
    data["clips"][1]["lines"][0]["text"] += " Die Bahn plant, den Bahnhof bis 2024 umzubauen."
    hoeren = content(MockSection.HOEREN_3, data)
    assert "2024" in (content_problem(MockSection.HOEREN_3, ExamLevel.B1, hoeren, 2026) or "")
    assert content_problem(MockSection.HOEREN_3, ExamLevel.B1, hoeren) is None


def test_the_generator_is_told_the_date():
    prompt = generation_prompt(MockSection.LESEN_1, ExamLevel.B1, "Umwelt", "en", 0, date(2026, 10, 17))
    assert "Today is 17.10.2026" in prompt and "a year before 2026" in prompt
