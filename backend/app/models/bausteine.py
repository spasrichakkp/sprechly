"""What the learner knows of each Bausteine chunk (its review schedule (SM-2) and the times
they said it unprompted in a live call; the brick's mastery is derived from these, never
stored), and the sentences collected as bricks."""

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import utc_now
from app.core.database import Base


class BrickProgress(Base):
    __tablename__ = "brick_progress"
    __table_args__ = (UniqueConstraint("user_id", "chunk_id", name="uq_brick_progress_user_chunk"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_id: Mapped[str] = mapped_column(String(60), nullable=False)
    reviews: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lapses: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    repetitions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    interval: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # days: the stability
    ease_factor: Mapped[float] = mapped_column(Float, nullable=False, default=2.5)
    next_review: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)


class BrickSpokenUse(Base):
    """One learner turn in a live call that used a chunk before Mira did. The conversation is
    the session; the id is kept without a foreign key so the credit outlives the thread."""

    __tablename__ = "brick_spoken_uses"
    __table_args__ = (
        UniqueConstraint("user_id", "chunk_id", "conversation_id", "turn_id", name="uq_brick_spoken_uses_turn"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_id: Mapped[str] = mapped_column(String(60), nullable=False)
    conversation_id: Mapped[int] = mapped_column(Integer, nullable=False)
    turn_id: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)


class BrickSentence(Base):
    """One sentence shown as bricks: corrected in a talk (Tafel), generated or typed. A removed
    sentence stays, hidden, so it is not collected from the Tafel again."""

    __tablename__ = "brick_sentences"
    __table_args__ = (UniqueConstraint("user_id", "text_key", name="uq_brick_sentences_user_text"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(10), nullable=False)
    text_key: Mapped[str] = mapped_column(String(64), nullable=False)  # hash of the sentence's words
    sentence: Mapped[str] = mapped_column(String(400), nullable=False)
    original: Mapped[str | None] = mapped_column(String(400), nullable=True)
    plates_json: Mapped[str | None] = mapped_column(Text, nullable=True)  # None: could not be split
    hidden: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    said_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
