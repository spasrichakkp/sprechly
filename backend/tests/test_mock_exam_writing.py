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


def test_b2_writing_points_are_unchanged():
    assert writing_points(grades("A", "A", "D"), ExamLevel.B2) == (5 + 5 + 0) * 3
    assert writing_points(grades("D", "A", "A"), ExamLevel.B2) == 0
    assert writing_points(grades("A", "B", "B"), ExamLevel.B2, bonus_variety=True, bonus_scope=True) == 33


@pytest.mark.parametrize(("covered", "grade"), [(4, "A"), (3, "B"), (2, "C"), (1, "D"), (0, "D")])
def test_criterion_one_counts_the_leitpunkte(covered, grade):
    assert leitpunkte_grade([True] * covered + [False] * (4 - covered)) == grade


def _reply(covered: int, i: str = "B", iii: str = "B", **bonus: bool) -> WritingEvaluationReply:
    return WritingEvaluationReply(
        criteria=[c.model_dump() for c in grades(i, "A", iii)],
        leitpunkte_covered=[True] * covered + [False] * (4 - covered),
        **bonus,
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


def test_b2_report_keeps_the_model_grades_and_never_a_bonus():
    report = _report(_reply(4, i="B", bonus_variety=True), "x", ExamLevel.B2)
    assert report.criteria[0]["grade"] == "B" and not report.bonus_variety
    assert report.score == (3 + 5 + 3) * 3


def test_a_report_saved_before_bonus_points_still_loads():
    old = {
        "assessed": True, "score": 27.0, "max_score": 45.0,
        "criteria": [{"criterion": "leitpunkte", "grade": "A", "comment": "", "title": "I."}],
        "leitpunkte_covered": [True, True, True, True], "corrections": [], "summary": "Gut.",
        "improved_version": "", "word_count": 90, "message": "",
    }
    report = WritingReport.model_validate_json(json.dumps(old))
    assert report.score == 27.0 and report.bonus_variety is False and report.bonus_scope is False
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


def test_b2_rater_prompt_keeps_its_length_and_has_no_bonus():
    prompt = evaluation_prompt(ExamLevel.B2, TASK, "en")
    assert "Expected length: at least about 150 words" in prompt and "bonus" not in prompt


def test_b1_schreiben_instruction_has_no_word_count_but_names_what_telc_asks_for():
    b1 = instruction_for(MockSection.SCHREIBEN, ExamLevel.B1)
    assert "Wörter" not in b1 and all(word in b1 for word in ("vier Leitpunkte", "Reihenfolge", "Datum", "Anrede", "Schluss"))
    assert "150 Wörter" in instruction_for(MockSection.SCHREIBEN, ExamLevel.B2)
