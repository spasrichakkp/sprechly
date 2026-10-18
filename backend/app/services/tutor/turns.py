"""A typed turn with Mira, end to end: thread, context, reply, and what gets saved.

The model call (often 5–35 s) runs with no open transaction: an open SQLite
transaction would block every other write meanwhile (Tafel checks, live transcript
saves) until they fail with "database is locked".
"""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.content.scenarios import CURATED_SCENARIOS
from app.core.clock import utc_now
from app.core.errors import NotFoundError
from app.core.serialization import load_json
from app.models.mira import MiraScenario, MiraTeacherConfig
from app.models.user import User
from app.repositories import conversations as threads
from app.repositories import mistakes as mistakes_repo
from app.repositories import scenarios as scenarios_repo
from app.repositories import whiteboard as whiteboard_repo
from app.schemas.tutor import MiraTurnResponse, TurnRequest
from app.schemas.whiteboard import WhiteboardExplainRequest
from app.services.conversations import conversation_title, get_recent_thread_history
from app.services.exam.levels import normalize_exam_level
from app.services.learner.api_keys import openrouter_key_for
from app.services.learner.context import build_learner_context
from app.services.learner.identity import learner_identity
from app.services.tutor.service import mira_service

_MODE_ALIASES = {"teacher": "guided_practice", "lehrer": "guided_practice", "partner": "conversation", "sprachpartner": "conversation"}
# Mira's notes the server saves (the browser only stores their position).
_SAVED_NOTE_ACTIONS = frozenset({"create_sticky", "create_sentence_bracket"})


def active_mode(requested: str | None, cfg: MiraTeacherConfig) -> str:
    mode = requested or cfg.correction_mode
    return _MODE_ALIASES.get(mode, mode)


def scenario_details(row: MiraScenario) -> dict[str, Any]:
    return {
        "id": row.id,
        "title": row.title,
        "category": row.category,
        "cefr_level": row.cefr_level,
        "role_description": row.role_description,
        "goal": row.goal,
        "vocabulary_hints": load_json(row.vocabulary_hints, []) if row.vocabulary_hints else [],
    }


async def handle_typed_turn(
    db: AsyncSession, user: User, cfg: MiraTeacherConfig, data: TurnRequest
) -> MiraTurnResponse:
    user_text = data.user_text.strip()
    if data.conversation_id is not None:
        conversation = await threads.get_owned_conversation(db, user.id, data.conversation_id)
        if conversation is None:
            raise NotFoundError("Mira conversation not found")
    else:
        conversation = await threads.new_conversation(db, user.id, conversation_title(user_text), "mira_text")

    thread_history = await get_recent_thread_history(db, user.id, conversation.id)
    learner_context = await build_learner_context(db, user.id, exclude_conversation_id=conversation.id)
    scenario_id = data.scenario or cfg.active_scenario_id
    details = None
    if scenario_id not in CURATED_SCENARIOS:
        row = await scenarios_repo.get_users_scenario(db, user.id, scenario_id)
        details = scenario_details(row) if row else None
    exam_level = normalize_exam_level(cfg.exam_level)
    settings_snapshot = (cfg.cefr_level, cfg.tone, data.explanation_language or cfg.explanation_language)

    await db.commit()  # commit the new thread; no open transaction during the model call
    response = await mira_service.generate_turn(
        user_text=user_text,
        mode=active_mode(data.mode, cfg),
        scenario=scenario_id,
        scenario_details=details,
        sahil_level=settings_snapshot[0],
        character_tone=settings_snapshot[1],
        explanation_language=settings_snapshot[2],
        history=thread_history,
        learner_context=str(learner_context["prompt"]),
        openrouter_api_key=openrouter_key_for(user),
        openrouter_model=data.openrouter_model,
        exam_level=exam_level,
        learner=learner_identity(user),
    )

    # The Tafel check of the same text owns the notebook entry (TurnRequest.tafel_checked).
    if not data.tafel_checked:
        mistakes_repo.add_corrections(db, user.id, response.corrections)
    _save_mira_notes(db, user.id, scenario_id, data.tafel_session_id, response)
    threads.add_message(db, user.id, conversation.id, "user", user_text)
    threads.add_message(db, user.id, conversation.id, "assistant", response.german_text)
    if conversation.title == "Gespräch mit Mira":
        conversation.title = conversation_title(user_text)
    conversation.updated_at = utc_now()
    response.conversation_id = conversation.id
    await db.commit()
    return response


def _save_mira_notes(
    db: AsyncSession, user_id: int, scenario_id: str, tafel_session_id: str | None, response: MiraTurnResponse
) -> None:
    """The server owns Mira's board notes: the browser draws each one under the returned
    item_id and only updates its position, so a note is stored once. No position is
    stored here; the board places it where it does not cover anything."""
    for action in response.board_actions:
        if action.action not in _SAVED_NOTE_ACTIONS:
            continue
        action.item_id = f"wb-{uuid.uuid4().hex[:10]}"
        note: dict[str, Any] = {
            "color": action.color,
            "title": action.title,
            "text": action.text,
            "bracket_data": action.bracket_data,
        }
        if tafel_session_id:
            note["tafel_session_id"] = tafel_session_id
        whiteboard_repo.add_item(
            db,
            item_id=action.item_id,
            user_id=user_id,
            scenario_id=scenario_id,
            item_type=action.action.replace("create_", ""),
            data=note,
            created_by="mira",
        )


async def explain_board_item(
    db: AsyncSession, user: User, cfg: MiraTeacherConfig, data: WhiteboardExplainRequest
) -> MiraTurnResponse:
    """'Ask Mira about this' on a board item: a guided explanation plus new board notes."""
    scenario_id = data.scenario_id or cfg.active_scenario_id
    level, tone = cfg.cefr_level, cfg.tone
    language = data.language or cfg.explanation_language
    await db.commit()  # no open transaction during the model call
    response = await mira_service.generate_turn(
        user_text=f"Erkläre mir bitte diesen Inhalt von meiner Tafel: '{data.content}'",
        mode="guided_practice",
        scenario=scenario_id,
        sahil_level=level,
        character_tone=tone,
        explanation_language=language,
        learner=learner_identity(user),
    )
    for action in response.board_actions:
        whiteboard_repo.add_item(
            db,
            item_id=f"wb-{uuid.uuid4().hex[:10]}",
            user_id=user.id,
            scenario_id=scenario_id,
            item_type=action.action.replace("create_", ""),
            data={
                "x": action.x,
                "y": action.y,
                "color": action.color,
                "title": action.title,
                "text": action.text,
                "bracket_data": action.bracket_data,
            },
            created_by="mira",
        )
    await db.commit()
    return response
