"""Modelltest papers and their Teile (``mock_exam_papers``, ``mock_exam_sections``), scoped by learner."""

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mira import ExamLevel
from app.models.mock_exam import MockExamPaper, MockExamSection, MockSection


async def get_paper(db: AsyncSession, user_id: int, paper_id: str) -> MockExamPaper | None:
    row = await db.get(MockExamPaper, paper_id)
    return row if row is not None and row.user_id == user_id else None


async def paper_exists_for_other_user(db: AsyncSession, user_id: int, paper_id: str) -> bool:
    row = await db.get(MockExamPaper, paper_id)
    return row is not None and row.user_id != user_id


async def list_papers(db: AsyncSession, user_id: int, level: ExamLevel | None, limit: int) -> Sequence[MockExamPaper]:
    query = select(MockExamPaper).where(MockExamPaper.user_id == user_id)
    if level is not None:
        query = query.where(MockExamPaper.level == level.value)
    rows = await db.scalars(query.order_by(MockExamPaper.started_at.desc()).limit(limit))
    return rows.all()


async def all_papers(db: AsyncSession, user_id: int) -> Sequence[MockExamPaper]:
    rows = await db.scalars(
        select(MockExamPaper).where(MockExamPaper.user_id == user_id).order_by(MockExamPaper.started_at.asc())
    )
    return rows.all()


async def sections_of(db: AsyncSession, user_id: int, paper_ids: Sequence[str]) -> Sequence[MockExamSection]:
    if not paper_ids:
        return []
    rows = await db.scalars(
        select(MockExamSection)
        .where(MockExamSection.user_id == user_id, MockExamSection.paper_id.in_(list(paper_ids)))
        .order_by(MockExamSection.paper_id, MockExamSection.position)
    )
    return rows.all()


async def get_section(db: AsyncSession, user_id: int, paper_id: str, section: MockSection) -> MockExamSection | None:
    return await db.scalar(
        select(MockExamSection).where(
            MockExamSection.user_id == user_id,
            MockExamSection.paper_id == paper_id,
            MockExamSection.section == section,
        )
    )


async def recent_themes(db: AsyncSession, user_id: int, limit: int) -> list[str]:
    rows = await db.scalars(
        select(MockExamSection.theme)
        .where(MockExamSection.user_id == user_id, MockExamSection.theme != "")
        .order_by(MockExamSection.created_at.desc())
        .limit(limit)
    )
    return list(rows.all())


async def scored_sections(
    db: AsyncSession, user_id: int, level: ExamLevel | None = None, since: datetime | None = None
) -> Sequence[MockExamSection]:
    """Scored Teile (of one level or all, since a moment or ever), oldest first."""
    query = (
        select(MockExamSection)
        .join(MockExamPaper, MockExamPaper.id == MockExamSection.paper_id)
        .where(MockExamSection.user_id == user_id, MockExamSection.scored_at.is_not(None))
    )
    if level is not None:
        query = query.where(MockExamPaper.level == level.value)
    if since is not None:
        query = query.where(MockExamSection.scored_at >= since)
    rows = await db.scalars(query.order_by(MockExamSection.scored_at.asc()))
    return rows.all()
