"""Tests for Mira frontend assets, static file mounts, and end-to-end integration."""
import pytest


@pytest.mark.asyncio
async def test_mira_frontend_static_serving(client):
    ac = client
    # 1. Index.html SPA entry point
    res = await ac.get("/")
    assert res.status_code == 200
    assert "Sprechly • Live-Deutschtraining mit Mira" in res.text
    assert 'id="pane-conversation"' in res.text
    assert 'id="pane-b1-exam"' in res.text
    assert 'id="pane-satzmaschine"' in res.text
    assert 'data-tab="satzmaschine"' in res.text
    assert 'id="pane-mock-exam"' in res.text
    assert 'data-tab="mock-exam"' in res.text
    assert 'id="btn-live-start"' in res.text
    assert 'class="voice-presence' in res.text
    assert "avatar.js" not in res.text
    assert "talkinghead" not in res.text
    assert "transcript-modal" in res.text
    assert "hint-ladder-box" in res.text
    assert "flashcard-stage" in res.text
    assert 'src="/js/app.js"' in res.text

    # 2. Active stylesheets and voice-first orb styling
    for css_path in ["/css/style.css", "/css/live.css", "/css/exam.css", "/css/redesign.css", "/css/satzmaschine.css", "/css/mock-exam.css", "/css/mock-exam-paper.css"]:
        res = await ac.get(css_path)
        assert res.status_code == 200, f"Failed to serve {css_path}"
        assert len(res.text) > 100
    assert "--bg-primary" in (await ac.get("/css/style.css")).text
    redesign = (await ac.get("/css/redesign.css")).text
    assert ".voice-presence" in redesign
    assert ".voice-orb" in redesign

    # 3. Entry point and modules imported by the active voice-first app
    for js_path in [
        "/js/app.js",
        "/js/voice-presence.js",
        "/js/speech.js",
        "/js/live-conversation.js",
        "/js/b1-exam.js",
        "/js/mic-helper.js",
        "/js/satzmaschine.js",
        "/js/satzmaschine/model.js",
        "/js/mock-exam.js",
        "/js/mock-exam/model.js",
    ]:
        res = await ac.get(js_path)
        assert res.status_code == 200, f"Failed to serve {js_path}"
        assert len(res.text) > 100
        # ES modules load only with a JavaScript type (nosniff), whatever the OS registry says.
        assert res.headers["content-type"].startswith("text/javascript"), js_path

    # 4. Shared static asset used by the active page
    res = await ac.get("/static/favicon.svg")
    assert res.status_code == 200
    assert "<svg" in res.text


@pytest.mark.asyncio
async def test_mira_end_to_end_pedagogical_session(client):
    ac = client
    # 1. Verify Sahil's initial A2 profile
    res = await ac.get("/api/mira/profile")
    assert res.status_code == 200
    p = res.json()
    assert p["display_name"] == "Sahil"
    assert p["native_language"] == "pa"
    assert p["current_level"] in ["A2", "B1"]

    # 2. Complete Guided Practice turn with Case Mistake
    res = await ac.post("/api/mira/turn", json={
        "user_text": "Ich warte auf dem Vermieter an der Tür.",
        "mode": "guided_practice",
        "scenario": "flat_hunting"
    })
    assert res.status_code == 200
    data = res.json()
    assert len(data["corrections"]) > 0
    assert any("akkusativ" in c["reason"].lower() or "accusative" in c["reason"].lower() for c in data["corrections"])

    # 3. Complete Lesson 1 with 3-tier Hint Ladder
    lesson_res = await ac.get("/api/mira/lesson")
    assert lesson_res.status_code == 200
    lesson = lesson_res.json()
    assert len(lesson["exercises"]) == 3

    # Submit correct answer to exercise 1
    ex1 = lesson["exercises"][0]
    sub_res = await ac.post("/api/mira/exercise", json={
        "exercise_id": ex1["id"],
        "student_answer": ex1["correct_answer"]
    })
    assert sub_res.status_code == 200
    assert sub_res.json()["correct"] is True

    # 4. Spaced repetition review (SM-2)
    srs_res = await ac.get("/api/mira/srs/due")
    assert srs_res.status_code == 200
    cards = srs_res.json()["cards"]
    assert len(cards) > 0

    rev_res = await ac.post("/api/mira/srs/review", json={
        "card_id": cards[0]["id"],
        "quality": 4  # Good
    })
    assert rev_res.status_code == 200
    assert rev_res.json()["repetitions"] == 1
    assert rev_res.json()["interval"] == 1

    # 5. Export verifies that mistakes and reviewed flashcards are persisted
    export_res = await ac.get("/api/mira/export")
    assert export_res.status_code == 200
    exp = export_res.json()
    assert exp["learner"]["display_name"] == "Sahil"
    assert len(exp["mistakes_notebook"]) > 0
    assert len(exp["flashcards"]) > 0
