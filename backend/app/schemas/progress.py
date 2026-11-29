"""The "Heute" page: today's plan, the week, the mistake map and exam results; practice results."""

from datetime import date

from pydantic import BaseModel, Field

from app.models.practice import PracticeOutcome

# Made by the browser per practised fix (shared/practice-log.js).
PRACTICE_REF_PATTERN = r"^fx-[A-Za-z0-9-]{6,72}$"


class PracticeResultRequest(BaseModel):
    id: str = Field(pattern=PRACTICE_REF_PATTERN)
    outcome: PracticeOutcome
    category: str = Field(default="", max_length=80)
    hints_used: int = Field(default=0, ge=0, le=5)


class DayActivity(BaseModel):
    date: date
    turns: int = 0  # what the learner said or typed to Mira (Einfach Reden and exam rounds)
    cards: int = 0  # review cards rated
    fixes: int = 0  # mistakes fixed in the practice widget (right or own wording kept)
    exam: int = 0  # Modelltest Teile scored and speaking rounds evaluated


class WeekTotals(BaseModel):
    turns: int = 0
    corrections: int = 0  # mistakes Mira corrected on the Tafel


class AreaProgress(BaseModel):
    id: str
    label: str
    open: int
    mastered: int
    this_week: int  # corrected on the Tafel in the last 7 days
    last_week: int  # in the 7 days before


class PracticeCard(BaseModel):
    """A notebook mistake to fix, in the shape of a Tafel review card (taskFromReviewCard)."""

    id: int | None = None
    source: str = "tafel"
    word: str
    definition: str
    context: str = ""
    example: str = ""
    category: str = ""


class FocusArea(BaseModel):
    id: str
    label: str
    open: int
    recent: int  # corrected in the last 14 days
    practice: list[PracticeCard]


class ExamResult(BaseModel):
    date: date
    ratio: float  # points / maximum


class ExamPartProgress(BaseModel):
    kind: str  # "oral" (Prüfungstraining) or "written" (Modelltest)
    key: str  # oral: "1".."3"; written: a MockSection value
    title: str
    results: list[ExamResult]  # oldest first, at most the last five


class NextExamPart(BaseModel):
    kind: str
    key: str
    title: str
    last_ratio: float | None  # None: never practised at this level
    practised_today: bool


class DailyGoals(BaseModel):
    cards: int
    turns: int
    fixes: int


class TodayResponse(BaseModel):
    date: date
    level: str
    goals: DailyGoals
    today: DayActivity
    cards_due: int
    focus: FocusArea | None
    next_exam: NextExamPart | None
    days: list[DayActivity]  # the last 14 days, oldest first
    streak: int  # days in a row with practice, up to today (or yesterday while today is empty)
    weeks: dict[str, WeekTotals]  # "this" (last 7 days) and "last" (the 7 before)
    areas: list[AreaProgress]
    exam: list[ExamPartProgress]
