"""One Teil of a Modelltest paper: prepare (generate), autosave answers, submit, listen.

The generator and the Schreiben rating are slow model calls, so every read is
committed before them and their result is saved in a short transaction afterwards.
A per-Teil lock keeps two parallel requests (prefetch + open) from generating twice.
"""

import asyncio
import json
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.content.telc_written import SECTIONS, item_numbers, plays_for
from app.core.clock import utc_now
from app.core.config import settings
from app.core.errors import (
    ConflictError,
    ForbiddenError,
    InvalidInputError,
    NotFoundError,
    ServiceUnavailableError,
)
from app.core.serialization import load_json
from app.models.mira import ExamLevel
from app.models.mock_exam import (
    MockExamMode,
    MockExamPaper,
    MockExamSection,
    MockExamSectionStatus,
    MockSection,
)
from app.repositories import mock_exams as repo
from app.schemas.mock_exam import (
    HoerenClip,
    HoerenContent,
    MockAnswersSave,
    MockPaperView,
    MockSectionView,
    MockSubmit,
    SchreibenContent,
)
from app.services.learner.api_keys import MISSING_KEY_MESSAGE, learner_openrouter_key
from app.services.llm.openrouter import model_chain
from app.services.mock_exam.audio import clip_cache_key, render_clip
from app.services.mock_exam.calls import MockExamError, log_event
from app.services.mock_exam.generation import generate_section
from app.services.mock_exam.papers import (
    add_practice_section,
    finish_if_complete,
    owned_paper,
    paper_view,
    section_content,
    section_view,
)
from app.services.mock_exam.scoring import answer_key, score_answers, section_was_answered
from app.services.mock_exam.variety import paper_context
from app.services.mock_exam.writing import evaluate_letter

TOO_MANY_PLAYS = "Diesen Hörtext hast du schon so oft gehört, wie es in der Prüfung erlaubt ist."
EXTRA_FETCHES = 1  # one more download than plays, for a dropped connection
_locks: dict[str, asyncio.Lock] = {}
WAIT_FOR_TEIL = 150.0  # seconds Sprachbausteine 2 waits for Teil 1 being written, then goes on without it


@asynccontextmanager
async def _lock(name: str) -> AsyncIterator[None]:
    lock = _locks.setdefault(name, asyncio.Lock())
    async with lock:
        yield
    if not lock.locked() and _locks.get(name) is lock:
        _locks.pop(name, None)


async def _wait_while_written(name: str) -> None:
    """Until the Teil behind lock ``name`` is written, if it is being written now (at most WAIT_FOR_TEIL)."""
    lock = _locks.get(name)
    if lock is None or not lock.locked():
        return
    try:
        await asyncio.wait_for(lock.acquire(), WAIT_FOR_TEIL)
    except TimeoutError:
        log_event("mock_exam_wait_for_teil_timeout", lock=name)
        return
    lock.release()


async def _written_teile(
    db: AsyncSession, rows: list[MockExamSection], current: MockExamSection
) -> list[tuple[MockSection, BaseModel]]:
    """The paper's other Teile as stored now (another request may have written them meanwhile)."""
    written = []
    for other in rows:
        if other is current or await repo.get_section(db, other.user_id, other.paper_id, other.section) is None:
            continue  # gone: a practice hand-in drops the Teile it did not evaluate
        await db.refresh(other)
        content = section_content(other)
        if content is not None:
            written.append((other.section, content))
    return written


def _row(rows: list[MockExamSection], section: MockSection) -> MockExamSection:
    for row in rows:
        if row.section is section:
            return row
    raise NotFoundError("Dieser Prüfungsteil gehört nicht zu dieser Prüfung.")


def clean_answers(section: MockSection, answers: Mapping[str, str]) -> dict[str, str]:
    """Only this Teil's item numbers with an allowed answer (Schreiben: the task letter and the text)."""
    if section is MockSection.SCHREIBEN:
        task = answers.get("task", "A").strip().upper()[:1]
        return {"task": task if task in "AB" else "A", "text": answers.get("text", "")[:8000]}
    allowed = SECTIONS[section]["answers"]
    numbers = {str(number) for number in item_numbers(section)}
    return {
        number: value.strip().lower()
        for number, value in answers.items()
        if number in numbers and value.strip().lower() in allowed and value.strip()
    }


async def prepare_section(
    db: AsyncSession, user_id: int, paper_id: str, section: MockSection, explanation_language: str
) -> MockSectionView:
    """The Teil's public content, generated (and verified) the first time it is asked for."""
    paper, rows = await owned_paper(db, user_id, paper_id)
    if paper.mode is MockExamMode.PRACTICE and all(row.section is not section for row in rows):
        await db.commit()  # no open read while waiting for a hand-in
        async with _lock(f"{paper_id}:submit"):
            await add_practice_section(db, user_id, paper_id, section)
        paper, rows = await owned_paper(db, user_id, paper_id)
    row = _row(rows, section)
    if row.status is not MockExamSectionStatus.PENDING:
        return section_view(paper, row)
    await db.commit()  # no open read while waiting for a parallel generation
    if section is MockSection.SPRACHBAUSTEINE_2:  # so it can avoid what Teil 1 tests
        await _wait_while_written(f"{paper_id}:{MockSection.SPRACHBAUSTEINE_1.value}")
    async with _lock(f"{paper_id}:{section.value}"):
        await db.refresh(row)
        if row.status is not MockExamSectionStatus.PENDING:
            return section_view(paper, row)
        api_key = await learner_openrouter_key(db, user_id)
        level, theme, today = paper.level, row.theme, paper.started_at.date()  # the date the PDF prints
        context = paper_context(section, await _written_teile(db, rows, row))
        await db.commit()  # end the read before the model calls
        if not api_key:
            raise ForbiddenError(MISSING_KEY_MESSAGE)
        try:
            content = await generate_section(
                section, level, theme, explanation_language, api_key, today, context
            )
        except MockExamError as err:
            # The learner's key or credit (403): the browser shows it once and stops asking.
            raise (ForbiddenError if err.account else ServiceUnavailableError)(err.detail) from err
        async with _lock(f"{paper_id}:submit"):
            # The paper may have been handed in while the model was writing.
            if await repo.get_section(db, user_id, paper_id, section) is None:
                raise ConflictError("Diese Prüfung wurde inzwischen abgegeben.")
            await db.refresh(row)
            if row.status is MockExamSectionStatus.PENDING:
                row.content_json = content.model_dump_json()
                row.status = MockExamSectionStatus.READY
                row.model = model_chain(settings.MIRA_MOCK_EXAM_MODEL)[0]
                row.updated_at = utc_now()
            await db.commit()
    return section_view(paper, row)


async def save_answers(
    db: AsyncSession, user_id: int, paper_id: str, section: MockSection, data: MockAnswersSave
) -> dict[str, int | bool]:
    """Autosave; a revision not newer than the stored one is ignored (a late request cannot undo newer answers)."""
    _paper, rows = await owned_paper(db, user_id, paper_id)
    row = _row(rows, section)
    if row.status is MockExamSectionStatus.SCORED:
        raise ConflictError("Dieser Prüfungsteil ist schon abgegeben.")
    if data.revision <= row.revision:
        return {"revision": row.revision, "saved": False}
    row.answers_json = json.dumps(clean_answers(section, data.answers), ensure_ascii=False)
    row.revision = data.revision
    row.updated_at = utc_now()
    await db.commit()
    return {"revision": row.revision, "saved": True}


def _apply_answers(row: MockExamSection, data: MockAnswersSave | None) -> None:
    if data is not None and data.revision > row.revision:
        row.answers_json = json.dumps(clean_answers(row.section, data.answers), ensure_ascii=False)
        row.revision = data.revision


def _score_objective(row: MockExamSection) -> None:
    content = section_content(row)
    if content is None or row.section is MockSection.SCHREIBEN:
        row.score = 0.0
        return
    row.score = score_answers(row.section, answer_key(row.section, content), load_json(row.answers_json, {}))


async def submit_sections(
    db: AsyncSession, user_id: int, paper_id: str, data: MockSubmit, explanation_language: str
) -> MockPaperView:
    """Score the given Teile (a Teil never opened scores 0); Schreiben is rated by the model.

    A practice paper is evaluated on what the learner worked on: a Teil that was only
    looked at (not handed in, no answer) leaves the paper instead of counting 0 points.
    """
    async with _lock(f"{paper_id}:submit"):
        paper, rows = await owned_paper(db, user_id, paper_id)
        now = utc_now()
        letter: MockExamSection | None = None
        for section in dict.fromkeys(data.sections):
            row = _row(rows, section)
            if row.status is MockExamSectionStatus.SCORED:
                continue
            _apply_answers(row, data.answers.get(section))
            if section is MockSection.SCHREIBEN and row.content_json:
                letter = row
                continue
            _score_objective(row)  # Schreiben without a generated task scores 0 here
            row.status = MockExamSectionStatus.SCORED
            row.scored_at = row.updated_at = now
        if paper.mode is MockExamMode.PRACTICE:
            rows = await _drop_unworked(db, rows, set(data.sections))
        api_key = await learner_openrouter_key(db, user_id) if letter is not None else None
        level = paper.level
        await db.commit()  # answers and objective scores are safe before the slow rating

        if letter is not None:
            await _rate_letter(letter, level, explanation_language, api_key)
            letter.status = MockExamSectionStatus.SCORED
            letter.scored_at = letter.updated_at = utc_now()
        finish_if_complete(paper, rows, utc_now())
        await db.commit()
        return paper_view(paper, rows)


async def _drop_unworked(
    db: AsyncSession, rows: list[MockExamSection], handed_in: set[MockSection]
) -> list[MockExamSection]:
    kept = []
    for row in rows:
        if row.status is MockExamSectionStatus.SCORED or row.section in handed_in or section_was_answered(row):
            kept.append(row)
        else:
            await db.delete(row)
    return kept


async def _rate_letter(
    row: MockExamSection, level: ExamLevel, explanation_language: str, api_key: str | None
) -> None:
    content = section_content(row)
    answers = load_json(row.answers_json, {})
    if not isinstance(content, SchreibenContent):
        row.score = 0.0
        return
    index = 1 if answers.get("task") == "B" and len(content.tasks) > 1 else 0
    report = await evaluate_letter(level, content.tasks[index], answers.get("text", ""), explanation_language, api_key)
    row.report_json = report.model_dump_json()
    row.score = report.score if report.assessed else 0.0


async def _hoeren_clip(
    db: AsyncSession, user_id: int, paper_id: str, section: MockSection, clip: int
) -> tuple[MockExamPaper, HoerenClip]:
    """The clip, counting the download against the telc plays while a full paper is running."""
    if SECTIONS[section]["skill"] != "hoeren":
        raise InvalidInputError("Nur Hörverstehen hat Hörtexte.")
    paper, rows = await owned_paper(db, user_id, paper_id)
    row = _row(rows, section)
    content = section_content(row)
    if row.status is MockExamSectionStatus.PENDING or not isinstance(content, HoerenContent):
        raise ConflictError("Dieser Prüfungsteil ist noch nicht erstellt.")
    if not 0 <= clip < len(content.clips):
        raise NotFoundError("Diesen Hörtext gibt es nicht.")
    if paper.mode is MockExamMode.FULL and row.status is MockExamSectionStatus.READY:
        plays = load_json(row.plays_json, {})
        used = int(plays.get(str(clip), 0))
        if used >= plays_for(section, paper.level) + EXTRA_FETCHES:
            raise ConflictError(TOO_MANY_PLAYS)
        row.plays_json = json.dumps({**plays, str(clip): used + 1})
    await db.commit()
    return paper, content.clips[clip]


async def clip_audio(db: AsyncSession, user_id: int, paper_id: str, section: MockSection, clip: int) -> bytes:
    paper, hoeren = await _hoeren_clip(db, user_id, paper_id, section, clip)
    try:
        return await render_clip(clip_cache_key(paper.id, section, clip, hoeren), hoeren)
    except MockExamError as err:
        raise ServiceUnavailableError(err.detail) from err


async def clip_script(db: AsyncSession, user_id: int, paper_id: str, section: MockSection, clip: int) -> dict:
    """The lines for the browser's own voice, only when the server audio failed (counts as a play)."""
    _paper, hoeren = await _hoeren_clip(db, user_id, paper_id, section, clip)
    return {"lines": [{"voice": line.voice, "text": line.text} for line in hoeren.lines]}
