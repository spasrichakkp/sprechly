"""Tests for Mira Custom Scenario Hub and Exam Preparation Modules."""
import pytest


@pytest.mark.asyncio
async def test_list_scenarios_includes_curated(client):
    res = await client.get("/api/mira/scenarios")
    assert res.status_code == 200
    scenarios = res.json()
    assert len(scenarios) >= 5
    ids = [s["id"] for s in scenarios]
    assert "flat_hunting" in ids
    assert "goethe_b1_planen" in ids
    assert "goethe_b1_praesentation" in ids
    assert "tech_standup" in ids


from app.services.tutor.service import mira_service


@pytest.mark.asyncio
async def test_create_select_and_delete_custom_scenario(client, monkeypatch):
    async def mock_call_llm(*args, **kwargs):
        return None

    monkeypatch.setattr(mira_service, "_call_llm_turn", mock_call_llm)
    # 1. Create a custom scenario
    create_payload = {
        "title": "Gehaltsverhandlung in München",
        "category": "tech_work",
        "cefr_level": "B2",
        "role_description": "Du bist Herr Wagner, Head of Engineering bei einem Tech-Konzern in München. Sahil verhandelt sein Gehalt als Senior AI Engineer.",
        "goal": "Verhandlungsgespräch führen, Gehaltsspanne nennen, Zusatzleistungen besprechen.",
        "vocabulary_hints": ["die Gehaltsvorstellung", "das Grundgehalt", "die betriebliche Altersvorsorge", "die Weiterbildung"]
    }
    create_res = await client.post("/api/mira/scenarios", json=create_payload)
    assert create_res.status_code == 200
    created = create_res.json()
    assert created["title"] == "Gehaltsverhandlung in München"
    assert created["is_custom"] is True
    assert created["is_active"] is True
    scenario_id = created["id"]

    # 2. Check that it appears in scenarios list and is marked active
    list_res = await client.get("/api/mira/scenarios")
    assert list_res.status_code == 200
    all_scenarios = list_res.json()
    matched = next((s for s in all_scenarios if s["id"] == scenario_id), None)
    assert matched is not None
    assert matched["is_active"] is True

    # 3. Submit a turn under this scenario
    turn_res = await client.post("/api/mira/turn", json={
        "user_text": "Guten Tag Herr Wagner, ich möchte über meine Gehaltsvorstellung sprechen.",
        "mode": "conversation",
        "scenario": scenario_id
    })
    assert turn_res.status_code == 200
    turn_data = turn_res.json()
    assert "german_text" in turn_data
    assert len(turn_data["german_text"]) > 0

    # 4. Switch active scenario back to goethe_b1_planen
    sel_res = await client.post("/api/mira/scenarios/select/goethe_b1_planen")
    assert sel_res.status_code == 200
    assert sel_res.json()["active_scenario_id"] == "goethe_b1_planen"

    # 5. Delete custom scenario
    del_res = await client.delete(f"/api/mira/scenarios/{scenario_id}")
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "deleted"
