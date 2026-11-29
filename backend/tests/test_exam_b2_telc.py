"""The standard telc B2 oral format next to the Eurasia one: scripts, prompts, pass mark."""

import pytest

from app.models.mira import ExamLevel
from app.services.exam.scoring import pass_mark, practice_grade_label
from app.services.exam.script import ScriptRun, build_script
from app.services.exam.topics import (
    EXAM_TOPICS,
    b2_format,
    b2_partner_input,
    is_telc_b2,
    level_redemittel,
    task_points,
)
from app.services.live.prompts import b1_exam_session_config, exam_starter

TELC_T1 = (
    "Berichten Sie von einer Reise oder einem längeren Aufenthalt in einer anderen Stadt oder einem anderen "
    "Land. Was haben Sie dort erlebt, was hat Sie überrascht und welche Erfahrungen nehmen Sie daraus mit?"
)
TELC_T2 = "Vier-Tage-Woche bei vollem Lohnausgleich"
TELC_T3 = "Internationaler Kulturabend"
EURASIA_T1 = "Beschreiben Sie, wie Sie sich ein gutes Studium vorstellen."


def test_the_format_follows_the_selected_topic():
    assert [b2_format(1, TELC_T1), b2_format(2, TELC_T2), b2_format(3, TELC_T3)] == ["telc"] * 3
    assert b2_format(1, EURASIA_T1) == "eurasia"
    assert b2_format(1, None) == "eurasia" and b2_format(2, "unknown") == "eurasia"
    assert is_telc_b2(ExamLevel.B2, 2, TELC_T2) and not is_telc_b2(ExamLevel.B1, 2, TELC_T2)
    assert b2_partner_input(TELC_T2)  # the Eurasia input cards still resolve (default card)


def test_task_points_use_the_telc_format_text_for_telc_topics():
    telc = task_points(2, TELC_T2, ExamLevel.B2)
    assert telc[0].startswith("Format: Ihr bekommt denselben kurzen Text")
    assert telc[1].startswith("Situation: Immer mehr Unternehmen")
    eurasia = task_points(1, EURASIA_T1, ExamLevel.B2)
    assert "1C" in eurasia[0] and "Eurasia" not in telc[0]
    assert level_redemittel(ExamLevel.B2, 2, TELC_T2)[0].startswith("In dem Text geht es")
    assert level_redemittel(ExamLevel.B2, 2, None) != level_redemittel(ExamLevel.B2, 2, TELC_T2)


def test_every_telc_teil_is_a_script_and_eurasia_teil1_still_has_none():
    assert build_script("B2", 1, EURASIA_T1, "Sahil") is None  # examiner stages (stages.py)
    for teil, topic in ((1, TELC_T1), (2, TELC_T2), (3, TELC_T3)):
        steps = build_script("B2", teil, topic, "Sahil")
        assert steps and all(step.label for step in steps)
    teil1 = build_script("B2", 1, TELC_T1, "Sahil")
    assert [step.label for step in teil1] == [
        "Dein Vortrag", "Mira fragt nach (1)", "Mira fragt nach (2)", "Miras Vortrag", "Du fragst Mira", "Rückfrage beantworten",
    ]
    assert teil1[0].min_words >= 100  # Mira stays silent during the talk
    assert "Sprechen Sie über eine wichtige Entscheidung" in teil1[3].cue  # her own talk: the next prompt
    assert TELC_T1 not in teil1[3].cue


def test_the_telc_talk_is_held_until_it_is_long_enough_then_mira_asks():
    run = ScriptRun(build_script("B2", 1, TELC_T1, "Sahil"), "Sahil")
    short = run.learner_turn("Ich war in Wien.")
    assert short.held and short.cue is None
    long_text = " ".join(["wort"] * 120)
    assert run.learner_turn(long_text).held  # long enough, but a pause never cuts a long talk off
    asked = run.learner_turn("Ich bin fertig.")
    assert not asked.held and "follow-up question" in asked.cue and asked.index == 1


def test_telc_discussion_takes_the_opposite_side_and_ends_with_a_synthesis():
    steps = build_script("B2", 2, TELC_T2, "Sahil")
    assert steps[0].min_words and "summarise" in steps[0].cue
    assert any("OPPOSITE" in step.cue for step in steps)
    assert "synthesis" in steps[-1].cue and "Productivität" not in steps[-1].cue
    assert "Erreichbarkeit" not in " ".join(step.cue for step in steps)  # only this task's aspects


def test_telc_planning_goes_through_the_points_to_negotiate():
    steps = build_script("B2", 3, TELC_T3, "Sahil")
    assert [step.label for step in steps[:5]] == [
        "Termin und Ort", "Programm und Aktivitäten (Musik, Vorträge, Spiele)", "Essen und Getränke",
        "Einladung und Werbung", "Aufgabenverteilung zwischen Ihnen beiden",
    ]


def _config(teil, topic):
    return b1_exam_session_config("B2", "de", "partner", teil, topic, exam_level=ExamLevel.B2)


def test_live_instructions_and_starters_follow_the_format():
    telc = _config(2, TELC_T2)
    eurasia = _config(2, "Ich liebe meinen Coffee to Go. Kaufst du auch gern Kaffee unterwegs?")
    assert "'Diskussion'" in telc["instructions"] and "Eurasia" not in telc["instructions"]
    assert "Eurasia" in eurasia["instructions"]
    assert "Stellen Sie ein Buch vor" not in telc["instructions"]
    teil1 = _config(1, TELC_T1)
    assert "candidate B" in teil1["instructions"] and "Prüferin" not in teil1["instructions"]
    assert "telc Teil 1" in exam_starter("partner", 1, "B2", TELC_T1, "Sahil")
    coach = exam_starter("teacher", 2, "B2", TELC_T2, "Sahil")
    assert "telc Teil 2 Diskussion" in coach


def test_the_telc_pass_mark_is_60_percent_and_eurasia_keeps_70():
    assert pass_mark(True) == (60, 45) and pass_mark(False) == (70, 53)
    assert practice_grade_label(45, 45) == "Persönliches Übungsziel erreicht"
    assert practice_grade_label(44, 45) == "Gute Grundlage"
    assert practice_grade_label(52) == "Gute Grundlage" and practice_grade_label(53) == "Persönliches Übungsziel erreicht"


@pytest.mark.parametrize("teil", [1, 2, 3])
def test_every_telc_item_has_what_its_script_needs(teil):
    from app.content.exam_b2 import B2_EXAM_TOPICS

    part = B2_EXAM_TOPICS[str(teil)]
    items = [item for item in (part.get("topics") or part["tasks"]) if item["variant"] == "telc"]
    assert len(items) >= 6
    for item in items:
        assert item["subpoints"] and len(set(item["subpoints"])) == len(item["subpoints"])
        assert build_script("B2", teil, item["title"], "Sahil")


def test_the_next_practice_step_follows_the_format():
    from app.schemas.exam import ExamEvaluationRequest, ExamEvaluationResponse
    from app.services.exam.practice_plan import build_next_session_plan

    def plan(topic, teil):
        request = ExamEvaluationRequest(teil=teil, topic_title=topic, transcript=[], exam_level=ExamLevel.B2)
        report = ExamEvaluationResponse.model_construct(
            corrections=[], delivery_observations=None, criteria_scores=[], mastery_checks=[], level_skills=[]
        )
        return " ".join(build_next_session_plan(request, report))

    assert "Verhandlungspunkt" in plan(TELC_T3, 3)
    assert "Verhandlungspunkt" not in plan("Eröffnungsveranstaltung einer internationalen Konferenz zum Thema „Nachhaltigkeit“", 3)


def test_a_hearing_check_does_not_start_the_follow_up_questions():
    run = ScriptRun(build_script("B2", 1, TELC_T1, "Sahil"), "Sahil")
    for text in ("Hallo Mira. Guten Tag.", "Hallo.", "Kannst du mich hören?", "Was haben wir diskutiert?"):
        run.learner_turn(text)
    assert run.index == 0 and run.talking
    assert run.finish_talk().cue and run.index == 0  # "Ich bin fertig" with nothing said


@pytest.mark.parametrize("level", ["B1", "B2"])
def test_every_part_of_every_format_has_step_by_step_instructions(level):
    for part in EXAM_TOPICS[ExamLevel(level)].values():
        views = [{**part, **override} for override in part.get("formats", {"": {}}).values()]
        for view in views:
            for key in {"briefing", "exam_briefing"} & set(view):
                assert view[key] and all(step["who"] in {"du", "mira", "beide"} and step["text"] for step in view[key])
            assert view["briefing"]
    assert all(part["formats"]["telc"]["exam_briefing"] for part in EXAM_TOPICS[ExamLevel.B2].values())
