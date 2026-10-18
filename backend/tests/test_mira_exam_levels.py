"""Switching between B1 and B2 training changes the whole app; histories stay separate."""

import pytest

from app.services.live.prompts import b1_exam_session_config, live_session_config
from app.models.mira import ExamLevel
from app.services.exam.levels import normalize_exam_level


def test_unknown_or_missing_levels_are_b1():
    assert normalize_exam_level(None) == ExamLevel.B1
    assert normalize_exam_level("b2") == ExamLevel.B2
    assert normalize_exam_level("C1") == ExamLevel.B1


@pytest.mark.asyncio
async def test_switching_level_changes_scenarios_lesson_and_moves_the_exam_scenario(client):
    await client.post("/api/mira/scenarios/select/goethe_b1_praesentation")
    b1_ids = {s["id"] for s in (await client.get("/api/mira/scenarios")).json()}
    assert "goethe_b1_praesentation" in b1_ids and "telc_b2_praesentation" not in b1_ids
    assert (await client.get("/api/mira/lesson")).json()["level"] == "B1"

    switched = (await client.post("/api/mira/character", json={"exam_level": "B2"})).json()
    assert switched["exam_level"] == "B2"
    assert switched["active_scenario_id"] == "telc_b2_praesentation"
    scenarios = (await client.get("/api/mira/scenarios")).json()
    ids = {s["id"] for s in scenarios}
    assert {"telc_b2_praesentation", "telc_b2_diskussion", "telc_b2_problemloesung"} <= ids
    assert "goethe_b1_praesentation" not in ids
    assert "flat_hunting" in ids  # everyday scenarios stay at both levels
    assert next(s for s in scenarios if s["is_active"])["id"] == "telc_b2_praesentation"

    lesson = (await client.get("/api/mira/lesson")).json()
    assert lesson["level"] == "B2"
    first = lesson["exercises"][0]
    result = await client.post(
        "/api/mira/exercise", json={"exercise_id": first["id"], "student_answer": first["correct_answer"]}
    )
    assert result.json()["correct"] is True

    back = (await client.post("/api/mira/character", json={"exam_level": "B1"})).json()
    assert back["active_scenario_id"] == "goethe_b1_praesentation"


@pytest.mark.asyncio
async def test_rounds_and_reports_are_kept_per_level(client, monkeypatch):
    from app.core.config import settings

    round_body = {"teil": 2, "topic_title": "Wahlrecht ab 16?", "status": "ended", "revision": 1,
                  "turns": [{"role": "user", "content": "Ich bin dafür, weil Jugendliche mitbestimmen sollten.",
                             "turn_index": 1}]}
    await client.put("/api/mira/exam/sessions/b2-round", json={**round_body, "level": "B2"})
    await client.put("/api/mira/exam/sessions/b1-round", json=round_body)  # no level: B1

    assert [r["id"] for r in (await client.get("/api/mira/exam/sessions?level=B2")).json()] == ["b2-round"]
    assert [r["id"] for r in (await client.get("/api/mira/exam/sessions?level=B1")).json()] == ["b1-round"]
    assert len((await client.get("/api/mira/exam/sessions")).json()) == 2

    evaluation = {"teil": 2, "topic_title": "Wahlrecht ab 16?", "exam_level": "B2", "transcript": round_body["turns"]}
    report = (await client.post("/api/mira/exam/evaluate", json=evaluation)).json()
    history_b2 = (await client.get("/api/mira/exam/history?level=B2")).json()
    assert [h["id"] for h in history_b2] == [report["attempt_id"]]
    assert history_b2[0]["exam_level"] == "B2"
    assert (await client.get("/api/mira/exam/history?level=B1")).json() == []


def test_b2_exam_and_conversation_prompts():
    partner = b1_exam_session_config(
        "B1", "en", "partner", 1, "Beschreiben Sie einen akademischen Beruf Ihrer Wahl.", exam_level=ExamLevel.B2
    )["instructions"]
    assert "Eurasia" in partner and "without interruption" in partner
    assert "1B:" in partner and "1C:" in partner and "exactly ONE question" in partner
    assert "never move to the next stage on your own" in partner
    coffee = "Ich liebe meinen Coffee to Go. Kaufst du auch gern Kaffee unterwegs?"
    smalltalk = b1_exam_session_config("B1", "en", "partner", 2, coffee, exam_level=ExamLevel.B2)["instructions"]
    assert coffee in smalltalk and "Was machst du denn für deine Gesundheit?" in smalltalk
    assert "Say 'du'" in smalltalk
    coach = b1_exam_session_config("B1", "en", "teacher", 2, coffee, exam_level=ExamLevel.B2)
    assert "AI B2 exam-practice coach" in coach["instructions"]
    assert "Teil 2 small talk" in coach["instructions"]
    b1 = b1_exam_session_config("B1", "en", "partner", 1, None)["instructions"]
    assert "B1" in b1 and "B2" not in b1

    talk = live_session_config("A2", "en", "Alltag", "balanced", exam_level=ExamLevel.B2)["instructions"]
    assert "Training goal: B2" in talk


def test_b2_starter_names_the_b2_task_and_topic():
    from app.content import live_exam_prompts

    starter = live_exam_prompts.B2_PARTNER_STARTERS[1].format(
        topic="Beschreiben Sie ein Vorbild.", learner="Aylin", partner_input=""
    )
    assert "B2 speaking practice, Teil 1 'Über ein Thema sprechen'" in starter
    assert "Beschreiben Sie ein Vorbild." in starter
    assert "greet Aylin" in starter


def test_level_skills_need_the_learners_own_words_and_cover_the_whole_checklist():
    from app.schemas.exam import LevelSkillCheck
    from app.services.exam.evidence import validated_level_skills
    from app.content.levels import LEVEL_SKILLS

    transcript = [
        {"role": "teacher", "turn_index": 1, "content": "Wie siehst du das?"},
        {"role": "user", "turn_index": 2, "content": "Wenn ich mehr Zeit hätte, würde ich öfter reisen."},
        {"role": "user", "turn_index": 3, "content": "Das Haus wurde 1990 gebaut.", "edited": True},
    ]
    checks = [
        LevelSkillCheck(skill="konjunktiv ii (hypothese, wunsch, ratschlag)", status="used_correctly",
                        evidence_quote="Wenn ich mehr Zeit hätte, würde ich", turn_index=9, note="Gut."),
        # Only in an edited turn: not the learner's own unedited words.
        LevelSkillCheck(skill="Passiv (auch mit Modalverb)", status="used_correctly",
                        evidence_quote="wurde 1990 gebaut"),
        # Not on the checklist.
        LevelSkillCheck(skill="Plusquamperfekt", status="used_correctly", evidence_quote="hätte"),
    ]

    skills = validated_level_skills(checks, transcript, ExamLevel.B2)

    assert [s.skill for s in skills] == [spec["skill"] for spec in LEVEL_SKILLS[ExamLevel.B2]]
    by_name = {s.skill: s for s in skills}
    konjunktiv = by_name["Konjunktiv II (Hypothese, Wunsch, Ratschlag)"]
    assert konjunktiv.status == "used_correctly" and konjunktiv.turn_index == 2
    assert by_name["Passiv (auch mit Modalverb)"].status == "not_shown"
    assert all(s.status == "not_shown" for name, s in by_name.items() if name != konjunktiv.skill)


@pytest.mark.asyncio
async def test_b2_evaluation_judges_b2_skills_strictly_and_keeps_them_in_history(client, monkeypatch, learner_openrouter_key):
    import json

    import httpx

    from app.core.config import settings
    from app.schemas.exam import ExamEvaluationRequest
    from app.services.exam.fallback import deterministic_evaluation

    await client.post("/api/mira/profile", json={"display_name": "Aylin", "native_language": "tr"})
    request = {"teil": 2, "topic_title": "Vier-Tage-Woche bei vollem Gehalt?", "exam_level": "B2",
               "transcript": [{"role": "user", "turn_index": 1,
                               "content": "Zwar ist die Idee gut, aber die Firmen würden weniger verdienen."}]}
    draft = deterministic_evaluation(ExamEvaluationRequest(**request)).model_dump()
    for criterion in draft["criteria_scores"]:
        criterion.update(score=9, assessed=True)
    draft["level_skills"] = [{
        "skill": "Zweiteilige Konnektoren", "area": "grammar", "status": "used_correctly",
        "evidence_quote": "Zwar ist die Idee gut, aber", "turn_index": 1, "note": "Gut verbunden.",
    }]
    original_post = httpx.AsyncClient.post
    prompts = []

    async def fake_post(self, url, **kwargs):
        if str(url).endswith("/chat/completions"):
            prompts.append(kwargs["json"]["messages"][0]["content"])
            return httpx.Response(200, request=httpx.Request("POST", url), json={
                "choices": [{"message": {"content": json.dumps(draft)}}]})
        return await original_post(self, url, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    report = (await client.post("/api/mira/exam/evaluate", json=request)).json()

    prompt = prompts[0]
    assert "Score strictly against B2 expectations" in prompt
    assert "Zweiteilige Konnektoren" in prompt and "B2 SKILL PROFILE" in prompt
    assert "Aylin" in prompt and "Turkish" in prompt and "Sahil" not in prompt
    assert report["exam_level"] == "B2" and report["total_score"] == 45
    skills = {s["skill"]: s for s in report["level_skills"]}
    assert len(skills) == 9
    assert skills["Zweiteilige Konnektoren"]["status"] == "used_correctly"
    assert skills["Passiv (auch mit Modalverb)"]["status"] == "not_shown"
    assert any("B2-Struktur üben: Konjunktiv II" in step for step in report["next_session_plan"])
    assert any("Übe Teil 2 drei Minuten lang" in step for step in report["next_session_plan"])

    stored = (await client.get(f"/api/mira/exam/history/{report['attempt_id']}")).json()
    assert stored["exam_level"] == "B2"
    assert stored["level_skills"] == report["level_skills"]


@pytest.mark.asyncio
async def test_offline_b2_report_has_no_skill_verdicts_and_b2_redemittel(client, monkeypatch):
    from app.core.config import settings
    from app.content.exam_b2 import B2_EXAM_TOPICS

    report = (await client.post("/api/mira/exam/evaluate", json={
        "teil": 1, "topic_title": "Homeoffice", "exam_level": "B2",
        "transcript": [{"role": "user", "turn_index": 1, "content": "Ich möchte über Homeoffice sprechen."}],
    })).json()
    assert report["assessment_source"] == "limited"
    assert report["level_skills"] == []
    b2_phrases = {
        category["phrases"][0]
        for category in B2_EXAM_TOPICS["1"]["redemittel_categories"]
    }
    assert set(report["recommended_redemittel"]) <= b2_phrases
