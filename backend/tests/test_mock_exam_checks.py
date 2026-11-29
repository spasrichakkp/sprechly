"""Modelltest quality checks beyond the format: stale years and copied wording."""

import json
from datetime import date

import pytest

from app.content.telc_written import GENERATION
from app.models.mira import ExamLevel
from app.models.mock_exam import MockSection
from app.schemas.mock_exam import (
    Lesen1Text,
    Lesen2Content,
    Lesen3Ad,
    Sprachbausteine1Content,
    Sprachbausteine2Content,
)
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
    assert "task A asks for information or applies" in prompt and "task B is a complaint" in prompt
    assert "'Beschreiben Sie, …'" in prompt and "the learner will treat three of them" in prompt
    assert "consistent with the stimulus" in prompt and "Ratenzahlung" not in prompt  # the B1 example stays B1


def test_b2_teile_get_the_telc_b2_rules_and_lengths_and_b1_does_not():
    def prompt(section, level):
        return generation_prompt(section, level, "Arbeit", "en", 1, date(2026, 10, 17))

    # Lengths as in telc's Übungstest 1 Deutsch B2.
    for section, length in ((MockSection.LESEN_1, "180–260"), (MockSection.LESEN_2, "550–700"),
                            (MockSection.LESEN_3, "65–100"), (MockSection.SPRACHBAUSTEINE_1, "200–250"),
                            (MockSection.SPRACHBAUSTEINE_2, "300–360"), (MockSection.HOEREN_2, "700–850")):
        assert f"{length} words" in prompt(section, ExamLevel.B2)
    assert "cause and effect" in prompt(MockSection.LESEN_2, ExamLevel.B2)
    assert "differ only in details" in prompt(MockSection.LESEN_3, ExamLevel.B2)
    assert "Nomen-Verb-Verbindungen" in prompt(MockSection.SPRACHBAUSTEINE_2, ExamLevel.B2)
    assert "paraphrases the news item" in prompt(MockSection.HOEREN_1, ExamLevel.B2)
    for section in (MockSection.LESEN_2, MockSection.HOEREN_1, MockSection.SPRACHBAUSTEINE_2):
        assert "cause and effect" not in prompt(section, ExamLevel.B1)
        assert "paraphrases the news item" not in prompt(section, ExamLevel.B1)


def test_only_b2_sets_its_distractors_close_to_the_key():
    def prompt(section, level):
        return generation_prompt(section, level, "Arbeit", "en", 1, date(2026, 10, 17))

    assert "Near misses" in prompt(MockSection.LESEN_1, ExamLevel.B2)
    assert "No twin pairs" not in prompt(MockSection.LESEN_1, ExamLevel.B2)
    assert "No twin pairs" in prompt(MockSection.LESEN_1, ExamLevel.B1)
    assert "look like candidates" in prompt(MockSection.SPRACHBAUSTEINE_2, ExamLevel.B2)
    assert "wrong word class" not in prompt(MockSection.SPRACHBAUSTEINE_2, ExamLevel.B2)
    assert "wrong word class" in prompt(MockSection.SPRACHBAUSTEINE_2, ExamLevel.B1)


def _lesen_2(words: int, wrong: list[str]) -> Lesen2Content:
    questions = [
        {"stem": f"Frage {i}", "answer": "abc"[i % 3], "explanation": "e", "evidence": "x",
         "options": ["die richtige Aussage" if k == i % 3 else f"{wrong[(2 * i + k) % len(wrong)]} falsch {i}{k}"
                     for k in range(3)]}
        for i in range(5)
    ]
    return Lesen2Content.model_validate({"title": "Titel", "text": "Wort " * words, "questions": questions})


def test_b2_rejects_a_short_article_and_wrong_options_that_give_themselves_away():
    plain = ["Die Studie nennt", "Die Autorin meint"]
    assert content_problem(MockSection.LESEN_2, ExamLevel.B2, _lesen_2(560, plain), 2026) is None
    short = content_problem(MockSection.LESEN_2, ExamLevel.B2, _lesen_2(420, plain), 2026)
    assert short == "the article has 420 words; write 550–700 words (add at least 130)"

    extreme = ["Er ist vollständig", "Alle Hochschulen sind", "Das ist grundsätzlich", "Es ist überhaupt nicht"]
    problem = content_problem(MockSection.LESEN_2, ExamLevel.B2, _lesen_2(560, extreme), 2026)
    assert "give themselves away" in problem
    # B1 keeps its looser bounds and has no such rule.
    assert content_problem(MockSection.LESEN_2, ExamLevel.B1, _lesen_2(300, extreme), 2026) is None


def test_a_usable_teil_may_miss_a_length_or_style_target_but_never_the_format():
    extreme = ["Er ist vollständig", "Alle Hochschulen sind", "Das ist grundsätzlich", "Es ist überhaupt nicht"]
    plain = ["Die Studie nennt", "Die Autorin meint"]
    for teil in (_lesen_2(420, plain), _lesen_2(560, extreme)):  # a little short; options given away
        assert content_problem(MockSection.LESEN_2, ExamLevel.B2, teil, 2026)
        assert content_problem(MockSection.LESEN_2, ExamLevel.B2, teil, 2026, strict=False) is None
    stub = content_problem(MockSection.LESEN_2, ExamLevel.B2, _lesen_2(200, plain), 2026, strict=False)
    assert stub.startswith("the article has 200 words")
    four = _lesen_2(560, plain)
    four.questions.pop()
    assert content_problem(MockSection.LESEN_2, ExamLevel.B2, four, 2026, strict=False).startswith("questions")


def test_every_short_text_is_named_at_once():
    data = json.loads(json.dumps(VALID[MockSection.LESEN_1]))
    for number, text in enumerate(data["texts"], start=1):
        text["text"] = words(200 if number > 2 else 100)
    problem = content_problem(MockSection.LESEN_1, ExamLevel.B2, content(MockSection.LESEN_1, data))
    assert "text 1 has 100 words" in problem and "text 2 has 100 words" in problem and "text 3" not in problem


def test_the_plain_rewrite_keeps_the_b2_lengths_but_drops_the_traps():
    def prompt(section, traps):
        return generation_prompt(section, ExamLevel.B2, "Arbeit", "en", 1, date(2026, 10, 17), traps=traps)

    for section, trap in ((MockSection.LESEN_1, "Near misses"), (MockSection.SPRACHBAUSTEINE_1, "look alike"),
                          (MockSection.HOEREN_2, "partly right")):
        assert trap in prompt(section, True) and trap not in prompt(section, False)
    assert "180–260 words (aim for 220; at least 13 full sentences)" in prompt(MockSection.LESEN_1, False)


@pytest.mark.parametrize("level", list(ExamLevel))
def test_the_schema_takes_every_text_the_length_check_allows(level):
    """A 1,500-character ceiling once rejected Lesen 1 texts of the very length the prompt asked for."""
    fields = {
        MockSection.LESEN_1: Lesen1Text, MockSection.LESEN_2: Lesen2Content, MockSection.LESEN_3: Lesen3Ad,
        MockSection.SPRACHBAUSTEINE_1: Sprachbausteine1Content, MockSection.SPRACHBAUSTEINE_2: Sprachbausteine2Content,
    }
    for section, model in fields.items():
        longest = GENERATION[level][section]["words"][1] * 1.4
        ceiling = next(item.max_length for item in model.model_fields["text"].metadata if hasattr(item, "max_length"))
        assert ceiling >= longest * 8, (section, ceiling)  # German: about 7–8 characters per word
