"""Cached Satzmaschine sentence analyses (``satz_analyses``), scoped by learner."""

from collections.abc import Collection, Sequence

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import utc_now
from app.models.satzmaschine import SatzAnalysis

_LOOKUP_CHUNK = 500  # hashes per IN (...) query; a long text has thousands of sentences


def _chunks(text_hashes: Collection[str]) -> list[list[str]]:
    values = list(text_hashes)
    return [values[start:start + _LOOKUP_CHUNK] for start in range(0, len(values), _LOOKUP_CHUNK)]


async def cached_analyses(db: AsyncSession, user_id: int, text_hashes: Collection[str]) -> dict[str, str]:
    """Stored analysis JSON by text hash, for the hashes this learner has already analysed."""
    found: dict[str, str] = {}
    for chunk in _chunks(text_hashes):
        rows = await db.execute(
            select(SatzAnalysis.text_hash, SatzAnalysis.analysis_json).where(
                SatzAnalysis.user_id == user_id, SatzAnalysis.text_hash.in_(chunk)
            )
        )
        found.update(rows.tuples().all())
    return found


async def cached_hashes(db: AsyncSession, user_id: int, text_hashes: Collection[str]) -> set[str]:
    """Which of these hashes this learner has analysed (no JSON loaded)."""
    found: set[str] = set()
    for chunk in _chunks(text_hashes):
        rows = await db.scalars(
            select(SatzAnalysis.text_hash).where(SatzAnalysis.user_id == user_id, SatzAnalysis.text_hash.in_(chunk))
        )
        found.update(rows.all())
    return found


async def save_analysis(
    db: AsyncSession, *, user_id: int, text_hash: str, sentence_text: str, analysis_json: str, model: str
) -> None:
    """Store one analysis; a parallel request that stored the same sentence first wins."""
    await db.execute(
        insert(SatzAnalysis)
        .values(
            user_id=user_id,
            text_hash=text_hash,
            sentence_text=sentence_text,
            analysis_json=analysis_json,
            model=model,
            created_at=utc_now(),
        )
        .on_conflict_do_nothing(index_elements=["user_id", "text_hash"])
    )


async def all_analyses(db: AsyncSession, user_id: int) -> Sequence[SatzAnalysis]:
    rows = await db.scalars(
        select(SatzAnalysis).where(SatzAnalysis.user_id == user_id).order_by(SatzAnalysis.created_at.asc())
    )
    return rows.all()
