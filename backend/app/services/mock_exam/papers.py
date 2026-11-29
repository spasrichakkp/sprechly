"""Modelltest papers: create one, list them, and the view the browser gets.

A full paper has all nine Teile and the telc time blocks; a practice paper starts with
the Teile the learner chose and grows when they switch to another one. Every Teil gets its own theme, avoiding the learner's recent
ones, so each paper is new even with a deterministic model temperature.
Results (keys, explanations, transcripts) are revealed per Teil in practice and
only once the whole paper is scored in a full simulation.
"""

import json
import random
from collections.abc import Sequence
from datetime import datetime

from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.content.telc_written import (
    BLOCKS,
    SECTION_ORDER,
    SECTIONS,
    THEMES,
    WRITTEN_MAX_SCORE,
    WRITTEN_PASS_SCORE,
    block_minutes,
    instruction_for,
    plays_for,
    section_max_score,
)
from app.core.clock import utc_now
from app.core.errors import ConflictError, InvalidInputError, NotFoundError
from app.core.serialization import load_json
from app.models.mira import ExamLevel
from app.models.mock_exam import (
    MockExamMode,
    MockExamPaper,
    MockExamSection,
    MockExamSectionStatus,
    MockExamStatus,
    MockSection,
)
from app.repositories import mock_exams as repo
from app.schemas.mock_exam import (
    SECTION_CONTENT,
    MockPaperCreate,
    MockPaperSummary,
    MockPaperView,
    MockSectionView,
    WritingReport,
)
from app.services.exam.history import stored_exam_level
from app.services.mock_exam.calls import log_event
from app.services.mock_exam.scoring import section_was_answered
from app.services.mock_exam.views import item_results, public_content

RECENT_THEMES = 20
PRACTICE_PASS_SHARE = 0.6


def pick_themes(level: ExamLevel, count: int, recent: Sequence[str], rng: random.Random | None = None) -> list[str]:
    rng = rng or random.SystemRandom()
    pool = list(THEMES[level])
    fresh = [theme for theme in pool if theme not in set(recent)]
    if len(fresh) < count:  # every theme was used lately: allow repeats
        fresh = pool
    return rng.sample(fresh, count)


def section_content(row: MockExamSection) -> BaseModel | None:
    if not row.content_json:
        return None
    try:
        return SECTION_CONTENT[row.section].model_validate_json(row.content_json)
    except ValidationError:
        log_event("mock_exam_stored_content_invalid", section=row.section.value, paper=row.paper_id)
        return None


def _answers(row: MockExamSection) -> dict[str, str]:
    value = load_json(row.answers_json, {})
    return value if isinstance(value, dict) else {}


def revealed(paper: MockExamPaper) -> bool:
    return paper.mode is MockExamMode.PRACTICE or paper.status is MockExamStatus.SCORED


def section_view(paper: MockExamPaper, row: MockExamSection) -> MockSectionView:
    spec = SECTIONS[row.section]
    level = paper.level
    show = revealed(paper) and row.status is MockExamSectionStatus.SCORED
    content = section_content(row)
    answers = _answers(row)
    writing = None
    if show and row.report_json:
        writing = WritingReport.model_validate_json(row.report_json)
    return MockSectionView(
        section=row.section,
        title=spec["title"],
        skill=spec["skill"],
        focus=spec["focus"],
        instruction=instruction_for(row.section, level),
        status=row.status,
        first_item=spec["first"],
        item_count=spec["items"],
        max_score=section_max_score(row.section),
        plays=plays_for(row.section, level),
        revision=row.revision,
        answers=answers,
        content=public_content(row.section, content, level, include_transcript=show) if content else None,
        score=row.score if show else None,
        results=item_results(row.section, content, answers) if show and content and spec["items"] else None,
        writing=writing,
    )


def _max_score(paper: MockExamPaper, rows: Sequence[MockExamSection]) -> float:
    if paper.mode is MockExamMode.FULL:
        return float(WRITTEN_MAX_SCORE)
    return sum(section_max_score(row.section) for row in rows)


def _pass_score(paper: MockExamPaper, rows: Sequence[MockExamSection]) -> float:
    if paper.mode is MockExamMode.FULL:
        return float(WRITTEN_PASS_SCORE)
    return round(_max_score(paper, rows) * PRACTICE_PASS_SHARE, 1)


def writing_assessed(rows: Sequence[MockExamSection]) -> bool | None:
    for row in rows:
        if row.section is MockSection.SCHREIBEN and row.report_json:
            return WritingReport.model_validate_json(row.report_json).assessed
    return None


def paper_view(paper: MockExamPaper, rows: Sequence[MockExamSection]) -> MockPaperView:
    show = revealed(paper) and paper.status is MockExamStatus.SCORED
    blocks = [
        {"id": b["id"], "title": b["title"], "minutes": block_minutes(b, paper.level), "sections": list(b["sections"])}
        for b in BLOCKS
    ] if paper.mode is MockExamMode.FULL else []
    return MockPaperView(
        id=paper.id,
        level=paper.level,
        mode=paper.mode,
        status=paper.status,
        started_at=paper.started_at,
        submitted_at=paper.submitted_at,
        revealed=revealed(paper),
        total_score=paper.total_score if show else None,
        max_score=_max_score(paper, rows),
        pass_score=_pass_score(paper, rows),
        passed=paper.passed if show else None,
        writing_assessed=writing_assessed(rows) if show else None,
        blocks=blocks,
        sections=[section_view(paper, row) for row in rows],
    )


def finish_if_complete(paper: MockExamPaper, rows: Sequence[MockExamSection], now: datetime) -> None:
    """Total and pass mark once every Teil is scored; open writing counts as not rated."""
    if any(row.status is not MockExamSectionStatus.SCORED for row in rows):
        return
    total = round(sum(row.score or 0.0 for row in rows), 1)
    assessed = writing_assessed(rows)
    paper.status = MockExamStatus.SCORED
    paper.total_score = total
    paper.passed = None if assessed is False else total >= _pass_score(paper, rows)
    paper.submitted_at = now
    paper.updated_at = now


async def owned_paper(db: AsyncSession, user_id: int, paper_id: str) -> tuple[MockExamPaper, list[MockExamSection]]:
    paper = await repo.get_paper(db, user_id, paper_id)
    if paper is None:
        raise NotFoundError("Prüfung nicht gefunden.")
    return paper, list(await repo.sections_of(db, user_id, [paper.id]))


async def create_paper(db: AsyncSession, user_id: int, data: MockPaperCreate) -> MockPaperView:
    """A new paper at the learner's level; the same id again returns the existing paper."""
    if await repo.paper_exists_for_other_user(db, user_id, data.id):
        raise NotFoundError("Prüfung nicht gefunden.")
    existing = await repo.get_paper(db, user_id, data.id)
    if existing is not None:
        return paper_view(existing, await repo.sections_of(db, user_id, [existing.id]))
    if data.mode is MockExamMode.FULL:
        sections = list(SECTION_ORDER)
    else:
        sections = [section for section in SECTION_ORDER if section in set(data.sections)]
        if not sections:
            raise InvalidInputError("Bitte wähle mindestens einen Prüfungsteil.")
    level = await stored_exam_level(db, user_id)
    themes = pick_themes(level, len(sections), await repo.recent_themes(db, user_id, RECENT_THEMES))
    paper = MockExamPaper(id=data.id, user_id=user_id, level=level, mode=data.mode)
    db.add(paper)
    rows = [
        MockExamSection(paper_id=data.id, user_id=user_id, section=section, position=index, theme=theme)
        for index, (section, theme) in enumerate(zip(sections, themes, strict=True))
    ]
    db.add_all(rows)
    await db.commit()
    return paper_view(paper, rows)


async def add_practice_section(db: AsyncSession, user_id: int, paper_id: str, section: MockSection) -> None:
    """Every module is open in practice: a Teil the learner switches to joins the paper (telc order)."""
    paper, rows = await owned_paper(db, user_id, paper_id)
    await db.refresh(paper)  # it may have been handed in while this request waited
    if any(row.section is section for row in rows):
        return
    if paper.status is MockExamStatus.SCORED:
        raise ConflictError("Diese Prüfung ist schon abgegeben.")
    used = [*(row.theme for row in rows), *await repo.recent_themes(db, user_id, RECENT_THEMES)]
    added = MockExamSection(
        paper_id=paper.id, user_id=user_id, section=section, position=0,
        theme=pick_themes(paper.level, 1, used)[0],
    )
    db.add(added)
    for position, row in enumerate(sorted([*rows, added], key=lambda row: SECTION_ORDER.index(row.section))):
        row.position = position
    paper.updated_at = utc_now()
    await db.commit()


async def list_papers(db: AsyncSession, user_id: int, level: ExamLevel | None, limit: int = 30) -> list[MockPaperSummary]:
    papers = await repo.list_papers(db, user_id, level, limit)
    rows = await repo.sections_of(db, user_id, [paper.id for paper in papers])
    by_paper: dict[str, list[MockExamSection]] = {}
    for row in rows:
        by_paper.setdefault(row.paper_id, []).append(row)
    summaries = []
    for paper in papers:
        own = by_paper.get(paper.id, [])
        show = revealed(paper) and paper.status is MockExamStatus.SCORED
        summaries.append(MockPaperSummary(
            id=paper.id,
            level=paper.level,
            mode=paper.mode,
            status=paper.status,
            sections=[row.section for row in own],
            started_at=paper.started_at,
            submitted_at=paper.submitted_at,
            total_score=paper.total_score if show else None,
            max_score=_max_score(paper, own),
            passed=paper.passed if show else None,
            section_scores={
                row.section: row.score for row in own
                if show and row.score is not None and section_was_answered(row)
            },
        ))
    return summaries


def export_rows(papers: Sequence[MockExamPaper], rows: Sequence[MockExamSection]) -> list[dict]:
    """Every paper with its Teile for the data export (content with keys: it is the learner's own)."""
    by_paper: dict[str, list[MockExamSection]] = {}
    for row in rows:
        by_paper.setdefault(row.paper_id, []).append(row)
    return [
        {
            "id": paper.id,
            "level": paper.level.value,
            "mode": paper.mode.value,
            "status": paper.status.value,
            "started_at": str(paper.started_at),
            "submitted_at": str(paper.submitted_at),
            "total_score": paper.total_score,
            "passed": paper.passed,
            "sections": [
                {
                    "section": row.section.value,
                    "theme": row.theme,
                    "status": row.status.value,
                    "score": row.score,
                    "answers": _answers(row),
                    "content": json.loads(row.content_json) if row.content_json else None,
                    "writing_report": json.loads(row.report_json) if row.report_json else None,
                }
                for row in by_paper.get(paper.id, [])
            ],
        }
        for paper in papers
    ]
