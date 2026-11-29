"""Modelltest (written telc exam): generated Teile, the learner's answers and the results.

The ``*Content`` models are what the generator returns and the server stores, answer
keys, explanations and Hören transcripts included. The browser only ever gets the
public view built in ``services/mock_exam/views.py`` until a Teil is scored.
"""

import re
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.models.mira import ExamLevel
from app.models.mock_exam import MockExamMode, MockExamSectionStatus, MockExamStatus, MockSection

PAPER_ID_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"
Letter = str  # validated against the Teil's answer letters in checks.py


class Lesen1Text(BaseModel):
    text: str = Field(min_length=1, max_length=3500)
    answer: Letter = Field(max_length=1)
    explanation: str = Field(default="", max_length=600)


class Lesen1Content(BaseModel):
    headlines: list[str] = Field(min_length=1, max_length=12)
    texts: list[Lesen1Text] = Field(min_length=1, max_length=8)


class ChoiceQuestion(BaseModel):
    stem: str = Field(min_length=1, max_length=400)
    options: list[str] = Field(min_length=1, max_length=4)
    answer: Letter = Field(max_length=1)
    explanation: str = Field(default="", max_length=600)
    evidence: str = Field(default="", max_length=500)  # the sentence of the text that decides it


class Lesen2Content(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=9000)
    questions: list[ChoiceQuestion] = Field(min_length=1, max_length=8)


class Lesen3Situation(BaseModel):
    text: str = Field(min_length=1, max_length=400)
    answer: Letter = Field(max_length=1)  # a–l, or x when no ad fits
    explanation: str = Field(default="", max_length=600)


class Lesen3Ad(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    text: str = Field(min_length=1, max_length=1500)


class Lesen3Content(BaseModel):
    situations: list[Lesen3Situation] = Field(min_length=1, max_length=12)
    ads: list[Lesen3Ad] = Field(min_length=1, max_length=14)


class GapChoice(BaseModel):
    options: list[str] = Field(min_length=1, max_length=4)
    answer: Letter = Field(max_length=1)
    explanation: str = Field(default="", max_length=400)


class Sprachbausteine1Content(BaseModel):
    title: str = Field(default="", max_length=200)
    text: str = Field(min_length=1, max_length=4000)  # gaps written as [21] … [30]
    gaps: list[GapChoice] = Field(min_length=1, max_length=12)


class GapWord(BaseModel):
    answer: Letter = Field(max_length=1)
    explanation: str = Field(default="", max_length=400)


class Sprachbausteine2Content(BaseModel):
    title: str = Field(default="", max_length=200)
    text: str = Field(min_length=1, max_length=5500)  # gaps written as [31] … [40]
    words: list[str] = Field(min_length=1, max_length=16)
    gaps: list[GapWord] = Field(min_length=1, max_length=12)


class HoerenLine(BaseModel):
    speaker: str = Field(min_length=1, max_length=60)
    voice: Literal["female", "male"]
    text: str = Field(min_length=1, max_length=1500)


class HoerenClip(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    lines: list[HoerenLine] = Field(min_length=1, max_length=60)


class HoerenStatement(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    answer: Literal["r", "f"]
    explanation: str = Field(default="", max_length=600)
    evidence: str = Field(default="", max_length=500)


class HoerenContent(BaseModel):
    clips: list[HoerenClip] = Field(min_length=1, max_length=6)
    statements: list[HoerenStatement] = Field(min_length=1, max_length=12)


class WritingTask(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    situation: str = Field(min_length=1, max_length=1500)  # the stimulus: an ad, a letter received …
    task: str = Field(min_length=1, max_length=500)
    leitpunkte: list[str] = Field(min_length=1, max_length=6)
    formality: Literal["informell", "halbformell", "formell"]


class SchreibenContent(BaseModel):
    tasks: list[WritingTask] = Field(min_length=1, max_length=2)


SECTION_CONTENT: dict[MockSection, type[BaseModel]] = {
    MockSection.LESEN_1: Lesen1Content,
    MockSection.LESEN_2: Lesen2Content,
    MockSection.LESEN_3: Lesen3Content,
    MockSection.SPRACHBAUSTEINE_1: Sprachbausteine1Content,
    MockSection.SPRACHBAUSTEINE_2: Sprachbausteine2Content,
    MockSection.HOEREN_1: HoerenContent,
    MockSection.HOEREN_2: HoerenContent,
    MockSection.HOEREN_3: HoerenContent,
    MockSection.SCHREIBEN: SchreibenContent,
}


_LETTER_LIST = re.compile(r"\s*[,;/]\s*|\s+(?:und|and|oder|or)\s+")
_LETTER_LIST_FULL = re.compile(r"^\s*[a-orx](?:(?:\s*[,;/]\s*|\s+(?:und|and|oder|or)\s+)[a-orx])+\s*$", re.IGNORECASE)


class SolverReply(BaseModel):
    """Per item every option a careful candidate could defend ([] = none fits)."""

    answers: dict[str, list[str]]

    @field_validator("answers", mode="before")
    @classmethod
    def _as_lists(cls, value: Any) -> Any:
        """A plain answer ("d") is a one-option list, "d, j" two; "?" or "" (the older form) means none."""
        if not isinstance(value, dict):
            return value

        def options(answer: Any) -> Any:
            if answer is None:
                return []
            if isinstance(answer, str):
                if answer.strip() in ("", "?"):
                    return []
                return _LETTER_LIST.split(answer.strip()) if _LETTER_LIST_FULL.match(answer) else [answer]
            return answer

        return {number: options(answer) for number, answer in value.items()}


# --- Schreiben evaluation -------------------------------------------------------------

class WritingCriterionGrade(BaseModel):
    criterion: Literal["leitpunkte", "kommunikative_gestaltung", "formale_richtigkeit"]
    grade: Literal["A", "B", "C", "D"]
    comment: str = Field(default="", max_length=600)


class WritingCorrection(BaseModel):
    original: str = Field(min_length=1, max_length=300)
    corrected: str = Field(min_length=1, max_length=300)
    explanation: str = Field(default="", max_length=400)


class WritingEvaluationReply(BaseModel):
    criteria: list[WritingCriterionGrade] = Field(min_length=3, max_length=3)
    leitpunkte_covered: list[bool] = Field(max_length=6)
    own_aspect: bool = False  # B2: a further aspect of the learner's choice, treated adequately
    off_topic: bool = False  # the text has nothing or hardly anything to do with the task
    # B1 bonus points (telc): above-average linguistic variety / scope of content.
    bonus_variety: bool = False
    bonus_scope: bool = False
    corrections: list[WritingCorrection] = Field(default_factory=list, max_length=10)
    summary: str = Field(default="", max_length=800)
    improved_version: str = Field(default="", max_length=4000)


class WritingReport(BaseModel):
    assessed: bool
    score: float = 0.0
    max_score: float = 45.0
    criteria: list[dict[str, Any]] = Field(default_factory=list)
    leitpunkte_covered: list[bool] = Field(default_factory=list)
    own_aspect: bool = False  # B2 only; older reports have none of these four
    off_topic: bool = False
    bonus_variety: bool = False  # only awarded ones are True
    bonus_scope: bool = False
    corrections: list[WritingCorrection] = Field(default_factory=list)
    summary: str = ""
    improved_version: str = ""
    word_count: int = 0
    message: str = ""


# --- Requests -------------------------------------------------------------------------

class MockPaperCreate(BaseModel):
    id: str = Field(pattern=PAPER_ID_PATTERN)
    mode: MockExamMode = MockExamMode.FULL
    sections: list[MockSection] = Field(default_factory=list, max_length=9)  # practice: the Teil(e) to train


class MockAnswersSave(BaseModel):
    revision: int = Field(ge=0)
    answers: dict[str, str] = Field(default_factory=dict, max_length=20)

    def cleaned(self) -> dict[str, str]:
        limit = {"text": 8000}
        return {key[:10]: value[: limit.get(key, 10)] for key, value in self.answers.items()}


class MockSubmit(BaseModel):
    sections: list[MockSection] = Field(min_length=1, max_length=9)
    answers: dict[MockSection, MockAnswersSave] = Field(default_factory=dict)


# --- Responses ------------------------------------------------------------------------

class MockSectionView(BaseModel):
    section: MockSection
    title: str
    skill: str
    focus: str
    instruction: str
    status: MockExamSectionStatus
    first_item: int
    item_count: int
    max_score: float
    plays: int = 0
    revision: int = 0
    answers: dict[str, str] = Field(default_factory=dict)
    content: dict[str, Any] | None = None  # public (no keys) until revealed
    score: float | None = None
    results: list[dict[str, Any]] | None = None  # per item, once revealed
    writing: WritingReport | None = None


class MockPaperView(BaseModel):
    id: str
    level: ExamLevel
    mode: MockExamMode
    status: MockExamStatus
    started_at: datetime | None
    submitted_at: datetime | None
    revealed: bool
    total_score: float | None
    max_score: float
    pass_score: float | None
    passed: bool | None
    writing_assessed: bool | None
    blocks: list[dict[str, Any]]
    sections: list[MockSectionView]


class MockPaperSummary(BaseModel):
    id: str
    level: ExamLevel
    mode: MockExamMode
    status: MockExamStatus
    sections: list[MockSection]
    started_at: datetime | None
    submitted_at: datetime | None
    total_score: float | None
    max_score: float
    passed: bool | None
    # Points of every answered Teil of a scored paper (an empty sheet is no practice).
    section_scores: dict[MockSection, float] = Field(default_factory=dict)
