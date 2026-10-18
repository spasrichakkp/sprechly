"""Tests for Mira Shared Interactive Whiteboard (Miro-style canvas) APIs."""
import pytest


from app.services.tutor.service import mira_service


@pytest.mark.asyncio
async def test_whiteboard_crud_operations(client, monkeypatch):
    async def mock_call_llm(*args, **kwargs):
        return None

    monkeypatch.setattr(mira_service, "_call_llm_turn", mock_call_llm)
    # 1. Create a sticky note
    sticky_payload = {
        "item_type": "sticky",
        "scenario_id": "flat_hunting",
        "data": {
            "x": 200,
            "y": 150,
            "width": 220,
            "height": 180,
            "color": "#fef08a",
            "title": "Mietrecht Regel",
            "text": "Kaution darf maximal 3 Kaltmieten betragen."
        },
        "created_by": "student"
    }
    create_res = await client.post("/api/mira/whiteboard/item", json=sticky_payload)
    assert create_res.status_code == 200
    created = create_res.json()
    item_id = created["id"]
    assert created["item_type"] == "sticky"
    assert created["data"]["title"] == "Mietrecht Regel"

    # 2. Retrieve whiteboard items
    list_res = await client.get("/api/mira/whiteboard?scenario_id=flat_hunting")
    assert list_res.status_code == 200
    items = list_res.json()
    assert any(it["id"] == item_id for it in items)

    # 3. Update sticky note position
    update_payload = {
        "id": item_id,
        "item_type": "sticky",
        "scenario_id": "flat_hunting",
        "data": {
            "x": 350,
            "y": 200,
            "width": 220,
            "height": 180,
            "color": "#bae6fd",
            "title": "Mietrecht Regel (Aktualisiert)",
            "text": "Kaution darf maximal 3 Kaltmieten betragen."
        },
        "created_by": "student"
    }
    update_res = await client.post("/api/mira/whiteboard/item", json=update_payload)
    assert update_res.status_code == 200
    assert update_res.json()["data"]["x"] == 350
    assert update_res.json()["data"]["color"] == "#bae6fd"

    # 4. Student clicks 'Ask Mira about this note'
    explain_res = await client.post("/api/mira/whiteboard/explain", json={
        "item_id": item_id,
        "content": "Kaution darf maximal 3 Kaltmieten betragen. Wie wird das bezahlt?",
        "language": "pa",
        "scenario_id": "flat_hunting"
    })
    assert explain_res.status_code == 200
    explain_data = explain_res.json()
    assert "german_text" in explain_data
    assert len(explain_data["german_text"]) > 0

    # 5. Delete specific item
    del_res = await client.delete(f"/api/mira/whiteboard/item/{item_id}")
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "deleted"

    # 6. Clear board
    clear_res = await client.delete("/api/mira/whiteboard/clear")
    assert clear_res.status_code == 200
    assert clear_res.json()["status"] == "cleared"
