"""The stored history of full oral exams: warm-up, rating and the rounds that belong to it."""

import pytest

from app.models.mira import MiraOralExam
from app.models.user import User

URL = "/api/mira/exam/oral-exams"
WARMUP = [{"role": "user", "content": "Ich heiße Aylin."}, {"role": "teacher", "content": "Hallo!", "speaker": None}]


def _record(revision: int, warmup: list[dict] = WARMUP) -> dict:
    return {"revision": revision, "started_at": "2026-11-28T10:00:00Z", "warmup": warmup}


@pytest.mark.asyncio
async def test_the_warm_up_is_saved_and_stale_saves_are_ignored(client):
    saved = await client.put(f"{URL}/oral-1", json=_record(2))
    assert saved.status_code == 200, saved.text
    await client.put(f"{URL}/oral-1", json=_record(1, []))
    exams = (await client.get(URL)).json()
    assert [e["id"] for e in exams] == ["oral-1"]
    assert [t["content"] for t in exams[0]["warmup"]] == ["Ich heiße Aylin.", "Hallo!"]
    assert exams[0]["result"] is None and exams[0]["started_at"].startswith("2026-11-28T10:00")
    assert (await client.put(f"{URL}/bad id", json=_record(1))).status_code == 422


@pytest.mark.asyncio
async def test_the_rating_is_kept_with_its_exam_and_exported(client, learner_openrouter_key, monkeypatch):
    from app.services.exam import oral_grading

    async def reply(*args, **kwargs):
        rating = '{"grade": "A", "comment": "Sehr gut."}'
        return f'{{"expression": {rating}, "task": {rating}, "accuracy": {rating}}}'

    monkeypatch.setattr(oral_grading, "complete_json", reply)
    body = {"exam_id": "oral-2", "parts": [{"teil": 2, "topic_title": "T", "turns": [WARMUP[0]]}]}
    rated = await client.post("/api/mira/exam/oral-result", json=body)
    assert rated.status_code == 200, rated.text
    exams = (await client.get(URL)).json()
    assert exams[0]["id"] == "oral-2" and exams[0]["result"] == rated.json()
    # A later save of the warm-up keeps the rating.
    await client.put(f"{URL}/oral-2", json=_record(1))
    assert (await client.get(URL)).json()[0]["result"]["points"] == 21
    export = (await client.get("/api/mira/export")).json()
    assert export["full_oral_exams"][0]["result"]["points"] == 21


@pytest.mark.asyncio
async def test_a_part_stays_linked_to_its_exam(client):
    round_body = {"teil": 1, "level": "B2", "exam_id": "oral-3", "revision": 1, "turns": WARMUP}
    saved = await client.put("/api/mira/exam/sessions/b2-part", json=round_body)
    assert saved.status_code == 200, saved.text
    # An older copy of the browser cache may send the round without the link.
    await client.put("/api/mira/exam/sessions/b2-part", json={**round_body, "exam_id": None, "revision": 2})
    rounds = (await client.get("/api/mira/exam/sessions")).json()
    assert rounds[0]["exam_id"] == "oral-3"


@pytest.mark.asyncio
async def test_another_learners_exam_id_is_refused(client, db_session, learner_openrouter_key):
    other = User(username="other", display_name="Other", hashed_password="x", native_language="en")
    db_session.add(other)
    await db_session.flush()
    db_session.add(MiraOralExam(id="oral-theirs", user_id=other.id, revision=1))
    await db_session.commit()
    assert (await client.put(f"{URL}/oral-theirs", json=_record(2))).status_code == 404
    body = {"exam_id": "oral-theirs", "parts": [{"teil": 1, "topic_title": "T", "turns": [WARMUP[0]]}]}
    assert (await client.post("/api/mira/exam/oral-result", json=body)).status_code == 404
    assert (await client.get(URL)).json() == []
