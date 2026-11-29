"""Group Tafel items into sessions.

A Tafel session is one page load of the app: the browser makes a new id when the
page opens and sends it with everything that can put something on the Tafel
(typed turns, live calls, finished B1 rounds, the learner's own notes). Items keep
the id in their JSON payload (``tafel_session_id``), so no extra table is needed and
a session exists exactly when something was written on its Tafel.

Items saved before sessions existed have no id; they are grouped by local calendar
day as ``legacy-YYYY-MM-DD``.
"""

import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mira import MiraWhiteboardItem
from app.repositories import whiteboard as whiteboard_repo
from app.schemas.common import TAFEL_SESSION_ID_PATTERN  # noqa: F401 (re-exported for callers)
from app.schemas.tafel import CorrectionKind

LEGACY_PREFIX = "legacy-"
# Notes that older live calls generated from Mira's own replies; never shown again.
_HIDDEN_REPLY_NOTE = re.compile(r"^mira-(live|pipecat|livekit|bracket)-")
# learner_correction "source" values → which kind of talk produced the session.
_KIND_BY_SOURCE = {"text": "einfach_reden", "live": "einfach_reden", "b1": "b1"}


@dataclass
class TafelSessionGroup:
    id: str
    items: list[tuple[MiraWhiteboardItem, dict[str, Any]]] = field(default_factory=list)

    @property
    def legacy(self) -> bool:
        return self.id.startswith(LEGACY_PREFIX)

    @property
    def corrections(self) -> list[tuple[MiraWhiteboardItem, dict[str, Any]]]:
        return [(it, data) for it, data in self.items if it.item_type == "learner_correction"]

    def summary(self) -> dict[str, Any]:
        corrections = self.corrections
        kinds = sorted(
            {
                _KIND_BY_SOURCE[source]
                for _, data in corrections
                if (source := data.get("source")) in _KIND_BY_SOURCE
            }
        )
        started = min(it.created_at for it, _ in self.items)
        last = max(it.updated_at or it.created_at for it, _ in self.items)
        return {
            "id": self.id,
            "legacy": self.legacy,
            "started_at": _utc_iso(started),
            "last_activity_at": _utc_iso(last),
            "kinds": kinds,
            "correction_count": len(corrections),
            "fix_count": sum(len(data.get("fixes") or []) for _, data in corrections),
            "rewrite_count": sum(data.get("kind") == CorrectionKind.REWRITE for _, data in corrections),
            "item_count": len(self.items),
            "correction_ids": [it.id for it, _ in corrections],
        }


def _utc_iso(value: datetime) -> str:
    return value.replace(tzinfo=UTC).isoformat()


def tafel_session_of(item: MiraWhiteboardItem, data: dict[str, Any]) -> str | None:
    """The session an item belongs to, or ``None`` for notes that are never shown."""
    if item.created_by == "mira" and _HIDDEN_REPLY_NOTE.match(item.id):
        return None
    session_id = data.get("tafel_session_id")
    if isinstance(session_id, str) and session_id:
        return session_id
    local_day = item.created_at.replace(tzinfo=UTC).astimezone().date()
    return f"{LEGACY_PREFIX}{local_day.isoformat()}"


async def load_tafel_sessions(db: AsyncSession, user_id: int) -> dict[str, TafelSessionGroup]:
    """Every visible Tafel item of the learner, grouped by session (oldest item first)."""
    rows = await whiteboard_repo.all_items(db, user_id)
    groups: dict[str, TafelSessionGroup] = {}
    seen_notes: dict[str, set[tuple[str, str]]] = {}
    for item in rows:
        try:
            data = json.loads(item.data_json)
        except (TypeError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        session_id = tafel_session_of(item, data)
        if session_id is None:
            continue
        if item.item_type == "sticky" and item.created_by == "mira":
            # Older typed turns saved each of Mira's notes twice (server and browser).
            key = (str(data.get("title") or ""), str(data.get("text") or ""))
            notes = seen_notes.setdefault(session_id, set())
            if key in notes:
                continue
            notes.add(key)
        groups.setdefault(session_id, TafelSessionGroup(session_id)).items.append((item, data))
    return groups
