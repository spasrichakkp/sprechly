"""Saving what happens in a live call: transcripts, Mira's board notes and Tafel corrections.

Every save opens its own database session (the call outlives the request's), and a
failed save is logged with context but never ends the call.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable, Mapping
from typing import Any
from uuid import uuid4

from loguru import logger

from app.core.database import AsyncSessionLocal
from app.repositories import whiteboard
from app.services.conversations import persist_mira_message
from app.services.tafel.notebook import save_learner_correction
from app.services.tutor.board_notes import extract_live_board_actions

SaveTranscript = Callable[[str, str], Awaitable[None]]
SaveBoardNote = Callable[[dict[str, Any]], Awaitable[None]]
SendEvent = Callable[[dict[str, Any]], Awaitable[None]]


def _note_id(prefix: str) -> str:
    """Unique even for two notes in the same millisecond (the old ids collided then)."""
    return f"{prefix}-{int(time.time() * 1000)}-{uuid4().hex[:6]}"


def transcript_saver(
    user_id: int, conversation_id: int | None, provider: str, session_id: str
) -> SaveTranscript:
    """Save each spoken turn to the call's Einfach Reden thread (nothing without a thread)."""

    async def save(role: str, content: str) -> None:
        if conversation_id is None:
            return
        try:
            # Shielded: hanging up right after a turn must not cancel its save.
            await asyncio.shield(persist_mira_message(user_id, conversation_id, role, content))
        except Exception as db_err:
            logger.warning(
                f"Could not persist Mira voice transcript "
                f"(provider={provider}, session_id={session_id}, role={role}): {db_err}"
            )

    return save


async def save_board_note(
    user_id: int, scenario_id: str, item_id: str, action: Mapping[str, Any], provider: str
) -> None:
    """Save one of Mira's live board notes as a Tafel item."""
    item_type = (
        "sentence_bracket" if action.get("action") == "create_sentence_bracket" else "sticky"
    )
    try:
        async with AsyncSessionLocal() as session:
            whiteboard.add_item(
                session,
                item_id=item_id,
                user_id=user_id,
                scenario_id=scenario_id,
                item_type=item_type,
                data=action,
                created_by="mira",
            )
            await session.commit()
    except Exception as db_err:
        logger.warning(f"Could not persist {provider} whiteboard item: {db_err}")


def board_note_saver(user_id: int, scenario_id: str, provider: str) -> SaveBoardNote:
    """Save the board notes a Pipecat or LiveKit pipeline draws (ids ``mira-<provider>-…``)."""

    async def save(action: dict[str, Any]) -> None:
        await save_board_note(
            user_id, scenario_id, _note_id(f"mira-{provider}"), action, provider
        )

    return save


async def relay_board_notes(
    send: SendEvent,
    reply: str,
    *,
    turn_id: int,
    user_id: int,
    scenario_id: str,
    user_speech: str = "",
) -> None:
    """Draw the board notes of one of Mira's replies in the browser and save them."""
    for action in extract_live_board_actions(
        reply, user_speech=user_speech, include_sentence_bracket=False
    ):
        note = action.model_dump()
        await send({"type": "board_action", "action": note, "turn_id": turn_id})
        await save_board_note(
            user_id, scenario_id, _note_id(f"mira-live-{turn_id}-{action.action}"), note, "live"
        )


def learner_correction_saver(user_id: int, scenario_id: str, tafel_session_id: str | None = None):
    """Persist a live learner correction: Tafel card, notebook entries and review cards."""

    async def save(correction: dict) -> None:
        stored = {**correction, "source": "live"}
        if tafel_session_id:
            stored["tafel_session_id"] = tafel_session_id
        async with AsyncSessionLocal() as session:
            await save_learner_correction(
                session, user_id=user_id, scenario_id=scenario_id, correction=stored
            )

    return save
