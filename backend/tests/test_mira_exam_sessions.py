"""Server-side B1 practice-round history."""

import pytest


def _round(**overrides) -> dict:
    payload = {
        "teil": 2,
        "mode": "partner",
        "topic_id": "freizeit",
        "topic_title": "Freizeit",
        "status": "running",
        "revision": 1,
        "started_at": "2026-10-03T10:00:00.000Z",
        "turns": [
            {"role": "teacher", "content": "Was machst du am Wochenende?", "turn_index": 1},
            {"role": "user", "content": "Ich gehe ins Kino.", "turn_index": 2},
        ],
    }
    payload.update(overrides)
    return payload


@pytest.mark.asyncio
async def test_round_is_stored_numbered_and_reopened_exactly(client):
    saved = await client.put("/api/mira/exam/sessions/b1-1", json=_round())
    assert saved.status_code == 200
    assert saved.json()["round_number"] == 1
    assert saved.json()["learner_turn_count"] == 1

    second = await client.put(
        "/api/mira/exam/sessions/b1-2",
        json=_round(teil=3, started_at="2026-10-03T11:00:00Z", turns=[]),
    )
    assert second.json()["round_number"] == 2

    listed = (await client.get("/api/mira/exam/sessions")).json()
    assert [item["id"] for item in listed] == ["b1-2", "b1-1"]  # newest first
    assert [item["id"] for item in (await client.get("/api/mira/exam/sessions?teil=2")).json()] == ["b1-1"]

    opened = (await client.get("/api/mira/exam/sessions/b1-1")).json()
    assert [(t["role"], t["content"]) for t in opened["turns"]] == [
        ("teacher", "Was machst du am Wochenende?"),
        ("user", "Ich gehe ins Kino."),
    ]


@pytest.mark.asyncio
async def test_stale_revision_never_overwrites_newer_transcript(client):
    await client.put("/api/mira/exam/sessions/b1-x", json=_round(revision=5))
    stale = await client.put(
        "/api/mira/exam/sessions/b1-x", json=_round(revision=3, turns=[])
    )
    assert stale.status_code == 200
    assert stale.json()["turn_count"] == 2

    edited = _round(revision=6)
    edited["turns"][1] = {"role": "user", "content": "Ich gehe ins Theater.", "edited": True}
    await client.put("/api/mira/exam/sessions/b1-x", json=edited)
    opened = (await client.get("/api/mira/exam/sessions/b1-x")).json()
    assert opened["turns"][1]["content"] == "Ich gehe ins Theater."
    assert opened["turns"][1]["edited"] is True


@pytest.mark.asyncio
async def test_evaluated_status_and_report_link_are_kept(client):
    await client.put(
        "/api/mira/exam/sessions/b1-e",
        json=_round(revision=2, status="evaluated", report_id="attempt-1"),
    )
    late_end = await client.put(
        "/api/mira/exam/sessions/b1-e", json=_round(revision=3, status="ended")
    )
    assert late_end.json()["status"] == "evaluated"
    assert late_end.json()["report_id"] == "attempt-1"


@pytest.mark.asyncio
async def test_legacy_import_is_unnumbered_and_idempotent(client):
    legacy = _round(legacy=True, status="archived", topic_title="Älterer Verlauf · Teil 1", teil=1)
    first = await client.put("/api/mira/exam/sessions/legacy-teil-1", json=legacy)
    again = await client.put("/api/mira/exam/sessions/legacy-teil-1", json=legacy)
    assert first.json()["round_number"] is None
    assert again.status_code == 200
    assert len((await client.get("/api/mira/exam/sessions")).json()) == 1


@pytest.mark.asyncio
async def test_invalid_round_payload_and_unknown_round_are_rejected(client):
    assert (await client.put("/api/mira/exam/sessions/b1-bad", json=_round(teil=7))).status_code == 422
    assert (await client.get("/api/mira/exam/sessions/missing")).status_code == 404


@pytest.mark.asyncio
async def test_export_contains_conversation_and_b1_history(client):
    await client.put("/api/mira/exam/sessions/b1-export", json=_round())
    exported = (await client.get("/api/mira/export")).json()
    assert exported["b1_practice_rounds"][0]["turns"][1]["content"] == "Ich gehe ins Kino."
    assert "conversations" in exported
