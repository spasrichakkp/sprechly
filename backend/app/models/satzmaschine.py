"""Satzmaschine: cached sentence analyses, one row per learner and sentence text.

A paragraph is analysed sentence by sentence; each parse is kept so the same sentence
is never sent to the model twice for this learner. ``text_hash`` is the SHA-256 of the
normalised sentence and the prompt version, so a new prompt re-analyses old sentences.
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import utc_now
from app.core.database import Base


class SatzAnalysis(Base):
    __tablename__ = "satz_analyses"
    __table_args__ = (UniqueConstraint("user_id", "text_hash", name="uq_satz_analyses_user_hash"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    text_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    sentence_text: Mapped[str] = mapped_column(Text, nullable=False)
    analysis_json: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
