"""Practice rounds (B1/B2): the transcript the browser saves and the history it lists."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.models.mira import ExamLevel, MiraExamSessionMode, MiraExamSessionStatus
from app.schemas.common import ORAL_EXAM_ID_PATTERN, TAFEL_SESSION_ID_PATTERN


class ExamSessionTurn(BaseModel):
    role: Literal["user", "teacher"]
    content: str = Field(default="", max_length=4000)
    timestamp: str | None = Field(default=None, max_length=40)
    timeFormatted: str | None = Field(default=None, max_length=20)  # noqa: N815 - browser field
    turn_index: int = Field(default=0, ge=0, le=10000)
    edited: bool = False
    coached: bool = False
    speaker: Literal["examiner"] | None = None  # full exam: said by the examiner, not by Mira

    @field_validator("role", mode="before")
    @classmethod
    def _assistant_is_teacher(cls, value: object) -> object:
        return "teacher" if value == "assistant" else value


class ExamSessionUpsert(BaseModel):
    teil: int = Field(ge=1, le=3)
    level: ExamLevel = ExamLevel.B1
    mode: MiraExamSessionMode = MiraExamSessionMode.PARTNER
    guided: bool = False
    legacy: bool = False
    topic_id: str | None = Field(default=None, max_length=100)
    topic_title: str = Field(default="", max_length=255)
    status: MiraExamSessionStatus = MiraExamSessionStatus.RUNNING
    report_id: str | None = Field(default=None, max_length=64)
    exam_id: str | None = Field(default=None, pattern=ORAL_EXAM_ID_PATTERN)  # a part of a full exam
    revision: int = Field(default=0, ge=0)
    started_at: datetime | None = None
    ended_at: datetime | None = None
    turns: list[ExamSessionTurn] = Field(default_factory=list, max_length=600)


class ExamSessionSummary(BaseModel):
    id: str
    round_number: int | None
    teil: int
    level: ExamLevel
    mode: MiraExamSessionMode
    guided: bool
    legacy: bool
    topic_id: str | None
    topic_title: str
    status: MiraExamSessionStatus
    report_id: str | None
    exam_id: str | None
    revision: int
    started_at: datetime | None
    ended_at: datetime | None
    updated_at: datetime
    turn_count: int
    learner_turn_count: int


class ExamSessionDetail(ExamSessionSummary):
    turns: list[ExamSessionTurn]


class RoundTafelTurn(BaseModel):
    turn_index: int = Field(ge=1, le=600)
    content: str = Field(min_length=1, max_length=4000)


class RoundTafelRequest(BaseModel):
    teil: int = Field(ge=1, le=3)
    turns: list[RoundTafelTurn] = Field(max_length=80)
    tafel_session_id: str | None = Field(default=None, pattern=TAFEL_SESSION_ID_PATTERN)


class RoundTafelResponse(BaseModel):
    corrections: list[dict[str, Any]]
