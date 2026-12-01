"""Bausteine sentences: what the model replies, and the plates the browser draws."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator

MAX_TYPED_CHARS = 300
MAX_SENTENCE_CHARS = 400
MAX_PER_REQUEST = 5


class SentenceSource(StrEnum):
    TAFEL = "tafel"  # a corrected sentence from a talk with Mira
    GENERATED = "generated"
    TYPED = "typed"


def _clean(value: object) -> str:
    return " ".join(value.split()) if isinstance(value, str) else ""


def _items(value: object) -> list[dict]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


class ReplyAlternative(BaseModel):
    text: str = ""
    gloss: str = ""

    @field_validator("text", "gloss", mode="before")
    @classmethod
    def _cleaned(cls, value: object) -> str:
        return _clean(value)


class ReplyBrick(BaseModel):
    """One brick as the model sent it; labels it got wrong or left out become empty."""

    text: str = ""
    starts: str = ""  # "main", "sub" or "question" on the first brick of a clause
    family: str = ""
    verb: str = ""  # "finite" or "end"
    fills: str = ""
    needs: str = ""
    order: str = ""
    alternatives: list[ReplyAlternative] = Field(default_factory=list)

    @field_validator("text", mode="before")
    @classmethod
    def _cleaned(cls, value: object) -> str:
        return _clean(value)

    @field_validator("starts", "family", "verb", "order", mode="before")
    @classmethod
    def _lower(cls, value: object) -> str:
        return _clean(value).lower()

    @field_validator("fills", "needs", mode="before")
    @classmethod
    def _upper(cls, value: object) -> str:
        return "".join(map(_clean, value)).upper() if isinstance(value, list) else _clean(value).upper()

    @field_validator("alternatives", mode="before")
    @classmethod
    def _objects(cls, value: object) -> list[dict]:
        return _items(value)


class ReplySentence(BaseModel):
    sentence: str = ""
    gloss: str = ""
    bricks: list[ReplyBrick] = Field(default_factory=list)

    @field_validator("sentence", "gloss", mode="before")
    @classmethod
    def _cleaned(cls, value: object) -> str:
        return _clean(value)

    @field_validator("bricks", mode="before")
    @classmethod
    def _objects(cls, value: object) -> list[dict]:
        return _items(value)


class SwapOption(BaseModel):
    text: str
    gloss: str = ""


class SentenceBrick(BaseModel):
    text: str
    tail: str = ""  # the punctuation that follows the brick in the sentence
    family: str
    fills: str | None = None
    needs: list[str] = []
    order: str | None = None
    options: list[SwapOption] = []  # replacements a second model call accepted in this place


class PlateClause(BaseModel):
    kind: str  # main, question or sub
    leads: bool = False  # a Hauptsatz whose Vorfeld is the Nebensatz before it
    fields: dict[str, list[int]]  # p0, vf, lk, mf, rk, nf → indexes into the sentence's bricks


class Plates(BaseModel):
    """What is stored for a sentence that was split into bricks."""

    gloss: str = ""
    checked: bool = False  # the sentence and its swaps were proofread; unproofread swaps are not kept
    doubted: bool = False  # the proofreader rejected the sentence itself
    bricks: list[SentenceBrick]
    clauses: list[PlateClause]


class BrickSentenceView(BaseModel):
    id: int
    source: SentenceSource
    sentence: str
    original: str | None  # what the learner said or typed, when it differs
    said_at: datetime
    plates: Plates | None  # None: the sentence could not be split


class BrickSentenceList(BaseModel):
    sentences: list[BrickSentenceView]
    pending: int  # recent Tafel sentences still to be split
    earlier: int  # older Tafel sentences that can be brought in


class TypedSentenceRequest(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_TYPED_CHARS)


class WriteSentencesRequest(BaseModel):
    set_id: str = Field(max_length=60)
    count: int = Field(default=MAX_PER_REQUEST, ge=1, le=MAX_PER_REQUEST)
