"""Tafel corrections of the learner's live sentences, checked beside the pipeline."""

import asyncio
import json
from collections.abc import Callable
from contextlib import suppress
from typing import Any

from loguru import logger

from app.services.live.pipecat import diagnostics
from app.services.tafel.analysis import analyze_learner_turn, should_check_learner_turn

# Correction checks still running when their call ends; kept here so they finish and save.
_pending_correction_checks: set[asyncio.Task] = set()


def last_reply(context: Any) -> str:
    """What Mira said last in this call's LLM context: a clue to what the learner answers."""
    for message in reversed(context.get_messages() if context else []):
        if isinstance(message, dict) and message.get("role") == "assistant":
            content = message.get("content")
            return content if isinstance(content, str) else ""
    return ""


class LearnerCorrectionRelay:
    """Check finished learner turns off the voice path and send Tafel corrections.

    A correction is saved even when the call has already ended, so the last
    sentence before hanging up still reaches the notebook.
    """

    def __init__(
        self,
        *,
        session_id: str,
        send_event: Callable[[dict[str, Any]], Any],
        on_correction: Callable[[dict[str, Any]], Any] | None = None,
        enabled: bool = True,
        api_key: str | None = None,
        level: str = "B1",
    ) -> None:
        self._session_id = session_id
        self._api_key = api_key
        self._level = level
        self._send_event = send_event
        self._on_correction = on_correction
        self._enabled = enabled
        self._call_open = True

    def check(self, learner_text: str, turn_id: int, *, spoken: bool = True, said_before: str = "") -> None:
        if not self._enabled or not self._call_open or not should_check_learner_turn(learner_text):
            return
        task = asyncio.create_task(self._run(learner_text, turn_id, spoken, said_before))
        _pending_correction_checks.add(task)
        task.add_done_callback(_pending_correction_checks.discard)

    def close(self) -> None:
        """The call ended: accept no new turns; checks in flight still save."""
        self._call_open = False

    async def _run(self, learner_text: str, turn_id: int, spoken: bool, said_before: str) -> None:
        correction = await analyze_learner_turn(
            learner_text, self._api_key, level=self._level, spoken=spoken, said_before=said_before
        )
        diagnostics.log_event(
            "learner_correction_checked",
            session_id=self._session_id,
            turn_id=turn_id,
            found=correction is not None,
            kind=correction.kind.value if correction else None,
            fix_count=len(correction.fixes) if correction else 0,
        )
        if correction is None:
            return
        payload = {
            **correction.model_dump(mode="json"),
            "turn_id": turn_id,
            "id": f"learner-correction-{self._session_id}-{turn_id}",
        }
        if self._call_open:
            with suppress(Exception):  # socket already closed; the saved card still appears
                await self._send_event(
                    {"type": "learner_correction", "turn_id": turn_id, "correction": payload}
                )
        if self._on_correction:
            try:
                result = self._on_correction(payload)
                if asyncio.iscoroutine(result):
                    await asyncio.shield(result)
            except Exception as err:
                logger.warning(
                    json.dumps({"event": "learner_correction_save_failed",
                                "session_id": self._session_id, "turn_id": turn_id,
                                "error_type": type(err).__name__, "error": str(err)[:300]})
                )
