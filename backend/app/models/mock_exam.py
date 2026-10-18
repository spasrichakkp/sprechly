"""Modelltest: generated written telc papers (Lesen, Sprachbausteine, Hören, Schreiben).

A paper is one sitting, either the full written exam (all nine Teile, timed) or a
practice paper with the Teil(e) the learner chose. Each Teil is a section row: its
generated content (answer keys and Hören transcripts included, never sent to the
browser before scoring), the learner's answers with an increasing revision, and the score.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import utc_now
from app.core.database import Base
from app.models.mira import ExamLevel, _exam_level_column


class MockSection(StrEnum):
    LESEN_1 = "lesen_1"
    LESEN_2 = "lesen_2"
    LESEN_3 = "lesen_3"
    SPRACHBAUSTEINE_1 = "sprachbausteine_1"
    SPRACHBAUSTEINE_2 = "sprachbausteine_2"
    HOEREN_1 = "hoeren_1"
    HOEREN_2 = "hoeren_2"
    HOEREN_3 = "hoeren_3"
    SCHREIBEN = "schreiben"


class MockExamMode(StrEnum):
    FULL = "full"
    PRACTICE = "practice"


class MockExamStatus(StrEnum):
    OPEN = "open"
    SCORED = "scored"


class MockExamSectionStatus(StrEnum):
    PENDING = "pending"  # not generated yet
    READY = "ready"
    SCORED = "scored"


def _enum(enum_cls: type[StrEnum], name: str) -> SqlEnum:
    return SqlEnum(
        enum_cls,
        values_callable=lambda cls: [item.value for item in cls],
        native_enum=False,
        create_constraint=True,
        name=name,
    )


class MockExamPaper(Base):
    __tablename__ = "mock_exam_papers"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)  # made by the browser
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    level: Mapped[ExamLevel] = mapped_column(_exam_level_column(), nullable=False)
    mode: Mapped[MockExamMode] = mapped_column(_enum(MockExamMode, "mock_exam_mode"), nullable=False)
    status: Mapped[MockExamStatus] = mapped_column(
        _enum(MockExamStatus, "mock_exam_status"), nullable=False, default=MockExamStatus.OPEN
    )
    total_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    passed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now, index=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)


class MockExamSection(Base):
    __tablename__ = "mock_exam_sections"
    __table_args__ = (UniqueConstraint("paper_id", "section", name="uq_mock_exam_sections_paper_section"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    paper_id: Mapped[str] = mapped_column(
        String(80), ForeignKey("mock_exam_papers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    section: Mapped[MockSection] = mapped_column(_enum(MockSection, "mock_exam_section"), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    theme: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    status: Mapped[MockExamSectionStatus] = mapped_column(
        _enum(MockExamSectionStatus, "mock_exam_section_status"),
        nullable=False,
        default=MockExamSectionStatus.PENDING,
    )
    content_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    answers_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    plays_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")  # Hören plays per clip
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    report_json: Mapped[str | None] = mapped_column(Text, nullable=True)  # Schreiben evaluation
    model: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
    scored_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
