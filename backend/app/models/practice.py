"""What the learner practised and when: review-card ratings and mistakes fixed in the practice
widget. The "Heute" plan and the progress view count them; nothing else records a review."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import utc_now
from app.core.database import Base


class PracticeKind(StrEnum):
    CARD_REVIEW = "card_review"  # a review card rated (SM-2)
    OWN_FIX = "own_fix"  # a mistake fixed in the practice widget (chat, Tafel, report, plan)


class PracticeOutcome(StrEnum):
    CORRECT = "correct"  # right; a card rated 3 or better
    ACCEPTED = "accepted"  # the learner kept their own wording after comparing it with Mira's
    REVEALED = "revealed"  # the solution was shown
    WRONG = "wrong"  # a different answer; a card rated below 3


def _enum(enum_cls: type[StrEnum], name: str) -> SqlEnum:
    return SqlEnum(
        enum_cls,
        values_callable=lambda cls: [item.value for item in cls],
        native_enum=False,
        create_constraint=True,
        name=name,
    )


class PracticeEvent(Base):
    __tablename__ = "practice_events"
    # An own fix carries the browser's id, so a later "accepted" replaces its "wrong".
    __table_args__ = (UniqueConstraint("user_id", "ref", name="uq_practice_events_user_ref"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    kind: Mapped[PracticeKind] = mapped_column(_enum(PracticeKind, "practice_kind"), nullable=False)
    outcome: Mapped[PracticeOutcome] = mapped_column(_enum(PracticeOutcome, "practice_outcome"), nullable=False)
    ref: Mapped[str | None] = mapped_column(String(80), nullable=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    quality: Mapped[int | None] = mapped_column(Integer, nullable=True)  # card reviews: the SM-2 rating
    hints_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
