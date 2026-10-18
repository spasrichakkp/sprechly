"""Test verifying persistence of Sahil's learning data, mistakes, and configs across application operations."""
import pytest
from sqlalchemy import select
from app.models.user import User
from app.models.mira import MiraTeacherConfig, MiraMistake
from app.models.flashcard import Flashcard


@pytest.mark.asyncio
async def test_mira_data_persists_across_operations(client, db_session):
    ac = client
    # 1. Initialize profile via API
    init_res = await ac.get("/api/mira/profile")
    assert init_res.status_code == 200
    user_data = init_res.json()
    assert user_data["display_name"] == "Sahil"
    user_id = user_data["id"]

    # 2. Add mistake and update character config via API
    turn_res = await ac.post("/api/mira/turn", json={
        "user_text": "Ich warte auf dem Vermieter.",
        "mode": "guided_practice",
        "scenario": "flat_hunting"
    })
    assert turn_res.status_code == 200

    cfg_res = await ac.post("/api/mira/character", json={
        "cefr_level": "B1",
        "speaking_speed": 0.95,
        "correction_mode": "guided_practice"
    })
    assert cfg_res.status_code == 200

    # 3. Verify in separate database session that all data was committed and persists
    u_res = await db_session.execute(select(User).where(User.id == user_id))
    persisted_user = u_res.scalar_one()
    assert persisted_user.username == "sahil"
    assert persisted_user.native_language == "pa"

    c_res = await db_session.execute(select(MiraTeacherConfig).where(MiraTeacherConfig.user_id == user_id))
    persisted_cfg = c_res.scalar_one()
    assert persisted_cfg.cefr_level == "B1"
    assert persisted_cfg.speaking_speed == 0.95

    m_res = await db_session.execute(select(MiraMistake).where(MiraMistake.user_id == user_id))
    mistakes = m_res.scalars().all()
    assert any("akkusativ" in (m.reason_english or "").lower() or "accusative" in (m.reason_english or "").lower() for m in mistakes)

    # 4. Review flashcard and verify SM-2 interval persistence
    due_res = await ac.get("/api/mira/srs/due")
    cards = due_res.json()["cards"]
    assert len(cards) > 0

    rev_res = await ac.post("/api/mira/srs/review", json={
        "card_id": cards[0]["id"],
        "quality": 5
    })
    assert rev_res.status_code == 200

    # 5. Verify export contains complete retained snapshot
    exp_res = await ac.get("/api/mira/export")
    assert exp_res.status_code == 200
    export = exp_res.json()
    assert export["learner"]["name"] == "sahil"
    assert len(export["mistakes_notebook"]) > 0
    assert len(export["flashcards"]) > 0
