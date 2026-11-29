"""The full B2 oral exam simulation: its rating and its history record."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORAL_EXAM_ID_PATTERN
from app.schemas.exam_sessions import ExamSessionTurn


class OralPart(BaseModel):
    teil: Literal[1, 2, 3]
    topic_title: str = Field(max_length=500)
    turns: list[ExamSessionTurn] = Field(max_length=200)


class OralResultRequest(BaseModel):
    parts: list[OralPart] = Field(min_length=1, max_length=3)
    exam_id: str | None = Field(default=None, pattern=ORAL_EXAM_ID_PATTERN)  # keep the rating with this exam


class OralCriterion(BaseModel):
    name: str
    grade: Literal["A", "B", "C", "D"]
    points: int
    comment: str


class OralPartResult(BaseModel):
    teil: int
    spoke: bool
    criteria: list[OralCriterion]
    points: int  # of 21 (without pronunciation)


class OralResultResponse(BaseModel):
    parts: list[OralPartResult]
    points: int  # criteria 1-3 of all parts
    points_possible: int  # with full marks for pronunciation
    max_points: int
    pass_points: int
    verdict: Literal["passed", "failed", "open"]


class OralExamUpsert(BaseModel):
    revision: int = Field(ge=1)
    started_at: datetime | None = None
    ended_at: datetime | None = None
    warmup: list[ExamSessionTurn] = Field(default_factory=list, max_length=200)


class OralExamRecord(BaseModel):
    id: str
    started_at: datetime | None
    ended_at: datetime | None
    revision: int
    warmup: list[ExamSessionTurn]
    result: OralResultResponse | None
