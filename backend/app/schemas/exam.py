"""Exam evaluation: request, report (scores, line feedback, skills), targets, history."""

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.models.mira import ExamLevel


class LineEvaluation(BaseModel):
    turn_index: int = Field(..., description="Index of the user's turn in the dialogue")
    spoken_text: str = Field(..., description="Exact line or sentence spoken by the candidate")
    verdict: Literal["correct", "acceptable_variation", "needs_correction", "unassessed"] = Field(
        ...,
        description="Evaluation verdict: 'correct' (sound German at the practised level), 'acceptable_variation' (conversational / topicalized / colloquial but valid), or 'needs_correction' (clear grammatical/syntactic flaw)",
    )
    assessed: bool = True
    points_awarded: float = Field(
        ..., ge=0.0, le=10.0, description="Fair score for this utterance out of 10"
    )
    rubric_note: str = Field(
        ..., description="Objective, fair explanation of why points were awarded or deducted"
    )
    improved_example: str | None = Field(
        None, description="Target German sentence if correction needed, else None"
    )


class CorrectionWorkedExample(BaseModel):
    original_text: str = Field(..., description="The learner's original spoken phrase")
    error_category: str = Field(
        ..., description="e.g., Wortstellung (V2), Kasus/Akkusativ, Dativ-Präposition, Verbendung"
    )
    explanation: str = Field(
        ..., description="Concise rule explanation in English or simple German"
    )
    corrected_example: str = Field(
        ..., description="Target German sentence formatted as a worked example"
    )


class TelcCriteriaScore(BaseModel):
    assessed: bool = True
    criterion: str = Field(
        ..., description="Practice criterion inspired by telc-style speaking tasks"
    )
    score: int = Field(..., ge=0, le=15, description="Score out of 15 points")
    max_score: int = Field(default=15)
    feedback: str = Field(..., description="Qualitative evaluation notes")


class LevelSkillCheck(BaseModel):
    """One grammar, vocabulary or discourse skill the practised level expects."""

    skill: str = Field(..., description="Skill name exactly as listed in the level checklist")
    area: Literal["grammar", "vocabulary", "discourse"] = "grammar"
    status: Literal["used_correctly", "used_with_errors", "not_shown"] = Field(
        ...,
        description="used_correctly: at least one correct use; used_with_errors: tried but wrong; not_shown: no attempt in this transcript",
    )
    evidence_quote: str | None = Field(
        None, description="Exact substring of one unedited, uncoached learner turn (null for not_shown)"
    )
    turn_index: int | None = None
    note: str = Field(default="", description="One short German sentence: what was good or how to fix/use it")


class ComparisonWithPrevious(BaseModel):
    has_previous: bool = False
    previous_attempt_id: str | None = None
    previous_created_at: str | None = None
    previous_score: int | None = None
    score_delta: int | None = None
    percentage_delta: int | None = None
    improved: bool | None = None
    summary_text: str | None = None


class ExamLearningTarget(BaseModel):
    id: int
    original_text: str
    corrected_text: str
    category: str
    reason: str
    created_at: str
    mastery_stage: Literal["new", "learning", "unstable", "stable", "mastered"] = "new"
    correct_uses: int = 0
    consecutive_correct: int = 0
    transfer_topics: list[str] = Field(default_factory=list)
    coached_sessions: int = 0
    next_step: str = ""


class MasteryTargetCheck(BaseModel):
    target_id: int = Field(..., gt=0)
    turn_index: int = Field(..., ge=1)
    outcome: Literal["correct", "error"]
    evidence_quote: str = Field(..., min_length=1, max_length=500)
    note: str = Field(default="", max_length=300)


class OverallPracticeReport(BaseModel):
    attempts_count: int
    average_score: float
    average_percentage: int
    level_label: str
    focus_areas: list[str]


class DeliveryObservations(BaseModel):
    filler_count: int = 0
    fillers: list[str] = Field(default_factory=list)
    english_code_switches: list[str] = Field(default_factory=list)
    evidence_note: str


class MarkLearningTargetRequest(BaseModel):
    mastered: bool


class CoachedPracticeRequest(BaseModel):
    teil: Literal[1, 2, 3]
    topic_title: str = Field(default="Korrekturtraining", max_length=255)
    learner_turns: list[str] = Field(default_factory=list, max_length=24)


class ExamEvaluationRequest(BaseModel):
    teil: Literal[1, 2, 3] = Field(..., description="Exam Teil 1, 2, or 3")
    topic_title: str = Field(default="Allgemeine Prüfungssituation")
    transcript: list[dict[str, Any]] = Field(
        ...,
        description="List of turns: [{'role': 'user'|'teacher', 'content': '...', 'timestamp': '...', 'turn_index': 1}]",
    )
    learner_level: str = Field(default="B1")
    exam_mode: str = Field(default="partner")
    exam_level: ExamLevel = Field(default=ExamLevel.B1, description="Practised exam level (B1 or B2)")


class ExamEvaluationResponse(BaseModel):
    transcript: list[dict[str, Any]] = Field(default_factory=list)
    assessment_source: Literal["ai", "limited"] = "ai"
    attempt_id: str | None = None
    teil: int
    topic_title: str
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    total_score: int = Field(..., ge=0, le=75, description="Total score out of 75 points")
    max_score: int = Field(default=75)
    percentage: int = Field(..., ge=0, le=100)
    passed: bool
    grade_label: str = Field(
        ..., description="Practice feedback category, not an official exam grade"
    )
    criteria_scores: list[TelcCriteriaScore]
    line_by_line: list[LineEvaluation] = Field(
        default_factory=list, description="Fair line-by-line breakdown of every candidate utterance"
    )
    strengths: list[str] = Field(..., description="Notable strengths demonstrated by the candidate")
    corrections: list[CorrectionWorkedExample] = Field(
        ..., description="Key grammatical or lexical mistakes with worked examples"
    )
    recommended_redemittel: list[str] = Field(
        ..., description="Useful phrases at the practised level for this exam part"
    )
    spoken_summary_de: str = Field(
        ...,
        description="Spoken verbal summary by the examiner (2-3 warm, professional German sentences)",
    )
    comparison_with_previous: ComparisonWithPrevious | None = None
    learning_targets: list[ExamLearningTarget] = Field(default_factory=list)
    overall_report: OverallPracticeReport | None = None
    delivery_observations: DeliveryObservations | None = None
    next_session_plan: list[str] = Field(default_factory=list)
    mastery_checks: list[MasteryTargetCheck] = Field(default_factory=list, max_length=1)
    exam_level: ExamLevel = ExamLevel.B1
    level_skills: list[LevelSkillCheck] = Field(
        default_factory=list,
        description="One entry per skill of the level checklist, judged from the learner's own sentences",
    )


class ExamAttemptSummary(BaseModel):
    assessment_source: Literal["ai", "limited"] = "ai"
    id: str
    teil: int
    topic_title: str
    exam_mode: str
    total_score: int
    max_score: int
    percentage: int
    passed: bool
    grade_label: str
    turns_count: int
    created_at: str
    score_delta_vs_previous: int | None = None
    exam_level: ExamLevel = ExamLevel.B1
