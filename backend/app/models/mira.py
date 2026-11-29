"""Database models for Mira AI German Teacher."""
from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ExamLevel(StrEnum):
    """Which exam the learner trains for; the whole app follows it (header switch)."""

    B1 = "B1"
    B2 = "B2"


def _exam_level_column() -> SqlEnum:
    # VARCHAR without a CHECK constraint, so the SQLite startup step can ALTER TABLE ADD it.
    return SqlEnum(
        ExamLevel,
        values_callable=lambda enum_cls: [item.value for item in enum_cls],
        native_enum=False,
        create_constraint=False,
        length=2,
        name="mira_exam_level",
    )


class MiraLearningEvidenceKind(StrEnum):
    """Evidence events for the B1 correction notebook."""

    TARGET_OPENED = "target_opened"
    COACHED_REPEAT = "coached_repeat"
    CORRECT_USE = "correct_use"
    ERROR_RETURNED = "error_returned"


class MiraTeacherConfig(Base):
    __tablename__ = "mira_teacher_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    name: Mapped[str] = mapped_column(String(50), nullable=False, default="Mira")
    tone: Mapped[str] = mapped_column(String(50), nullable=False, default="warm_demanding")
    correction_mode: Mapped[str] = mapped_column(
        String(50), nullable=False, default="conversation"
    )
    speaking_speed: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    explanation_language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")
    target_language: Mapped[str] = mapped_column(String(10), nullable=False, default="de")
    cefr_level: Mapped[str] = mapped_column(String(10), nullable=False, default="A2")
    avatar_model: Mapped[str] = mapped_column(
        String(255), nullable=False, default="/static/avatars/brunette-t.glb"
    )
    active_scenario_id: Mapped[str] = mapped_column(
        String(100), nullable=False, default="flat_hunting"
    )
    # Training goal chosen with the header switch; NULL (older rows) means B1.
    exam_level: Mapped[ExamLevel | None] = mapped_column(_exam_level_column(), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC).replace(tzinfo=None)
    )


class MiraMistake(Base):
    __tablename__ = "mira_mistakes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    corrected_text: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False, default="grammar")
    reason_english: Mapped[str] = mapped_column(Text, nullable=False)
    retry_prompt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    mastered: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC).replace(tzinfo=None)
    )


class MiraMistakeEvidence(Base):
    """A transcript-backed learning event; coached imitation is not mastery."""

    __tablename__ = "mira_mistake_evidence"
    __table_args__ = (
        UniqueConstraint("target_id", "attempt_id", name="uq_mira_mistake_evidence_attempt"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    target_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("mira_mistakes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    attempt_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    kind: Mapped[MiraLearningEvidenceKind] = mapped_column(
        SqlEnum(
            MiraLearningEvidenceKind,
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
            native_enum=False,
            create_constraint=True,
            name="mira_learning_evidence_kind",
        ),
        nullable=False,
    )
    teil: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    topic_title: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    turn_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    evidence_quote: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC).replace(tzinfo=None)
    )


class MiraScenario(Base):
    __tablename__ = "mira_scenarios"

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(
        String(50), nullable=False, default="exam"
    )  # exam, daily_life, tech_work, custom
    cefr_level: Mapped[str] = mapped_column(String(10), nullable=False, default="B1")
    role_description: Mapped[str] = mapped_column(Text, nullable=False)
    goal: Mapped[str] = mapped_column(Text, nullable=False, default="")
    vocabulary_hints: Mapped[str] = mapped_column(Text, nullable=False, default="[]")  # JSON string
    is_custom: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC).replace(tzinfo=None)
    )


class MiraWhiteboardItem(Base):
    __tablename__ = "mira_whiteboard_items"

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scenario_id: Mapped[str] = mapped_column(String(100), nullable=False, default="default")
    item_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # sticky, sentence_bracket, drawing_path, grammar_card
    data_json: Mapped[str] = mapped_column(Text, nullable=False)  # JSON payload
    created_by: Mapped[str] = mapped_column(
        String(20), nullable=False, default="student"
    )  # 'mira' | 'student'
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC).replace(tzinfo=None)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC).replace(tzinfo=None)
    )


class MiraExamSessionStatus(StrEnum):
    """Lifecycle of one B1 practice round."""

    RUNNING = "running"
    ENDED = "ended"
    INTERRUPTED = "interrupted"
    EVALUATED = "evaluated"
    ARCHIVED = "archived"  # older per-Teil transcripts imported from the browser


class MiraExamSessionMode(StrEnum):
    PARTNER = "partner"
    TEACHER = "teacher"


class MiraExamSession(Base):
    """One B1 practice round: the exact transcript the learner saw, kept server-side."""

    __tablename__ = "mira_exam_sessions"

    # Client-generated id so retries and the one-time browser import are idempotent.
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    round_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    teil: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    mode: Mapped[MiraExamSessionMode] = mapped_column(
        SqlEnum(
            MiraExamSessionMode,
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
            native_enum=False,
            create_constraint=True,
            name="mira_exam_session_mode",
        ),
        nullable=False,
        default=MiraExamSessionMode.PARTNER,
    )
    guided: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    legacy: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    topic_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    topic_title: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    status: Mapped[MiraExamSessionStatus] = mapped_column(
        SqlEnum(
            MiraExamSessionStatus,
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
            native_enum=False,
            create_constraint=True,
            name="mira_exam_session_status",
        ),
        nullable=False,
        default=MiraExamSessionStatus.RUNNING,
    )
    report_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # The full exam (MiraOralExam) this round is a part of; NULL for a single practice round.
    exam_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    # Level the round was practised at; NULL (rounds from before B2) means B1.
    level: Mapped[ExamLevel | None] = mapped_column(_exam_level_column(), nullable=True)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    turns_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC).replace(tzinfo=None)
    )


class MiraOralExam(Base):
    """One full oral exam simulation: its warm-up and rating. Its three parts are practice rounds."""

    __tablename__ = "mira_oral_exams"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)  # chosen by the browser
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    warmup_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    result_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC).replace(tzinfo=None)
    )


class MiraExamAttempt(Base):
    __tablename__ = "mira_exam_attempts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    teil: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    topic_title: Mapped[str] = mapped_column(String(255), nullable=False)
    exam_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="partner")
    # Level the report was made for; NULL (reports from before B2) means B1.
    level: Mapped[ExamLevel | None] = mapped_column(_exam_level_column(), nullable=True)
    total_score: Mapped[int] = mapped_column(Integer, nullable=False)
    max_score: Mapped[int] = mapped_column(Integer, nullable=False, default=75)
    percentage: Mapped[int] = mapped_column(Integer, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    grade_label: Mapped[str] = mapped_column(String(50), nullable=False)
    criteria_scores_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    line_by_line_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    strengths_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    corrections_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    recommended_redemittel_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    spoken_summary_de: Mapped[str] = mapped_column(Text, nullable=False, default="")
    transcript_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    # Grammar/vocabulary/discourse skills of the level, judged per round (LevelSkillCheck).
    level_skills_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC).replace(tzinfo=None)
    )
