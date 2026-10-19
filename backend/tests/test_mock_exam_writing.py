"""Schriftlicher Ausdruck: the telc B1 rating scheme (points, bonus, criterion I) and old reports."""

import json

import pytest

from app.content.telc_written import instruction_for
from app.models.mira import ExamLevel
from app.models.mock_exam import MockSection
from app.schemas.mock_exam import (
    WritingCriterionGrade,
    WritingEvaluationReply,
    WritingReport,
    WritingTask,
)
from app.services.mock_exam.scoring import leitpunkte_grade, writing_points
from app.services.mock_exam.writing import _report, evaluation_prompt
from tests.test_mock_exam import VALID, fake_model, words  # noqa: F401 (fixture)
from tests.test_mock_exam_export import readable_pdf  # noqa: F401 (fixture)

CRITERIA = ("leitpunkte", "kommunikative_gestaltung", "formale_richtigkeit")


def grades(i: str, ii: str, iii: str) -> list[WritingCriterionGrade]:
    return [WritingCriterionGrade(criterion=c, grade=g) for c, g in zip(CRITERIA, (i, ii, iii), strict=True)]


@pytest.mark.parametrize(
    ("i", "ii", "iii", "bonus", "points"),
    [
        ("B", "B", "C", (False, False), 21),
        ("A", "A", "A", (False, False), 45),
        ("A", "A", "A", (True, True), 45),  # full points: no bonus
        ("A", "A", "B", (True, True), 45),  # 13 + 2 = 15, the cap
        ("A", "B", "B", (True, True), 39),  # (11 + 2) × 3
        ("A", "B", "B", (True, False), 36),
        ("A", "A", "C", (True, True), 33),  # any C: bonus ignored
        ("C", "A", "A", (True, True), 33),
        ("D", "A", "A", (False, False), 0),  # I = D
        ("A", "A", "D", (False, False), 0),  # III = D
        ("A", "D", "A", (True, True), 30),  # II = D alone: (5 + 0 + 5) × 3, no bonus
    ],
)
def test_b1_writing_points_follow_the_telc_scheme(i, ii, iii, bonus, points):
    variety, scope = bonus
    assert writing_points(grades(i, ii, iii), ExamLevel.B1, bonus_variety=variety, bonus_scope=scope) == points


@pytest.mark.parametrize(
    ("i", "ii", "iii", "points"),
    [
        ("A", "A", "A", 45),
        ("B", "B", "C", 21),
        ("D", "B", "B", 18),  # telc B2 (2020): I = D still rates II and III
        ("A", "A", "D", 30),  # … and III = D does not cancel I and II
        ("D", "D", "D", 0),  # off topic
    ],
)
def test_b2_writing_points_follow_the_telc_b2_scheme(i, ii, iii, points):
    assert writing_points(grades(i, ii, iii), ExamLevel.B2) == points
    assert writing_points(grades(i, ii, iii), ExamLevel.B2, bonus_variety=True, bonus_scope=True) == points


@pytest.mark.parametrize(("covered", "grade"), [(4, "A"), (3, "B"), (2, "C"), (1, "D"), (0, "D")])
def test_b1_criterion_one_counts_all_four_leitpunkte(covered, grade):
    covered_list = [True] * covered + [False] * (4 - covered)
    assert leitpunkte_grade(covered_list, ExamLevel.B1) == grade
    assert leitpunkte_grade(covered_list, ExamLevel.B1, own_aspect=True) == grade  # no own aspect at B1


@pytest.mark.parametrize(
    ("covered", "own_aspect", "grade"),
    [(4, False, "A"), (3, False, "A"), (2, True, "A"), (3, True, "A"), (2, False, "B"), (1, True, "B"),
     (1, False, "C"), (0, True, "C"), (0, False, "D")],
)
def test_b2_criterion_one_counts_three_leitpunkte_or_two_and_an_own_aspect(covered, own_aspect, grade):
    assert leitpunkte_grade([True] * covered + [False] * (4 - covered), ExamLevel.B2, own_aspect) == grade


def _reply(covered: int, i: str = "B", iii: str = "B", **flags: bool) -> WritingEvaluationReply:
    return WritingEvaluationReply(
        criteria=[c.model_dump() for c in grades(i, "A", iii)],
        leitpunkte_covered=[True] * covered + [False] * (4 - covered),
        **flags,
    )


def test_b1_report_takes_criterion_one_from_the_leitpunkte_and_keeps_the_comment():
    reply = _reply(4, i="B")
    reply.criteria[0].comment = "Punkt 3 nur kurz."
    report = _report(reply, "Liebe Frau Beck", ExamLevel.B1)
    assert report.criteria[0]["grade"] == "A" and report.criteria[0]["comment"] == "Punkt 3 nur kurz."
    assert report.score == (5 + 5 + 3) * 3


def test_b1_report_stores_a_bonus_only_when_it_counted():
    awarded = _report(_reply(4, iii="B", bonus_variety=True, bonus_scope=True), "x", ExamLevel.B1)
    assert awarded.bonus_variety and awarded.bonus_scope and awarded.score == 45
    ignored = _report(_reply(4, iii="C", bonus_variety=True, bonus_scope=True), "x", ExamLevel.B1)
    assert not ignored.bonus_variety and not ignored.bonus_scope and ignored.score == (5 + 5 + 1) * 3


def test_b2_report_counts_an_own_aspect_and_never_gives_a_bonus():
    report = _report(_reply(2, i="C", own_aspect=True, bonus_variety=True), "x", ExamLevel.B2)
    assert report.criteria[0]["grade"] == "A" and report.criteria[0]["title"] == "I. Aufgabenbewältigung"
    assert report.own_aspect and not report.bonus_variety and report.score == (5 + 5 + 3) * 3
    no_point = _report(_reply(0, i="B", iii="D"), "x", ExamLevel.B2)
    assert [c["grade"] for c in no_point.criteria] == ["D", "A", "D"] and no_point.score == 15


def test_an_off_topic_text_gets_d_everywhere():
    for level in ExamLevel:
        report = _report(_reply(4, i="A", iii="A", off_topic=True, own_aspect=True), "x", level)
        assert [c["grade"] for c in report.criteria] == ["D", "D", "D"] and report.score == 0
        assert report.off_topic and not report.own_aspect


def test_a_report_saved_before_bonus_points_still_loads():
    old = {
        "assessed": True, "score": 27.0, "max_score": 45.0,
        "criteria": [{"criterion": "leitpunkte", "grade": "A", "comment": "", "title": "I."}],
        "leitpunkte_covered": [True, True, True, True], "corrections": [], "summary": "Gut.",
        "improved_version": "", "word_count": 90, "message": "",
    }
    report = WritingReport.model_validate_json(json.dumps(old))
    assert report.score == 27.0 and report.bonus_variety is False and report.bonus_scope is False
    assert report.own_aspect is False and report.off_topic is False
    assert WritingEvaluationReply.model_validate({
        "criteria": [c.model_dump() for c in grades("A", "A", "A")], "leitpunkte_covered": [True] * 4,
    }).bonus_scope is False


TASK = WritingTask(
    title="Gitarrenkurs", situation="Die Musikschule hat Ihre Anmeldung bestätigt.", task="Schreiben Sie der Lehrerin.",
    leitpunkte=["Ratenzahlung", "Instrument", "Parkplatz", "erste Stunde verpasst"], formality="halbformell",
)


def test_b1_rater_prompt_follows_the_telc_b1_criteria():
    prompt = evaluation_prompt(ExamLevel.B1, TASK, "en")
    assert "Expected length" not in prompt and "words" not in prompt.split("Rules:")[0]  # telc B1 sets no length
    assert "adequately in content" in prompt and "Ich habe eine Gitarre gekauft" in prompt  # covered, not mentioned
    assert "date line" in prompt and "'Liebe Frau …' and 'Sehr geehrte Frau …'" in prompt
    assert "SAME meaning" in prompt and '"bonus_variety": bool' in prompt
    assert "errors at central points that considerably impair understanding" in prompt


def test_b2_rater_prompt_follows_the_telc_b2_criteria():
    prompt = evaluation_prompt(ExamLevel.B2, TASK, "en")
    assert "Expected length: at least 150 words" in prompt and "bonus" not in prompt
    assert "three of the four Leitpunkte, or two and one further aspect" in prompt
    assert "more than one single complex sentence" in prompt and '"own_aspect": bool, "off_topic": bool' in prompt
    assert "I. Aufgabenbewältigung" in prompt and "upper range of B2" in prompt
    assert "missing Betreff" in prompt and "date are not required" in prompt and "Betreff line" in prompt
    assert "SAME meaning" in prompt


def test_schreiben_instructions_name_what_telc_asks_for_at_each_level():
    b1 = instruction_for(MockSection.SCHREIBEN, ExamLevel.B1)
    assert "Wörter" not in b1 and all(word in b1 for word in ("vier Leitpunkte", "Reihenfolge", "Datum", "Anrede", "Schluss"))
    b2 = instruction_for(MockSection.SCHREIBEN, ExamLevel.B2)
    assert all(word in b2 for word in ("E-Mail", "150 Wörtern", "drei der vier Leitpunkte", "Aspekt Ihrer Wahl", "Betreff"))
    assert "Brief" not in b2 and "alle Leitpunkte" not in b2


@pytest.mark.asyncio
async def test_a_b2_paper_asks_for_an_e_mail_and_rates_it_by_the_b2_scheme(
    client, monkeypatch, fake_model, learner_openrouter_key, readable_pdf  # noqa: F811
):
    task = {**VALID[MockSection.SCHREIBEN]["tasks"][0], "formality": "halbformell"}
    monkeypatch.setitem(VALID, MockSection.SCHREIBEN, {"tasks": [task, {**task, "title": "Beschwerde"}]})
    await client.post("/api/mira/character", json={"exam_level": "B2"})
    await client.post("/api/mira/mock-exam/papers", json={"id": "p-b2-write", "mode": "practice", "sections": ["schreiben"]})
    view = (await client.post("/api/mira/mock-exam/papers/p-b2-write/sections/schreiben/prepare")).json()
    assert view["content"]["form"] == "email" and view["content"]["min_words"] == 150
    assert view["content"]["leitpunkte_rule"].startswith("Bearbeiten Sie drei der Punkte")

    pdf = (await client.get("/api/mira/mock-exam/papers/p-b2-write/export/pdf")).content
    assert b"Betreff, Anrede und Gru" in pdf and b"Bearbeiten Sie drei der Punkte" in pdf and b"Ziel: etwa 150" in pdf

    text = "Betreff: Anfrage\n\nSehr geehrte Damen und Herren, ich habe gegeht " + words(160, "und")
    result = (await client.post("/api/mira/mock-exam/papers/p-b2-write/submit", json={
        "sections": ["schreiben"], "answers": {"schreiben": {"revision": 1, "answers": {"task": "B", "text": text}}},
    })).json()
    report = result["sections"][0]["writing"]
    # The fake rater marks three Leitpunkte: enough for A at B2 (it would be B at B1).
    assert [c["grade"] for c in report["criteria"]] == ["A", "B", "C"]
    assert report["criteria"][0]["title"] == "I. Aufgabenbewältigung" and report["score"] == (5 + 3 + 1) * 3
