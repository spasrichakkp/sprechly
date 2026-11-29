"""The "Heute" page: what counts as practice today, the focus area, the mistake map, exam parts,
the practice log of own fixes and card ratings, and that all of it stays with its learner."""

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select

from app.core.clock import utc_now
from app.models.mira import ExamLevel, MiraExamAttempt
from app.models.mock_exam import MockExamPaper, MockExamSection, MockExamSectionStatus, MockSection
from app.models.practice import PracticeEvent, PracticeKind, PracticeOutcome
from app.models.user import User
from app.repositories import conversations as threads
from app.repositories.learners import get_or_create_learner
from app.schemas.progress import ExamPartProgress, ExamResult
from app.services.progress.areas import area_of
from app.services.progress.days import LocalDays
from app.services.progress.plan import next_exam_part
from app.services.tafel.notebook import save_learner_correction


def _correction(index: int, wrong: str, right: str, category: str, sentence: str) -> dict:
    return {
        "id": f"learner-correction-text-test-{index}", "original": sentence,
        "corrected": sentence.replace(wrong, right), "text": sentence, "tafel_session_id": "tafel-1-test",
        "fixes": [{"wrong": wrong, "right": right, "category": category, "explanation": "Erklärung.",
                   "rule_name": "Regel", "rule": "Die Regel.", "example": "Beispiel."}],
    }


async def _seed_corrections(db_session, user_id: int) -> None:
    for index, (wrong, right, category, sentence) in enumerate([
        ("in die Wohnung", "in der Wohnung", "case", "Optik ist wichtig in die Wohnung."),
        ("mit die Freunde", "mit den Freunden", "case", "Ich gehe mit die Freunde."),
        ("weil ist es gut", "weil es gut ist", "word_order", "Ich komme, weil ist es gut."),
    ]):
        await save_learner_correction(db_session, user_id=user_id, scenario_id="free_conversation",
                                      correction=_correction(index, wrong, right, category, sentence))


def test_categories_fall_into_learning_areas():
    assert area_of("case") == "kasus"
    assert area_of("clause_structure") == "satzbau"
    assert area_of("B1-Prüfung: Präposition und Adjektivform") == "kasus", "the first named problem wins"
    assert area_of("B2-Prüfung: Verbform / Kasus") == "verben"
    assert area_of("B1-Prüfung: Fehlendes Objekt") == "satzbau"
    assert area_of("Konjunktiv II (Höflichkeit)") == "verben"
    assert area_of("") == area_of("other") == area_of("etwas ganz anderes") == "sonstiges"


def test_days_end_at_the_learners_midnight():
    berlin_summer = LocalDays.for_offset(-120, now=datetime(2026, 10, 23, 22, 30))
    assert berlin_summer.today == date(2026, 10, 24)
    assert berlin_summer.start_of(date(2026, 10, 24)) == datetime(2026, 10, 23, 22, 0)
    assert berlin_summer.date_of(datetime(2026, 10, 23, 21, 59)) == date(2026, 10, 23)
    assert LocalDays.for_offset(5000).offset_minutes == 14 * 60, "an absurd offset is clamped"
    assert berlin_summer.last_days(3) == [date(2026, 10, 22), date(2026, 10, 23), date(2026, 10, 24)]


def test_the_next_exam_part_is_a_new_one_then_the_weakest():
    today = date(2026, 10, 24)
    result = lambda ratio, day=date(2026, 10, 20): ExamResult(date=day, ratio=ratio)  # noqa: E731
    practised = [
        ExamPartProgress(kind="oral", key="1", title="Teil 1", results=[result(0.9), result(0.8)]),
        ExamPartProgress(kind="written", key="lesen_2", title="Lesen 2", results=[result(0.2), result(0.6, today)]),
        ExamPartProgress(kind="written", key="lesen_1", title="Lesen 1", results=[result(1.0), result(0.3)]),
    ]
    weakest = next_exam_part(practised, today)
    assert (weakest.key, weakest.last_ratio, weakest.practised_today) == ("lesen_2", 0.6, True)
    fresh = practised + [ExamPartProgress(kind="written", key="hoeren_1", title="Hören 1", results=[])]
    assert next_exam_part(fresh, today).key == "hoeren_1", "a Teil never practised comes first"
    assert next_exam_part([], today) is None


@pytest.mark.asyncio
async def test_today_counts_the_practice_of_the_day_and_picks_the_focus(client, db_session):
    learner = await get_or_create_learner(db_session)
    await _seed_corrections(db_session, learner.id)
    thread = await threads.new_conversation(db_session, learner.id, "Gespräch", "mira_voice")
    for role in ("user", "assistant", "user"):
        threads.add_message(db_session, learner.id, thread.id, role, "Hallo")
    await db_session.commit()

    card_id = (await client.get("/api/mira/srs/due")).json()["cards"][0]["id"]
    assert (await client.post("/api/mira/srs/review", json={"card_id": card_id, "quality": 4})).status_code == 200
    for ref, outcome in [("fx-aaaaaa-1", "correct"), ("fx-aaaaaa-2", "wrong"), ("fx-aaaaaa-2", "accepted"), ("fx-aaaaaa-3", "revealed")]:
        res = await client.post("/api/mira/practice/result", json={"id": ref, "outcome": outcome, "category": "case"})
        assert res.status_code == 204

    data = (await client.get("/api/mira/today", params={"tz_offset": -120})).json()
    assert data["today"] | {"date": None} == {"date": None, "turns": 2, "cards": 1, "fixes": 2, "exam": 0}
    assert data["goals"] == {"cards": 20, "turns": 20, "fixes": 5}
    assert data["level"] == "B1" and data["streak"] == 1 and len(data["days"]) == 14
    assert data["cards_due"] == 5, "three starter cards plus three Tafel cards, one of them rated"
    assert data["weeks"]["this"] == {"turns": 2, "corrections": 3}
    focus = data["focus"]
    assert (focus["id"], focus["open"], focus["recent"]) == ("kasus", 2, 2)
    assert [item["definition"] for item in focus["practice"]] == ["mit den Freunden", "in der Wohnung"]
    assert focus["practice"][0]["context"] == "Ich gehe mit die Freunde.", "the Tafel card brings the sentence"
    areas = {area["id"]: area for area in data["areas"]}
    assert (areas["kasus"]["open"], areas["satzbau"]["open"], areas["satzbau"]["this_week"]) == (2, 1, 1)
    assert data["next_exam"]["last_ratio"] is None, "nothing practised yet: a new Teil"
    assert {part["kind"] for part in data["exam"]} == {"oral", "written"}


@pytest.mark.asyncio
async def test_a_practised_fix_keeps_its_last_outcome(client, db_session):
    for outcome in ("wrong", "accepted"):
        await client.post("/api/mira/practice/result", json={"id": "fx-bbbbbb-1", "outcome": outcome, "hints_used": 1})
    rows = (await db_session.scalars(select(PracticeEvent))).all()
    assert [(row.kind, row.outcome, row.hints_used) for row in rows] == [
        (PracticeKind.OWN_FIX, PracticeOutcome.ACCEPTED, 1)
    ]
    for bad in ({"id": "x", "outcome": "correct"}, {"id": "fx-bbbbbb-2", "outcome": "perfect"},
                {"id": "fx-bbbbbb-3", "outcome": "correct", "hints_used": 9}):
        assert (await client.post("/api/mira/practice/result", json=bad)).status_code == 422


@pytest.mark.asyncio
async def test_unanswered_modelltest_teile_are_not_practice(client, db_session):
    learner = await get_or_create_learner(db_session)
    now = utc_now()
    db_session.add(MockExamPaper(id="p-today", user_id=learner.id, level=ExamLevel.B1, mode="full"))
    for section, score, answers in [
        (MockSection.LESEN_1, 25.0, '{"1": "a", "2": "b", "3": "c", "4": "d", "5": "e"}'),  # of 25
        (MockSection.LESEN_2, 5.0, '{"6": "a"}'),
        (MockSection.LESEN_3, 0.0, "{}"),
        (MockSection.SCHREIBEN, 0.0, '{"task": "A", "text": "  "}'),
    ]:
        db_session.add(MockExamSection(paper_id="p-today", user_id=learner.id, section=section, score=score,
                                       answers_json=answers, status=MockExamSectionStatus.SCORED, scored_at=now))
    db_session.add(MiraExamAttempt(id="attempt-1", user_id=learner.id, teil=2, topic_title="Wohnen", level=ExamLevel.B1,
                                   total_score=30, percentage=40, passed=False, grade_label="Noch nicht"))
    await db_session.commit()

    data = (await client.get("/api/mira/today")).json()
    assert data["today"]["exam"] == 3, "two answered Teile and one speaking report"
    results = {part["key"]: [r["ratio"] for r in part["results"]] for part in data["exam"]}
    assert (results["lesen_1"], results["lesen_2"], results["lesen_3"], results["schreiben"]) == ([1.0], [0.2], [], [])
    assert results["2"] == [0.4]


@pytest.mark.asyncio
async def test_progress_belongs_to_its_learner(client, db_session):
    other = User(username="other", email="other@example.com", hashed_password="x", display_name="Other", native_language="en")
    db_session.add(other)
    await db_session.commit()
    await _seed_corrections(db_session, other.id)
    db_session.add(PracticeEvent(user_id=other.id, kind=PracticeKind.OWN_FIX, outcome=PracticeOutcome.CORRECT, ref="fx-cccccc-1"))
    await db_session.commit()
    # The same browser id from another learner is a different fix, not a conflict.
    assert (await client.post("/api/mira/practice/result", json={"id": "fx-cccccc-1", "outcome": "wrong"})).status_code == 204

    data = (await client.get("/api/mira/today")).json()
    assert data["focus"] is None and data["areas"] == [] and data["today"]["fixes"] == 0
    assert data["weeks"]["this"]["corrections"] == 0


@pytest.mark.asyncio
async def test_export_and_reset_cover_the_practice_log(client, db_session):
    await client.post("/api/mira/practice/result", json={"id": "fx-dddddd-1", "outcome": "correct", "category": "case"})
    exported = (await client.get("/api/mira/export")).json()
    assert [(e["kind"], e["outcome"], e["category"]) for e in exported["practice"]] == [("own_fix", "correct", "case")]
    assert (await client.post("/api/mira/reset")).status_code == 200
    assert (await db_session.scalars(select(PracticeEvent))).all() == []


@pytest.mark.asyncio
async def test_old_practice_falls_out_of_the_fortnight(client, db_session):
    learner = await get_or_create_learner(db_session)
    db_session.add(PracticeEvent(user_id=learner.id, kind=PracticeKind.CARD_REVIEW, outcome=PracticeOutcome.CORRECT,
                                 quality=4, created_at=utc_now() - timedelta(days=20)))
    await db_session.commit()
    data = (await client.get("/api/mira/today")).json()
    assert sum(day["cards"] for day in data["days"]) == 0 and data["streak"] == 0
