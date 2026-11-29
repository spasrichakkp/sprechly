"""Server-side history of B1 and B2 practice rounds.

The browser upserts the exact transcript the learner sees (including edits and
coached flags) after each change. Each save carries a monotonically increasing
revision, so a delayed or retried request can never overwrite newer data.
"""

import json
import re
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import to_naive_utc, utc_now
from app.core.errors import InvalidInputError, NotFoundError
from app.models.mira import ExamLevel, MiraExamSession, MiraExamSessionStatus
from app.repositories import exam_sessions as rounds_repo
from app.schemas.exam_sessions import ExamSessionTurn, ExamSessionUpsert, RoundTafelRequest
from app.services.tafel.checks import check_learner_sentences, split_for_correction

# A status can only move forward; an "evaluated" round never falls back to "ended".
STATUS_RANK = {
    MiraExamSessionStatus.RUNNING: 0,
    MiraExamSessionStatus.INTERRUPTED: 1,
    MiraExamSessionStatus.ENDED: 1,
    MiraExamSessionStatus.ARCHIVED: 1,
    MiraExamSessionStatus.EVALUATED: 2,
}

ROUND_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def round_turns(row: MiraExamSession) -> list[ExamSessionTurn]:
    try:
        return [ExamSessionTurn.model_validate(item) for item in json.loads(row.turns_json)]
    except (ValueError, TypeError):
        return []


def round_summary(row: MiraExamSession, turns: list[ExamSessionTurn]) -> dict:
    return {
        "id": row.id,
        "round_number": row.round_number,
        "teil": row.teil,
        "level": row.level or ExamLevel.B1,  # rounds from before B2 have no level
        "mode": row.mode,
        "guided": row.guided,
        "legacy": row.legacy,
        "topic_id": row.topic_id,
        "topic_title": row.topic_title,
        "status": row.status,
        "report_id": row.report_id,
        "exam_id": row.exam_id,
        "revision": row.revision,
        "started_at": row.started_at,
        "ended_at": row.ended_at,
        "updated_at": row.updated_at,
        "turn_count": len(turns),
        "learner_turn_count": sum(1 for t in turns if t.role == "user" and t.content.strip()),
    }


async def upsert_round(db: AsyncSession, user_id: int, session_id: str, data: ExamSessionUpsert) -> dict:
    """Create or replace a round's snapshot; a revision not newer than the stored one is ignored."""
    if await rounds_repo.round_exists_for_other_user(db, user_id, session_id):
        raise NotFoundError("Practice round not found")
    row = await rounds_repo.get_round(db, user_id, session_id)
    if row is None:
        round_number = None if data.legacy else await rounds_repo.highest_round_number(db, user_id) + 1
        row = MiraExamSession(id=session_id, user_id=user_id, round_number=round_number)
        db.add(row)
    elif data.revision <= row.revision:
        return round_summary(row, round_turns(row))

    row.teil = data.teil
    row.level = data.level
    row.mode = data.mode
    row.guided = data.guided
    row.legacy = data.legacy
    row.topic_id = data.topic_id
    row.topic_title = data.topic_title
    if row.status is None or STATUS_RANK[data.status] >= STATUS_RANK[row.status]:
        row.status = data.status
    row.report_id = data.report_id or row.report_id
    row.exam_id = data.exam_id or row.exam_id
    row.revision = data.revision
    row.started_at = to_naive_utc(data.started_at) or row.started_at
    row.ended_at = to_naive_utc(data.ended_at) or row.ended_at
    row.turns_json = json.dumps([turn.model_dump() for turn in data.turns], ensure_ascii=False)
    row.updated_at = utc_now()
    await db.commit()
    await db.refresh(row)
    return round_summary(row, data.turns)


async def list_round_summaries(
    db: AsyncSession, user_id: int, level: ExamLevel | None, teil: int | None
) -> list[dict]:
    """Rounds newest first (by start, else last change)."""
    rows = await rounds_repo.list_rounds(db, user_id, level, teil)
    ordered = sorted(rows, key=lambda row: (row.started_at or row.updated_at, row.id), reverse=True)
    return [round_summary(row, round_turns(row)) for row in ordered]


async def round_detail(db: AsyncSession, user_id: int, session_id: str) -> dict:
    row = await rounds_repo.get_round(db, user_id, session_id)
    if row is None:
        raise NotFoundError("Practice round not found")
    turns = round_turns(row)
    return {**round_summary(row, turns), "turns": turns}


async def check_round_for_tafel(
    db: AsyncSession, user_id: int, session_id: str, data: RoundTafelRequest
) -> list[dict[str, Any]]:
    """Put the corrections of a finished round on the Tafel, turn by turn (a retry returns the saved cards)."""
    if not ROUND_ID_PATTERN.match(session_id):
        raise InvalidInputError("Invalid practice round id")
    row = await rounds_repo.get_round(db, user_id, session_id)
    extra_session = {"tafel_session_id": data.tafel_session_id} if data.tafel_session_id else {}
    return await check_learner_sentences(
        db,
        user_id=user_id,
        scenario_id=f"b1_teil{data.teil}",
        spoken=True,
        level=(row.level or ExamLevel.B1) if row else None,  # not saved yet: the current level
        sentences=[
            (
                f"learner-correction-b1-{session_id}-{turn.turn_index}-{index}",
                chunk,
                {"source": "b1", "turn_index": turn.turn_index, **extra_session},
            )
            for turn in data.turns
            for index, chunk in enumerate(split_for_correction(turn.content))
        ],
    )
