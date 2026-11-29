"""What the learner knows of each Bausteine chunk: its review schedule (SM-2) and the times
they said it unprompted in a live call. The brick's mastery is derived from these, never stored."""

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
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
