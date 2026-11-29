"""The Bausteine tab: chunk sets with the learner's progress, and review results."""

from datetime import date
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class Mastery(StrEnum):
    """A brick's fill, derived from the review schedule and unprompted speech."""

    NEW = "new"
    LEARNING = "learning"
    KNOWN = "known"
    AUTOMATIC = "automatic"


class ReviewOutcome(StrEnum):
    CORRECT = "correct"  # right at once
    HELPED = "helped"  # right after a hint or a second try
    WRONG = "wrong"  # a different answer, or the solution was shown


class BrickState(BaseModel):
    mastery: Mastery = Mastery.NEW
    reviews: int = 0
    due: date | None = None  # None until the first review
    is_due: bool = False
    spoken: int = 0  # times said unprompted in a live call
    spoken_sessions: int = 0


class CaseForms(BaseModel):
    N: str
    A: str
    D: str
    G: str


class ClauseChoice(BaseModel):
    right: str
    wrong: str


class ChunkView(BaseModel):
    id: str
    family: str
    text: str
    gloss: str
    example: str
    example_gloss: str
    needs: list[str]
    fills: str | None
    order: str | None
    forms: CaseForms | None
    partner: CaseForms | None
    clause: ClauseChoice | None
    usage: str = Field(serialization_alias="register")
    verified_by: str | None
    state: BrickState


class BrickSpec(BaseModel):
    text: str
    family: str
    needs: list[str] = []
    fills: str | None = None
    order: str | None = None
    part: str | None = None


class Constituent(BaseModel):
    bricks: list[BrickSpec]
    can_open: bool


class SentenceView(BaseModel):
    id: str
    chunk_id: str
    kind: Literal["main", "question", "sub"]
    sentence: str
    gloss: str
    left: BrickSpec
    right: BrickSpec | None
    middle: list[Constituent]
    opens: int | None


class BrickSetView(BaseModel):
    id: str
    title: str
    subtitle: str
    chunks: list[ChunkView]
    sentences: list[SentenceView]
    goals: list[str]  # chunk ids to give Mira as goals for a call, most useful first


class BausteineResponse(BaseModel):
    date: date  # the server's date, which the review schedule uses
    level: str
    goal_limit: int
    sets: list[BrickSetView]


class BrickReviewRequest(BaseModel):
    chunk_id: str = Field(max_length=60)
    outcome: ReviewOutcome
