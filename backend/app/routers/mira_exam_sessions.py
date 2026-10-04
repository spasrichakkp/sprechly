"""Server-side history of B1 practice rounds.

The browser upserts the exact transcript the learner sees (including edits and
coached flags) after each change. Each save carries a monotonically increasing
revision, so a delayed or retried request can never overwrite newer data.
"""

import json
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.mira import MiraExamSession, MiraExamSessionMode, MiraExamSessionStatus
from app.routers.mira import get_or_create_sahil

router = APIRouter(prefix="/api/mira/exam/sessions", tags=["mira-exam-sessions"])

# A status can only move forward; an "evaluated" round never falls back to "ended".
_STATUS_RANK = {
    MiraExamSessionStatus.RUNNING: 0,
    MiraExamSessionStatus.INTERRUPTED: 1,
    MiraExamSessionStatus.ENDED: 1,
    MiraExamSessionStatus.ARCHIVED: 1,
    MiraExamSessionStatus.EVALUATED: 2,
}


class ExamSessionTurn(BaseModel):
    role: Literal["user", "teacher"]
    content: str = Field(default="", max_length=4000)
    timestamp: str | None = Field(default=None, max_length=40)
    timeFormatted: str | None = Field(default=None, max_length=20)  # noqa: N815 - browser field
    turn_index: int = Field(default=0, ge=0, le=10000)
    edited: bool = False
    coached: bool = False

    @field_validator("role", mode="before")
    @classmethod
    def _assistant_is_teacher(cls, value: object) -> object:
        return "teacher" if value == "assistant" else value


class ExamSessionUpsert(BaseModel):
    teil: int = Field(ge=1, le=3)
    mode: MiraExamSessionMode = MiraExamSessionMode.PARTNER
    guided: bool = False
    legacy: bool = False
    topic_id: str | None = Field(default=None, max_length=100)
    topic_title: str = Field(default="", max_length=255)
    status: MiraExamSessionStatus = MiraExamSessionStatus.RUNNING
    report_id: str | None = Field(default=None, max_length=64)
    revision: int = Field(default=0, ge=0)
    started_at: datetime | None = None
    ended_at: datetime | None = None
    turns: list[ExamSessionTurn] = Field(default_factory=list, max_length=600)


class ExamSessionSummary(BaseModel):
    id: str
    round_number: int | None
    teil: int
    mode: MiraExamSessionMode
    guided: bool
    legacy: bool
    topic_id: str | None
    topic_title: str
    status: MiraExamSessionStatus
    report_id: str | None
    revision: int
    started_at: datetime | None
    ended_at: datetime | None
    updated_at: datetime
    turn_count: int
    learner_turn_count: int


class ExamSessionDetail(ExamSessionSummary):
    turns: list[ExamSessionTurn]


def _naive_utc(value: datetime | None) -> datetime | None:
    if value is None or value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


def _turns(row: MiraExamSession) -> list[ExamSessionTurn]:
    try:
        return [ExamSessionTurn.model_validate(item) for item in json.loads(row.turns_json)]
    except (ValueError, TypeError):
        return []


def _summary(row: MiraExamSession, turns: list[ExamSessionTurn]) -> dict:
    return {
        "id": row.id,
        "round_number": row.round_number,
        "teil": row.teil,
        "mode": row.mode,
        "guided": row.guided,
        "legacy": row.legacy,
        "topic_id": row.topic_id,
        "topic_title": row.topic_title,
        "status": row.status,
        "report_id": row.report_id,
        "revision": row.revision,
        "started_at": row.started_at,
        "ended_at": row.ended_at,
        "updated_at": row.updated_at,
        "turn_count": len(turns),
        "learner_turn_count": sum(1 for t in turns if t.role == "user" and t.content.strip()),
    }


@router.get("", response_model=list[ExamSessionSummary])
async def list_exam_sessions(
    teil: int | None = None, db: AsyncSession = Depends(get_db)
) -> list[dict]:
    user = await get_or_create_sahil(db)
    query = select(MiraExamSession).where(MiraExamSession.user_id == user.id)
    if teil is not None:
        query = query.where(MiraExamSession.teil == teil)
    rows = (await db.scalars(query)).all()
    ordered = sorted(
        rows, key=lambda row: (row.started_at or row.updated_at, row.id), reverse=True
    )
    return [_summary(row, _turns(row)) for row in ordered]


@router.get("/{session_id}", response_model=ExamSessionDetail)
async def get_exam_session(session_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    user = await get_or_create_sahil(db)
    row = await db.get(MiraExamSession, session_id)
    if not row or row.user_id != user.id:
        raise HTTPException(status_code=404, detail="Practice round not found")
    turns = _turns(row)
    return {**_summary(row, turns), "turns": turns}


@router.put("/{session_id}", response_model=ExamSessionSummary)
async def upsert_exam_session(
    session_id: str, data: ExamSessionUpsert, db: AsyncSession = Depends(get_db)
) -> dict:
    """Create or replace a round's snapshot; stale revisions are ignored."""
    if not session_id or len(session_id) > 80:
        raise HTTPException(status_code=422, detail="Invalid practice round id")
    try:
        return await _apply_upsert(session_id, data, db)
    except IntegrityError:
        # A concurrent first save created the row; apply this one as an update.
        await db.rollback()
        return await _apply_upsert(session_id, data, db)


async def _apply_upsert(session_id: str, data: ExamSessionUpsert, db: AsyncSession) -> dict:
    user = await get_or_create_sahil(db)
    row = await db.get(MiraExamSession, session_id)
    if row and row.user_id != user.id:
        raise HTTPException(status_code=404, detail="Practice round not found")

    if row is None:
        round_number = None
        if not data.legacy:
            highest = await db.scalar(
                select(func.max(MiraExamSession.round_number)).where(
                    MiraExamSession.user_id == user.id
                )
            )
            round_number = (highest or 0) + 1
        row = MiraExamSession(id=session_id, user_id=user.id, round_number=round_number)
        db.add(row)
    elif data.revision <= row.revision:
        return _summary(row, _turns(row))

    row.teil = data.teil
    row.mode = data.mode
    row.guided = data.guided
    row.legacy = data.legacy
    row.topic_id = data.topic_id
    row.topic_title = data.topic_title
    if row.status is None or _STATUS_RANK[data.status] >= _STATUS_RANK[row.status]:
        row.status = data.status
    row.report_id = data.report_id or row.report_id
    row.revision = data.revision
    row.started_at = _naive_utc(data.started_at) or row.started_at
    row.ended_at = _naive_utc(data.ended_at) or row.ended_at
    row.turns_json = json.dumps(
        [turn.model_dump() for turn in data.turns], ensure_ascii=False
    )
    row.updated_at = datetime.now(UTC).replace(tzinfo=None)
    await db.commit()
    await db.refresh(row)
    return _summary(row, data.turns)
