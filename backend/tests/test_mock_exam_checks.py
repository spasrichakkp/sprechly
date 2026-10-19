"""Modelltest quality checks beyond the format: stale years and copied wording."""

import json
from datetime import date

import pytest

from app.models.mira import ExamLevel
from app.models.mock_exam import MockSection
from app.services.mock_exam.checks import content_problem
from app.services.mock_exam.copying import places, shared_run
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


# --- copied wording (audit evidence → rejected; a paraphrase → passes) ---------------------------

def data_of(section: MockSection) -> dict:
    return json.loads(json.dumps(VALID[section]))


def problem_of(section: MockSection, data: dict) -> str | None:
    return content_problem(section, ExamLevel.B1, content(section, data), 2026)


def test_shared_run_quotes_the_longest_copied_run_as_written():
    article = "Im Sommer, sagt Herr Kaya, trinkt er viel Wasser und macht öfter Pause."
    assert shared_run("Er trinkt viel Wasser und macht öfter Pause.", article, 5) == "viel Wasser und macht öfter Pause"
    # Punctuation does not break a run: "sagt Herr Kaya, trinkt er …" holds the whole option.
    assert shared_run("Herr Kaya trinkt er viel Wasser und macht öfter Pause", article, 5) == (
        "Herr Kaya trinkt er viel Wasser und macht öfter Pause"
    )
    assert shared_run("Er trinkt genug und ruht sich aus.", article, 5) is None
    assert shared_run("Ab 12,50 Euro pro Kurs", "Der Kurs kostet ab 12,50 Euro pro Kurs.", 5) == "Ab 12 50 Euro pro Kurs"


def test_places_know_cities_their_adjectives_and_skip_everyday_words():
    assert places("Die Münchner Verkehrsbetriebe und der Kanton St. Gallen") == {"München": "Münchner", "St. Gallen": "St. Gallen"}
    assert places("Neues aus Baden-Württemberg und Freiburg") == {"Baden-Württemberg": "Baden-Württemberg", "Freiburg": "Freiburg"}
    assert places("Gesundes Essen in der Halle, ein Zug und ein Hammer") == {}
    assert places("Göttinger Studenten") == {"Göttingen": "Göttinger"}


@pytest.mark.parametrize(
    ("headline", "rejected"),
    [
        ("Neue App für den ÖPNV in München startet im Herbst", True),
        ("Münchner Fahrgäste bekommen eine neue App", True),
        ("Fahrpläne bald auf dem Handy", False),
        ("Neue App für Fahrgäste in Berlin", False),  # a place the text does not name is a paraphrase
    ],
)
def test_lesen_1_headline_must_not_name_the_place_of_its_text(headline, rejected):
    data = data_of(MockSection.LESEN_1)
    data["texts"][0]["text"] = words(50) + " Ab Herbst können Fahrgäste in München Tickets mit einer App kaufen."
    data["headlines"][3] = headline  # text 1's answer is d
    problem = problem_of(MockSection.LESEN_1, data)
    assert (problem is not None and "text 1" in problem and "place" in problem) is rejected, problem


def test_a_distractor_headline_may_name_the_place():
    data = data_of(MockSection.LESEN_1)
    data["texts"][0]["text"] = words(50) + " In München gibt es eine neue App."
    data["headlines"][9] = "München baut eine neue U-Bahn"  # j is no text's answer
    assert problem_of(MockSection.LESEN_1, data) is None


ARTICLE = words(300) + " Im Sommer, sagt er, trinkt Herr Kaya viel Wasser und macht öfter Pause. " + words(40, "Satz")


@pytest.mark.parametrize(
    ("options", "fragment"),
    [
        (["trinkt viel Wasser und macht öfter Pause.", "arbeitet nur nachts.", "bleibt zu Hause."],
         "question 6: the correct option copies 'viel Wasser und macht öfter Pause'"),
        (["achtet darauf, genug zu trinken.", "trinkt Herr Kaya viel Wasser und macht öfter Pause.", "bleibt."],
         "question 6: a wrong option copies 'trinkt Herr Kaya viel Wasser und macht öfter Pause'"),
        (["achtet darauf, genug zu trinken.", "trinkt viel Wasser und arbeitet.", "bleibt zu Hause."], None),
    ],
)
def test_lesen_2_options_must_paraphrase_the_article(options, fragment):
    data = data_of(MockSection.LESEN_2)
    data["text"] = ARTICLE
    data["questions"][0].update(options=options, answer="a")
    problem = problem_of(MockSection.LESEN_2, data)
    assert (problem is None) if fragment is None else (problem is not None and fragment in problem), problem


AD = {"title": "Kochkurs für Anfänger", "text": "Jeden Dienstagabend in München kochen wir gemeinsam einfache "
      "Gerichte aus aller Welt. Kosten: 15 Euro pro Abend, alle Zutaten inklusive. Anmeldung per E-Mail."}


@pytest.mark.parametrize(
    ("situation", "fragment"),
    [
        ("Frau Weber sucht einen Kochkurs für Anfänger.", "situation 11: repeats 'Kochkurs für Anfänger'"),
        ("Frau Weber will kochen lernen, der Kurs soll jeden Dienstagabend in München sein.",
         "situation 11: copies 'jeden Dienstagabend in München'"),
        ("Frau Weber kann noch nicht kochen und hat nur dienstags nach der Arbeit Zeit.", None),
    ],
)
def test_lesen_3_situation_must_not_copy_its_ad(situation, fragment):
    data = data_of(MockSection.LESEN_3)
    data["ads"][0] = AD
    data["situations"][0].update(text=situation, answer="a")
    problem = problem_of(MockSection.LESEN_3, data)
    assert (problem is None) if fragment is None else (problem is not None and fragment in problem), problem


@pytest.mark.parametrize(
    ("statement", "rejected"),
    [
        ("Immer weniger Menschen nehmen im Supermarkt eine Plastiktüte.", True),
        ("Kunden kaufen seltener Tüten aus Plastik.", False),
    ],
)
def test_hoeren_statement_must_not_copy_its_recording(statement, rejected):
    data = data_of(MockSection.HOEREN_1)
    data["clips"][2]["lines"][0]["text"] = words(45) + " Immer weniger Menschen nehmen im Supermarkt eine Plastiktüte mit."
    data["statements"][2]["text"] = statement
    problem = problem_of(MockSection.HOEREN_1, data)
    assert (problem is not None and "statement 43: copies" in problem) is rejected, problem

    interview = data_of(MockSection.HOEREN_2)
    interview["clips"][0]["lines"][5]["text"] += " Immer weniger Menschen nehmen im Supermarkt eine Plastiktüte mit."
    interview["statements"][7]["text"] = statement
    problem = problem_of(MockSection.HOEREN_2, interview)
    assert (problem is not None and "statement 53: copies" in problem) is rejected, problem


# --- generation rules from the audit ---------------------------------------------------------------

def prompt_for(section: MockSection) -> str:
    return generation_prompt(section, ExamLevel.B1, "Freizeit", "en", 1, date(2026, 10, 17))


@pytest.mark.parametrize(
    ("section", "phrases"),
    [
        (MockSection.LESEN_1, ["not even a vaguer or less precise one", "No twin pairs"]),
        (MockSection.LESEN_2, ["paraphrase the text", "never put the paragraph's key words into the question"]),
        (MockSection.HOEREN_1, ["never about a single number, date or detail", "never copy a phrase"]),
        (MockSection.SPRACHBAUSTEINE_1, ["not selbst/selber", "coherent from greeting to closing",
                                         "real expectation in the sentence that is contradicted"]),
        (MockSection.SCHREIBEN, ["consistent with the stimulus", "at least three are concrete content points",
                                 "at most one is a general point"]),
    ],
)
def test_generation_prompts_carry_the_audit_rules(section, phrases):
    prompt = prompt_for(section)
    for phrase in phrases:
        assert phrase in prompt, phrase
    assert "Never reject an option with a rule the sentence already meets" in prompt


def test_schreiben_prompt_no_longer_suggests_a_meta_leitpunkt():
    assert "Grund für Ihr Schreiben" not in prompt_for(MockSection.SCHREIBEN)


def test_b2_schreiben_prompt_asks_for_two_e_mails_with_instruction_leitpunkte():
    prompt = generation_prompt(MockSection.SCHREIBEN, ExamLevel.B2, "Konsum", "en", 0, date(2026, 10, 17))
    assert "task A asks for information, task B is a complaint" in prompt
    assert "'Beschreiben Sie, …'" in prompt and "the learner will treat three of them" in prompt
    assert "consistent with the stimulus" in prompt and "Ratenzahlung" not in prompt  # the B1 example stays B1
