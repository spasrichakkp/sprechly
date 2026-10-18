"""Conversation scenarios: the curated ones of the training level and the learner's own."""

import uuid
from collections.abc import Mapping
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.content.scenarios import CURATED_SCENARIOS
from app.core.clock import utc_now
from app.core.errors import NotFoundError
from app.core.serialization import dump_json, load_json
from app.models.mira import ExamLevel, MiraScenario, MiraTeacherConfig
from app.repositories import scenarios as scenarios_repo
from app.schemas.scenarios import ScenarioCreate, ScenarioItem
from app.services.exam.levels import normalize_exam_level

DEFAULT_SCENARIO_ID = "flat_hunting"


def scenario_fits_level(scenario: Mapping[str, Any], level: ExamLevel) -> bool:
    """Exam scenarios are shown only at their own level; everyday ones at both."""
    return scenario.get("category") != "exam" or scenario.get("cefr_level") == level.value


def _curated_item(scenario: Mapping[str, Any], active_id: str) -> ScenarioItem:
    return ScenarioItem(
        id=scenario["id"],
        title=scenario["title"],
        category=scenario["category"],
        cefr_level=scenario["cefr_level"],
        role_description=scenario["role_description"],
        goal=scenario["goal"],
        vocabulary_hints=scenario.get("vocabulary_hints", []),
        is_custom=False,
        is_active=scenario["id"] == active_id,
    )


def _custom_item(row: MiraScenario, active_id: str, vocabulary: list[str] | None = None) -> ScenarioItem:
    return ScenarioItem(
        id=row.id,
        title=row.title,
        category=row.category,
        cefr_level=row.cefr_level,
        role_description=row.role_description,
        goal=row.goal,
        vocabulary_hints=vocabulary if vocabulary is not None else (
            load_json(row.vocabulary_hints, []) if row.vocabulary_hints else []
        ),
        is_custom=True,
        is_active=row.id == active_id,
    )


async def scenario_items(db: AsyncSession, user_id: int, cfg: MiraTeacherConfig) -> list[ScenarioItem]:
    """Curated scenarios of the training level (exam tasks only at their level), then the learner's own."""
    level = normalize_exam_level(cfg.exam_level)
    active_id = cfg.active_scenario_id
    items = [_curated_item(sc, active_id) for sc in CURATED_SCENARIOS.values() if scenario_fits_level(sc, level)]
    items += [_custom_item(row, active_id) for row in await scenarios_repo.list_users_scenarios(db, user_id)]
    return items


def create_scenario(db: AsyncSession, user_id: int, cfg: MiraTeacherConfig, data: ScenarioCreate) -> ScenarioItem:
    """Save the learner's scenario and make it the active one (caller commits)."""
    row = MiraScenario(
        id=f"custom-{uuid.uuid4().hex[:8]}",
        user_id=user_id,
        title=data.title,
        category=data.category,
        cefr_level=data.cefr_level,
        role_description=data.role_description,
        goal=data.goal,
        vocabulary_hints=dump_json(data.vocabulary_hints),
        is_custom=True,
    )
    db.add(row)
    cfg.active_scenario_id = row.id
    return _custom_item(row, row.id, list(data.vocabulary_hints))


def select_scenario(cfg: MiraTeacherConfig, scenario_id: str) -> None:
    cfg.active_scenario_id = scenario_id
    cfg.updated_at = utc_now()


async def delete_scenario(db: AsyncSession, user_id: int, cfg: MiraTeacherConfig, scenario_id: str) -> None:
    """Delete one of the learner's scenarios; an active one falls back to flat hunting."""
    row = await scenarios_repo.get_users_scenario(db, user_id, scenario_id)
    if row is None:
        raise NotFoundError("Scenario not found or not custom")
    await db.delete(row)
    if cfg.active_scenario_id == scenario_id:
        cfg.active_scenario_id = DEFAULT_SCENARIO_ID
