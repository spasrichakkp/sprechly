"""Conversation scenarios: list, create, select, delete."""

from fastapi import APIRouter

from app.api.deps import CurrentLearner, DbSession, TeacherConfig
from app.schemas.scenarios import ScenarioCreate, ScenarioItem
from app.services.tutor.scenarios import (
    create_scenario,
    delete_scenario,
    scenario_items,
    select_scenario,
)

router = APIRouter(prefix="/api/mira", tags=["mira-scenarios"])


@router.get("/scenarios", response_model=list[ScenarioItem])
async def list_scenarios(db: DbSession, learner: CurrentLearner, cfg: TeacherConfig) -> list[ScenarioItem]:
    return await scenario_items(db, learner.id, cfg)


@router.post("/scenarios", response_model=ScenarioItem)
async def create_custom_scenario(
    data: ScenarioCreate, db: DbSession, learner: CurrentLearner, cfg: TeacherConfig
) -> ScenarioItem:
    item = create_scenario(db, learner.id, cfg, data)
    await db.commit()
    return item


@router.post("/scenarios/select/{scenario_id}", response_model=None)
async def select_active_scenario(scenario_id: str, db: DbSession, cfg: TeacherConfig) -> dict[str, str]:
    select_scenario(cfg, scenario_id)
    await db.commit()
    return {"status": "ok", "active_scenario_id": scenario_id}


@router.delete("/scenarios/{scenario_id}", response_model=None)
async def delete_custom_scenario(
    scenario_id: str, db: DbSession, learner: CurrentLearner, cfg: TeacherConfig
) -> dict[str, str]:
    await delete_scenario(db, learner.id, cfg, scenario_id)
    await db.commit()
    return {"status": "deleted", "id": scenario_id}
