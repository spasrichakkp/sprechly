"""The voice-tutor loop of a brick call: Mira gets up to five chunks as hidden goals, and every
certain spoken turn of the learner is matched against them.

A use counts only when the learner said the chunk before Mira did in this call. A right
preposition with the wrong case is sent to the browser as a misfit and counts for nothing.
Transcribed text is matched in memory; only the credit (chunk, call, turn) is stored.
"""

import asyncio
import json
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any

from loguru import logger
from sqlalchemy.exc import IntegrityError

from app.content.bausteine import CHUNKS
from app.core.database import AsyncSessionLocal
from app.models.bausteine import BrickSpokenUse
from app.repositories import bausteine as bricks_repo
from app.services.bausteine.matching import ChunkUse, find_use

SendEvent = Callable[[dict[str, Any]], Awaitable[None]]
SaveUse = Callable[[str, int], Awaitable[None]]
_CASE_NAMES = {"A": "Akkusativ", "D": "Dativ", "G": "Genitiv"}
# Saves still running when their call ends; kept here so they finish.
_pending: set[asyncio.Task] = set()


def known_goals(chunk_ids: Sequence[str]) -> tuple[str, ...]:
    """The ids that name a brick, in order, each once."""
    return tuple(dict.fromkeys(chunk_id for chunk_id in chunk_ids if chunk_id in CHUNKS))


def goal_instructions(goals: Sequence[str]) -> str:
    """The part of Mira's instructions for a brick call."""
    lines = []
    for number, chunk_id in enumerate(goals, start=1):
        chunk = CHUNKS[chunk_id]
        cases = " + ".join(_CASE_NAMES[case] for case in chunk["needs"] if case in _CASE_NAMES)
        lines.append(f"{number}. {chunk['text']}{f' (+ {cases})' if cases else ''}: {chunk['gloss']}")
    return (
        "HIDDEN SPEAKING GOALS FOR THIS CALL (never mention them or this list):\n"
        "The learner is practising these expressions:\n" + "\n".join(lines) + "\n"
        "Steer the conversation, one question at a time, into situations in which the learner needs "
        "one of them. NEVER say one of these expressions yourself, not its verb with its preposition "
        "either: not in a question, an example, a correction or a hint, until the learner has used it. "
        "Ask about the situation with other words and wait for their answer. From your first reply on, "
        "ask such a question."
    )


def _spoken_use_saver(user_id: int, conversation_id: int) -> SaveUse:
    async def save(chunk_id: str, turn_id: int) -> None:
        async with AsyncSessionLocal() as db:
            bricks_repo.add_spoken_use(db, BrickSpokenUse(
                user_id=user_id, chunk_id=chunk_id, conversation_id=conversation_id, turn_id=turn_id,
            ))
            try:
                await db.commit()
            except IntegrityError:  # this turn's use is already stored
                await db.rollback()

    return save


class BrickGoalRelay:
    """One call's goals: who said each chunk first, and the learner's uses and misfits."""

    def __init__(
        self,
        goals: Sequence[str],
        save: SaveUse,
        *,
        session_id: str,
        history: Sequence[Mapping[str, str]] = (),
    ) -> None:
        self.goals = tuple(goals)
        self._save = save
        self._session_id = session_id
        self._said_by_mira: set[str] = set()
        self._said_by_learner: set[str] = set()
        # A resumed call: what was said before the reconnect still decides who was first.
        for message in history:
            if message["role"] == "assistant":
                self.mira_said(message["content"])
            else:
                for chunk_id, use in self._uses(message["content"]):
                    if use.misfit is None and chunk_id not in self._said_by_mira:
                        self._said_by_learner.add(chunk_id)

    def _uses(self, text: str) -> list[tuple[str, ChunkUse]]:
        found = ((chunk_id, find_use(text, CHUNKS[chunk_id]["spoken"])) for chunk_id in self.goals)
        return [(chunk_id, use) for chunk_id, use in found if use is not None]

    def mira_said(self, text: str) -> None:
        for chunk_id in self.goals:
            pattern = {**CHUNKS[chunk_id]["spoken"], "min_words": 1}
            if chunk_id not in self._said_by_learner and find_use(text, pattern):
                self._said_by_mira.add(chunk_id)

    def listening(self, save_transcript: Callable[[str, str], Awaitable[None]]) -> Callable[[str, str], Awaitable[None]]:
        """The call's transcript saver, also noting what Mira says."""

        async def save(role: str, content: str) -> None:
            if role == "assistant":
                self.mira_said(content)
            await save_transcript(role, content)

        return save

    def heard(self, text: str, turn_id: int, send: SendEvent) -> None:
        """Match a spoken turn whose words are certain; saving and sending run off the voice path."""
        events: list[dict[str, Any]] = []
        for chunk_id, use in self._uses(text):
            event: dict[str, Any] = {"chunk_id": chunk_id, "turn_id": turn_id}
            if use.misfit:
                events.append({**event, "type": "brick_misfit", "produced": use.misfit, "phrase": use.phrase})
            elif chunk_id in self._said_by_mira:
                events.append({**event, "type": "brick_prompted"})
            else:
                self._said_by_learner.add(chunk_id)
                events.append({**event, "type": "brick_hit"})
        if events:
            task = asyncio.create_task(self._deliver(events, send))
            _pending.add(task)
            task.add_done_callback(_pending.discard)

    async def _deliver(self, events: list[dict[str, Any]], send: SendEvent) -> None:
        for event in events:
            if event["type"] == "brick_hit":
                try:
                    await self._save(event["chunk_id"], event["turn_id"])
                except Exception as err:  # the call goes on; the browser must not show unsaved credit
                    logger.warning(json.dumps({
                        "event": "brick_use_save_failed", "session_id": self._session_id,
                        "chunk_id": event["chunk_id"], "turn_id": event["turn_id"],
                        "error_type": type(err).__name__, "error": str(err)[:300],
                    }))
                    continue
            try:
                await send(event)
            except Exception as err:  # the browser already hung up; the credit is saved
                logger.info(json.dumps({"event": "brick_event_not_sent", "session_id": self._session_id,
                                        "error_type": type(err).__name__}))


def brick_relay(
    user_id: int,
    conversation_id: int | None,
    goals: Sequence[str],
    *,
    session_id: str,
    history: Sequence[Mapping[str, str]] = (),
) -> BrickGoalRelay | None:
    """The relay of a brick call; None for a call without goals or without a thread."""
    if not goals or conversation_id is None:
        return None
    return BrickGoalRelay(goals, _spoken_use_saver(user_id, conversation_id), session_id=session_id, history=history)
