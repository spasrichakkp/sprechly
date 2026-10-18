"""Server-owned call limits: idle timeout with a warning, and a maximum call length."""

import asyncio
import json
import time
from collections.abc import Callable
from contextlib import suppress
from typing import Any

from loguru import logger

from app.services.live.pipecat import diagnostics

# Warn this long before an idle call ends; let a reply finish this long past the maximum.
CALL_IDLE_WARNING_SECS = 30.0


CALL_MAX_DURATION_GRACE_SECS = 20.0


# A reply still "in progress" after this long lost its end frame; stop counting it as activity.
CALL_REPLY_MAX_SECS = 90.0


def _duration_label(seconds: float) -> str:
    if seconds < 60:
        return f"{round(seconds)} Sekunden"
    minutes = round(seconds / 60)
    return "1 Minute" if minutes == 1 else f"{minutes} Minuten"


class LiveCallLimits:
    """End a live call after learner inactivity or at its maximum length, and say why.

    The server owns these limits because a forgotten tab otherwise keeps
    streaming microphone audio, which Deepgram bills per minute even when it is
    silence (a muted call sends zeros). The browser gets ``session_ended``
    before the socket closes, so it does not treat the end as a dropped
    connection and reconnect.
    """

    def __init__(
        self,
        *,
        session_id: str,
        send_event: Callable[[dict[str, Any]], Any],
        end_call: Callable[[], Any],
        idle_timeout_secs: float,
        max_duration_secs: float,
        poll_secs: float = 1.0,
    ) -> None:
        self._session_id = session_id
        self._send_event = send_event
        self._end_call = end_call
        self.idle_timeout_secs = idle_timeout_secs
        self.max_duration_secs = max_duration_secs
        self._poll_secs = poll_secs
        self._started_at = self._last_activity = time.monotonic()
        self._idle_warned = False
        self._responding_since: float | None = None
        self._task: asyncio.Task | None = None
        self.ended_reason: str | None = None

    def touch(self) -> None:
        """The learner spoke or typed, or Mira replied: the call is in use."""
        self._last_activity = time.monotonic()
        self._idle_warned = False

    def response_started(self) -> None:
        self._responding_since = time.monotonic()
        self.touch()

    def response_finished(self) -> None:
        """Mira finished or was interrupted."""
        self._responding_since = None
        self.touch()

    def on_response(self, phase: str) -> None:
        """Adapter for the serializer/dispatcher ``on_response`` hook."""
        if phase == "start":
            self.response_started()
        else:
            self.response_finished()

    def start(self) -> None:
        """Start counting from now (the call is ready)."""
        if self._task is None:
            self._started_at = self._last_activity = time.monotonic()
            self._task = asyncio.create_task(self._watch())

    def stop(self) -> None:
        if self._task is not None and self._task is not asyncio.current_task():
            self._task.cancel()

    async def _send(self, event: dict[str, Any]) -> None:
        with suppress(Exception):  # socket already closed
            await self._send_event(event)

    async def _watch(self) -> None:
        while True:
            await asyncio.sleep(self._poll_secs)
            now = time.monotonic()
            elapsed = now - self._started_at
            idle_left = self.idle_timeout_secs - (now - self._last_activity)
            responding = (
                self._responding_since is not None
                and now - self._responding_since < CALL_REPLY_MAX_SECS
            )
            if elapsed >= self.max_duration_secs and (
                not responding
                or elapsed >= self.max_duration_secs + CALL_MAX_DURATION_GRACE_SECS
            ):
                await self._end("max_duration", elapsed)
                return
            if responding:
                continue  # Mira is speaking, so the call is in use
            if idle_left <= 0:
                await self._end("idle", elapsed)
                return
            if idle_left <= CALL_IDLE_WARNING_SECS and not self._idle_warned:
                self._idle_warned = True
                await self._send(
                    {"type": "session_idle_warning", "seconds_left": max(1, round(idle_left))}
                )

    async def _end(self, reason: str, elapsed: float) -> None:
        self.ended_reason = reason
        if reason == "idle":
            message = (
                f"Das Gespräch wurde nach {_duration_label(self.idle_timeout_secs)} ohne "
                "Sprechen beendet, damit dein Mikrofon nicht unnötig offen bleibt. "
                "Dein Verlauf ist gespeichert."
            )
        else:
            message = (
                f"Das Gespräch hat die Höchstdauer von {_duration_label(self.max_duration_secs)} "
                "erreicht. Dein Verlauf ist gespeichert – starte einfach ein neues Gespräch."
            )
        diagnostics.log_event(
            "call_limit_reached",
            session_id=self._session_id,
            reason=reason,
            duration_ms=round(elapsed * 1000),
        )
        await self._send({"type": "session_ended", "reason": reason, "message": message})
        try:
            result = self._end_call()
            if asyncio.iscoroutine(result):
                await result
        except Exception as err:
            logger.warning(
                json.dumps({"event": "call_limit_end_failed", "session_id": self._session_id,
                            "error_type": type(err).__name__})
            )
