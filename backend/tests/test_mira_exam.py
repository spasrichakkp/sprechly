"""Tests for B1 Telc & Eurasia Institute Exam Simulation and Evaluation."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.models.mira import MiraLearningEvidenceKind, MiraMistake, MiraMistakeEvidence
from app.routers.mira_exam import (
    ExamEvaluationRequest,
    ExamLearningTarget,
    MasteryTargetCheck,
    _deterministic_evaluation,
    _mastery_progress,
    _task_expectations,
    _validated_mastery_checks,
)
from app.routers.mira_live import b1_exam_session_config


@pytest.mark.asyncio
async def test_get_exam_topics():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/api/mira/exam/topics")
        assert res.status_code == 200
        data = res.json()
        assert "1" in data or 1 in data
        assert "2" in data or 2 in data
        assert "3" in data or 3 in data

        # Teil 1 duration & redemittel
        t1 = data.get("1") or data.get(1)
        assert t1["duration_seconds"] == 120
        assert "redemittel_categories" in t1
        assert len(t1["redemittel_categories"]) >= 4
        # Teil 2 duration & redemittel
        t2 = data.get("2") or data.get(2)
        assert t2["duration_seconds"] == 300
        assert "redemittel_categories" in t2
        assert len(t2["redemittel_categories"]) >= 4
        # Teil 3 duration & redemittel
        t3 = data.get("3") or data.get(3)
        assert t3["duration_seconds"] == 360
        assert "redemittel_categories" in t3
        assert len(t3["redemittel_categories"]) >= 4


@pytest.mark.asyncio
async def test_evaluate_exam_turn(client):
    req_payload = {
        "teil": 1,
        "topic_title": "Teil 1: Kontaktaufnahme",
        "transcript": [
            {"role": "teacher", "content": "Hallo! Wie heißt du und woher kommst du?", "turn_index": 1, "timestamp": "2026-09-20T11:00:00Z"},
            {"role": "user", "content": "Ich heiße Sahil und ich komme aus Indien. Ich wohne hier seit zwei Monate.", "turn_index": 2, "timestamp": "2026-09-20T11:00:10Z"},
            {"role": "teacher", "content": "Schön! Was machst du beruflich in Deutschland?", "turn_index": 3, "timestamp": "2026-09-20T11:00:20Z"},
            {"role": "user", "content": "Gestern habe ich gearbeitet, weil ich bin nach Berlin für die Arbeit gekommen.", "turn_index": 4, "timestamp": "2026-09-20T11:00:30Z"}
        ],
        "learner_level": "B1",
        "exam_mode": "partner"
    }
    res = await client.post("/api/mira/exam/evaluate", json=req_payload)
    assert res.status_code == 200
    data = res.json()
    assert data["teil"] == 1
    assert data["attempt_id"] is not None
    assert data["next_session_plan"]
    assert any("Teil 1 erneut zwei Minuten" in step for step in data["next_session_plan"])
    assert 0 <= data["total_score"] <= 75
    assert len(data["criteria_scores"]) == 5
    assert len(data["line_by_line"]) == 2  # Exactly 2 user turns evaluated line by line

    # Check Fair & Square line-by-line breakdown
    line1 = data["line_by_line"][0]
    assert line1["turn_index"] == 2
    assert "Ich heiße Sahil" in line1["spoken_text"]
    assert line1["verdict"] in ["correct", "acceptable_variation", "needs_correction"]
    assert line1["rubric_note"] is not None

    # Check comparison with previous (first attempt has has_previous=False)
    assert "comparison_with_previous" in data
    assert data["comparison_with_previous"]["has_previous"] is False

    # Second evaluation to test comparison with previous
    res2 = await client.post("/api/mira/exam/evaluate", json=req_payload)
    assert res2.status_code == 200
    data2 = res2.json()
    assert data2["comparison_with_previous"]["has_previous"] is True
    assert data2["comparison_with_previous"]["previous_attempt_id"] == data["attempt_id"]

    # Test history endpoint
    hist_res = await client.get("/api/mira/exam/history?teil=1")
    assert hist_res.status_code == 200
    history = hist_res.json()
    assert len(history) == 2
    assert history[0]["teil"] == 1
    assert history[0]["total_score"] == data2["total_score"]

    # Test attempt detail endpoint
    detail_res = await client.get(f"/api/mira/exam/history/{data['attempt_id']}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["attempt_id"] == data["attempt_id"]
    assert len(detail["line_by_line"]) == 2


def test_b1_exam_session_config_partner():
    cfg1 = b1_exam_session_config("B1", "en", "partner", 1, None)
    assert "EXAM SPEAKING PARTNER" in cfg1["instructions"]
    assert "complete sentences" in cfg1["instructions"]
    assert "exactly ONE question at a time" in cfg1["instructions"]
    assert "Do not correct grammar" in cfg1["instructions"]

    cfg2 = b1_exam_session_config("B1", "en", "partner", 2, "Wohnen in der Stadt")
    assert "Teil 2" in cfg2["instructions"]
    assert "Wohnen in der Stadt" in cfg2["instructions"]
    assert "reason" in cfg2["instructions"]
    assert "Do not agree automatically" in cfg2["instructions"]

    cfg3 = b1_exam_session_config("B1", "en", "partner", 3, "Abschiedsfeier")
    assert "Teil 3" in cfg3["instructions"]
    assert "Abschiedsfeier" in cfg3["instructions"]
    assert "realistic constraint" in cfg3["instructions"]
    assert "confirm the shared plan" in cfg3["instructions"]


def test_b1_exam_session_config_teacher():
    cfg = b1_exam_session_config("B1", "en", "teacher", 2, "Verkehrsmittel")
    assert "AI B1 exam-practice coach" in cfg["instructions"]
    assert "one opinion first" in cfg["instructions"]
    assert "reason or personal example" in cfg["instructions"]
    assert "gentle, patient teacher" in cfg["instructions"]
    assert "only in the end-of-task evaluation" in cfg["instructions"]
    assert "unexpected but fair B1 follow-up" in cfg["instructions"]
    assert "Never repeat introductions" in cfg["instructions"]


def test_b1_teacher_recycles_one_unresolved_target_without_interrupting():
    target = {
        "previous_form": "Ich wohne hier seit zwei Monate.",
        "target_form": "Ich wohne hier seit zwei Monaten.",
        "focus": "Zeitangabe im Dativ",
    }
    teacher = b1_exam_session_config(
        "B1", "en", "teacher", 1, "Kontaktaufnahme", review_targets=[target]
    )["instructions"]
    partner = b1_exam_session_config(
        "B1", "en", "partner", 1, "Kontaktaufnahme", review_targets=[target]
    )["instructions"]

    assert "quietly recycle at most one" in teacher.lower()
    assert "Ich wohne hier seit zwei Monaten." in teacher
    assert "do not interrupt or correct during the timed speaking task" in teacher
    assert "Ich wohne hier seit zwei Monaten." not in partner

    guided = b1_exam_session_config(
        "B1", "en", "teacher", 1, "Kontaktaufnahme",
        guided_target={
            "id": 7,
            "previous_form": "Ich wohne hier seit zwei Monate.",
            "target_form": "Ich wohne hier seit zwei Monaten.",
            "focus": "Dativ Plural",
            "reason": "seit verlangt hier den Dativ.",
        },
    )["instructions"]
    assert "untimed correction drill" in guided
    assert "say ‘Stopp’" in guided
    assert "hint ladder" in guided
    assert "If Sahil says ‘Stop’ or ‘Stopp’, stop the drill" in guided


def test_mastery_progress_requires_independent_transfer_and_later_recall():
    from datetime import datetime, timedelta

    target = MiraMistake(
        id=7,
        user_id=1,
        original_text="Ich wohne hier seit zwei Monate.",
        corrected_text="Ich wohne hier seit zwei Monaten.",
        category="B1-Prüfung: Dativ Plural",
        reason_english="seit uses dative plural",
        retry_prompt="",
        mastered=False,
        created_at=datetime(2026, 1, 1),
    )
    start = datetime(2026, 1, 1)
    events = [
        MiraMistakeEvidence(
            id=1, target_id=7, attempt_id="source", kind=MiraLearningEvidenceKind.TARGET_OPENED,
            teil=1, topic_title="Herkunft", evidence_quote="", created_at=start,
        ),
        MiraMistakeEvidence(
            id=2, target_id=7, attempt_id="coach-1", kind=MiraLearningEvidenceKind.COACHED_REPEAT,
            teil=1, topic_title="Korrekturtraining", evidence_quote="", created_at=start + timedelta(minutes=1),
        ),
    ]
    progress = _mastery_progress(target, events)
    assert progress["mastery_stage"] == "learning"
    assert progress["correct_uses"] == 0
    assert progress["coached_sessions"] == 1

    for index, topic in enumerate(("Herkunft", "Arbeit"), start=3):
        events.append(
            MiraMistakeEvidence(
                id=index, target_id=7, attempt_id=f"attempt-{index}",
                kind=MiraLearningEvidenceKind.CORRECT_USE, teil=1, topic_title=topic,
                evidence_quote="Ich wohne seit zwei Monaten hier.",
                created_at=start + timedelta(days=index),
            )
        )
    progress = _mastery_progress(target, events)
    assert progress["mastery_stage"] == "stable"
    assert progress["transfer_topics"] == ["Herkunft", "Arbeit"]

    events.append(
        MiraMistakeEvidence(
            id=5, target_id=7, attempt_id="attempt-5", kind=MiraLearningEvidenceKind.CORRECT_USE,
            teil=2, topic_title="Freizeit", evidence_quote="Ich wohne seit zwei Monaten hier.",
            created_at=start + timedelta(days=5),
        )
    )
    assert _mastery_progress(target, events)["mastery_stage"] == "mastered"

    events.append(
        MiraMistakeEvidence(
            id=6, target_id=7, attempt_id="attempt-6", kind=MiraLearningEvidenceKind.ERROR_RETURNED,
            teil=2, topic_title="Freizeit", evidence_quote="seit zwei Monate",
            created_at=start + timedelta(days=6),
        )
    )
    progress = _mastery_progress(target, events)
    assert progress["mastery_stage"] == "unstable"
    assert progress["consecutive_correct"] == 0
    for index in (7, 8):
        events.append(
            MiraMistakeEvidence(
                id=index, target_id=7, attempt_id=f"attempt-{index}",
                kind=MiraLearningEvidenceKind.CORRECT_USE, teil=1, topic_title="Herkunft",
                evidence_quote="Ich wohne seit zwei Monaten hier.",
                created_at=start + timedelta(days=index),
            )
        )
    progress = _mastery_progress(target, events)
    assert progress["mastery_stage"] == "unstable"
    assert progress["transfer_topics"] == ["Herkunft"]
    events.append(
        MiraMistakeEvidence(
            id=9, target_id=7, attempt_id="attempt-9", kind=MiraLearningEvidenceKind.CORRECT_USE,
            teil=2, topic_title="Arbeit", evidence_quote="Ich wohne seit zwei Monaten hier.",
            created_at=start + timedelta(days=9),
        )
    )
    assert _mastery_progress(target, events)["mastery_stage"] == "mastered"


def test_mastery_check_requires_an_exact_unedited_uncoached_user_quote():
    target = ExamLearningTarget(
        id=7, original_text="falsch", corrected_text="Richtige Zielformulierung",
        category="Wortstellung", reason="Regel", created_at="2026-01-01T00:00:00",
    )
    check = MasteryTargetCheck(
        target_id=7, turn_index=2, outcome="correct",
        evidence_quote="Heute wohne ich seit zwei Monaten hier.", note="",
    )
    turns = [
        {"role": "teacher", "content": "Wo wohnst du?", "turn_index": 1},
        {"role": "user", "content": "Heute wohne ich seit zwei Monaten hier.", "turn_index": 2},
    ]
    assert _validated_mastery_checks([check], [target], turns) == [check]
    assert _validated_mastery_checks([check], [target], [
        turns[0], {**turns[1], "edited": True}
    ]) == []
    assert _validated_mastery_checks([check], [target], [
        turns[0], {**turns[1], "coached": True}
    ]) == []
    assert _validated_mastery_checks([check.model_copy(update={"evidence_quote": "fabricated"})], [target], turns) == []


def test_next_session_plan_uses_observed_correction_and_selected_teil():
    from app.routers.mira_exam import (
        CorrectionWorkedExample,
        _build_next_session_plan,
    )

    request = ExamEvaluationRequest(
        teil=3,
        topic_title="Gemeinsam eine Feier planen",
        transcript=[{"role": "user", "content": "Wir können am Samstag treffen."}],
    )
    evaluation = _deterministic_evaluation(request)
    evaluation.corrections = [
        CorrectionWorkedExample(
            original_text="Wir können am Samstag treffen.",
            error_category="Wortstellung",
            explanation="Verbposition im Nebensatz.",
            corrected_example="Ich schlage vor, dass wir uns am Samstag treffen.",
        )
    ]

    plan = _build_next_session_plan(request, evaluation)
    assert len(plan) == 3
    assert any("Ich schlage vor, dass wir uns am Samstag treffen." in step for step in plan)
    assert any("Teil 3 sechs Minuten" in step for step in plan)


def test_exam_feedback_uses_selected_task_points_and_does_not_invent_audio_evidence():
    part_two = _task_expectations(2, "Wohnen in der Großstadt oder auf dem Land?")
    assert any("Vor- und Nachteile" in point for point in part_two)
    assert _task_expectations(3, "unknown") == []

    evaluation = _deterministic_evaluation(
        ExamEvaluationRequest(
            teil=1,
            topic_title="Teil 1: Kontaktaufnahme",
            transcript=[
                {"role": "teacher", "content": "Woher kommst du?", "turn_index": 1},
                {
                    "role": "user",
                    "content": "Ich komme aus Indien und wohne in Berlin.",
                    "turn_index": 2,
                },
            ],
        )
    )
    assert evaluation.corrections == []
    assert all(
        "nicht beurteilbar" not in criterion.feedback.lower()
        or "textprotokoll" in criterion.feedback.lower()
        for criterion in evaluation.criteria_scores
    )
    assert "Text-Rückmeldung" in evaluation.spoken_summary_de
    assert not any(
        "grammatikalisch einwandfreie" in line.rubric_note for line in evaluation.line_by_line
    )


def test_delivery_observations_only_use_clear_unedited_transcript_evidence():
    from app.routers.mira_exam import _observe_delivery

    observations = _observe_delivery([
        {"role": "user", "content": "Ähm, I think das ist gut."},
        {"role": "user", "content": "umm", "edited": True},
        {"role": "user", "content": "I think, this is a coached example.", "coached": True},
        {"role": "teacher", "content": "I think..."},
    ])
    assert observations.filler_count == 1
    assert observations.fillers == ["Ähm"]
    assert observations.english_code_switches == ["I think"]
    assert "nicht nachbearbeiteten Transkript" in observations.evidence_note


@pytest.mark.asyncio
async def test_exam_learning_targets_persist_until_marked_secure(client, monkeypatch):
    from app.routers import mira_exam

    monkeypatch.setattr(mira_exam.settings, "OPENROUTER_API_KEY", "")
    response = await client.post(
        "/api/mira/exam/evaluate",
        json={
            "teil": 1,
            "topic_title": "Kontaktaufnahme",
            "transcript": [
                {"role": "user", "content": "Ich wohne hier seit zwei Monate."},
                {"role": "user", "content": "Ähm, I think das ist gut."},
            ],
            "exam_mode": "teacher",
        },
    )
    assert response.status_code == 200
    report = response.json()
    assert report["delivery_observations"]["filler_count"] == 1
    assert report["delivery_observations"]["english_code_switches"] == ["I think"]
    assert report["overall_report"] is None  # Offline counts are not a CEFR estimate.
    assert report["learning_targets"]

    target = report["learning_targets"][0]
    mastered = await client.patch(
        f"/api/mira/exam/learning-targets/{target['id']}",
        json={"mastered": True},
    )
    assert mastered.status_code == 409
    coached = await client.post(
        f"/api/mira/exam/learning-targets/{target['id']}/coached-practice",
        json={
            "teil": 1,
            "topic_title": "Korrekturtraining",
            "learner_turns": ["Ich wohne hier seit zwei Monaten."],
        },
    )
    assert coached.status_code == 200
    assert coached.json()["coached_sessions"] == 1
    assert coached.json()["correct_uses"] == 0
    assert coached.json()["mastery_stage"] == "learning"
    remaining = await client.get("/api/mira/exam/learning-targets")
    assert remaining.status_code == 200
    assert target["id"] in {row["id"] for row in remaining.json()}


@pytest.mark.asyncio
async def test_coached_repetitions_are_never_stored_as_exam_attempts(client, monkeypatch):
    from app.routers import mira_exam

    monkeypatch.setattr(mira_exam.settings, "OPENROUTER_API_KEY", "")
    response = await client.post(
        "/api/mira/exam/evaluate",
        json={
            "teil": 1,
            "transcript": [
                {"role": "user", "content": "Ich komme aus Indien.", "coached": True}
            ],
        },
    )
    assert response.status_code == 422
    assert "not scored exam attempts" in response.json()["detail"]


@pytest.mark.asyncio
async def test_returned_error_reopens_and_downgrades_the_same_learning_target(client, monkeypatch):
    from app.routers import mira_exam

    monkeypatch.setattr(mira_exam.settings, "OPENROUTER_API_KEY", "")
    payload = {
        "teil": 1,
        "topic_title": "Kontaktaufnahme",
        "transcript": [{"role": "user", "content": "Ich wohne hier seit zwei Monate."}],
        "exam_mode": "teacher",
    }
    first = await client.post("/api/mira/exam/evaluate", json=payload)
    assert first.status_code == 200
    original_target = first.json()["learning_targets"][0]
    second = await client.post("/api/mira/exam/evaluate", json=payload)
    assert second.status_code == 200
    open_targets = second.json()["learning_targets"]
    assert len(open_targets) == 1
    assert open_targets[0]["id"] == original_target["id"]
    assert open_targets[0]["mastery_stage"] == "unstable"
    assert open_targets[0]["consecutive_correct"] == 0


@pytest.mark.asyncio
async def test_evaluator_uses_configured_model_and_retries_changed_learner_text(client, monkeypatch):
    import json

    import httpx

    from app.routers import mira_exam

    request = {"teil": 3, "topic_title": "Abschiedsfeier planen", "transcript": [
        {"role": "user", "turn_index": 1, "content": "Was ist unsere Zeitplan?"}]}
    draft = _deterministic_evaluation(ExamEvaluationRequest(**request)).model_dump()
    draft["line_by_line"][0].update(verdict="needs_correction", assessed=True,
        spoken_text="Was ist unsere Zeitplan?", improved_example="Wie sieht unser Zeitplan aus?")
    for criterion in draft["criteria_scores"]:
        criterion.update(score=8, assessed=True)
    original_post = httpx.AsyncClient.post
    calls = []

    async def fake_post(self, url, **kwargs):
        if str(url).endswith('/chat/completions'):
            calls.append(kwargs["json"])
            data = json.loads(json.dumps(draft))
            if len(calls) == 1:
                data["line_by_line"][0]["spoken_text"] = "Mira invented this quote"
            return httpx.Response(200, request=httpx.Request('POST', url), json={
                "choices": [{"message": {"content": json.dumps(data)}}]})
        return await original_post(self, url, **kwargs)

    monkeypatch.setattr(mira_exam.settings, "OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    response = await client.post('/api/mira/exam/evaluate', json=request)
    data = response.json()
    assert response.status_code == 200
    assert len(calls) == 2
    assert calls[0]["model"] == mira_exam.settings.MIRA_EXAM_MODEL
    assert data["assessment_source"] == "ai"
    assert data["total_score"] == 40  # Recomputed from validated criteria.
    assert data["line_by_line"][0]["spoken_text"] == request["transcript"][0]["content"]
    assert data["line_by_line"][0]["improved_example"] == "Wie sieht unser Zeitplan aus?"
    detail = (await client.get(f'/api/mira/exam/history/{data["attempt_id"]}')).json()
    assert detail["transcript"] == request["transcript"]
    assert detail["assessment_source"] == "ai"


def test_offline_feedback_does_not_certify_garbled_sentences_or_score_pronunciation():
    report = _deterministic_evaluation(ExamEvaluationRequest(teil=3, transcript=[
        {"role": "user", "content": "Ja im Büro aber da was ist unsere seit"}]))
    assert report.assessment_source == "limited"
    assert report.total_score == 0
    assert all(not c.assessed for c in report.criteria_scores)
    assert report.line_by_line[0].verdict == "unassessed"
    assert report.line_by_line[0].improved_example is None
    assert report.corrections == []


def test_legacy_grades_without_assessment_provenance_are_not_used_as_progress():
    from types import SimpleNamespace

    from app.routers.mira_exam import _limited_attempt

    legacy = SimpleNamespace(grade_label="Bestanden", criteria_scores_json='[{"criterion":"Grammatik","score":12}]')
    assert _limited_attempt(legacy)
    validated = SimpleNamespace(grade_label="Gute Grundlage", criteria_scores_json='[{"criterion":"Grammatik","score":12,"assessed":true}]')
    assert not _limited_attempt(validated)
