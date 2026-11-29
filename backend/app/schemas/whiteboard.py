"""The Tafel: board items, sessions, typed-sentence checks and 'ask Mira' requests."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import TAFEL_SESSION_ID_PATTERN


class WhiteboardItemCreate(BaseModel):
    id: str | None = None
    item_type: str  # sticky, sentence_bracket, drawing_path, grammar_card
    scenario_id: str = "default"
    data: dict[str, Any]
    created_by: str = "student"


class WhiteboardItemResponse(BaseModel):
    id: str
    item_type: str
    scenario_id: str
    data: dict[str, Any]
    created_by: str
    created_at: datetime
    updated_at: datetime


class WhiteboardExplainRequest(BaseModel):
    item_id: str | None = None
    content: str
    # None: the explanation language saved in Settings (it used to default to Punjabi).
    language: str | None = None
    scenario_id: str = "default"


class TafelSessionSummary(BaseModel):
    id: str
    legacy: bool
    started_at: str
    last_activity_at: str
    kinds: list[Literal["einfach_reden", "b1"]]
    correction_count: int
    fix_count: int
    rewrite_count: int
    item_count: int
    correction_ids: list[str]


class TafelCheckRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    scenario_id: str = Field(default="free_conversation", max_length=100)
    tafel_session_id: str | None = Field(default=None, pattern=TAFEL_SESSION_ID_PATTERN)


class TafelCorrectionsResponse(BaseModel):
    corrections: list[dict[str, Any]]
