"""Modelltest: generated written telc papers (Lesen, Sprachbausteine, Hören, Schreiben)."""

from typing import Annotated

from fastapi import APIRouter, Path, Response
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentLearner, DbSession, TeacherConfig
from app.models.mira import ExamLevel
from app.models.mock_exam import MockSection
from app.schemas.mock_exam import (
    PAPER_ID_PATTERN,
    MockAnswersSave,
    MockPaperCreate,
    MockPaperSummary,
    MockPaperView,
    MockSectionView,
    MockSubmit,
)
from app.services.mock_exam.export import paper_audio, paper_pdf
from app.services.mock_exam.papers import create_paper, list_papers, owned_paper, paper_view
from app.services.mock_exam.sections import (
    clip_audio,
    clip_script,
    prepare_section,
    save_answers,
    submit_sections,
)

router = APIRouter(prefix="/api/mira/mock-exam", tags=["mira-mock-exam"])

PaperId = Annotated[str, Path(pattern=PAPER_ID_PATTERN)]
ClipIndex = Annotated[int, Path(ge=0, le=10)]


@router.post("/papers", response_model=MockPaperView)
async def create(data: MockPaperCreate, db: DbSession, learner: CurrentLearner) -> MockPaperView:
    """A new paper at the learner's level (full simulation or practice of chosen Teile). No model call yet."""
    user_id = learner.id  # a rollback below expires the learner object
    try:
        return await create_paper(db, user_id, data)
    except IntegrityError:
        await db.rollback()  # a double click created it first: return that one
        return await create_paper(db, user_id, data)


@router.get("/papers", response_model=list[MockPaperSummary])
async def history(db: DbSession, learner: CurrentLearner, level: ExamLevel | None = None) -> list[MockPaperSummary]:
    return await list_papers(db, learner.id, level)


@router.get("/papers/{paper_id}", response_model=MockPaperView)
async def detail(paper_id: PaperId, db: DbSession, learner: CurrentLearner) -> MockPaperView:
    paper, rows = await owned_paper(db, learner.id, paper_id)
    return paper_view(paper, rows)


@router.post("/papers/{paper_id}/sections/{section}/prepare", response_model=MockSectionView)
async def prepare(
    paper_id: PaperId, section: MockSection, db: DbSession, learner: CurrentLearner, cfg: TeacherConfig
) -> MockSectionView:
    """The Teil without its key; written and checked by the model the first time (can take a minute)."""
    return await prepare_section(db, learner.id, paper_id, section, cfg.explanation_language)


@router.put("/papers/{paper_id}/sections/{section}/answers")
async def autosave(
    paper_id: PaperId, section: MockSection, data: MockAnswersSave, db: DbSession, learner: CurrentLearner
) -> dict[str, int | bool]:
    return await save_answers(db, learner.id, paper_id, section, data)


@router.post("/papers/{paper_id}/submit", response_model=MockPaperView)
async def submit(
    paper_id: PaperId, data: MockSubmit, db: DbSession, learner: CurrentLearner, cfg: TeacherConfig
) -> MockPaperView:
    """Hand in Teile: scored by the telc points; Schreiben is rated with criteria I–III."""
    return await submit_sections(db, learner.id, paper_id, data, cfg.explanation_language)


@router.get("/papers/{paper_id}/sections/{section}/clips/{clip}/audio")
async def audio(
    paper_id: PaperId, section: MockSection, clip: ClipIndex, db: DbSession, learner: CurrentLearner
) -> Response:
    """One Hören text as WAV; in a full paper only as often as telc plays it (plus one retry)."""
    wav = await clip_audio(db, learner.id, paper_id, section, clip)
    return Response(content=wav, media_type="audio/wav", headers={"Cache-Control": "private, no-store"})


@router.get("/papers/{paper_id}/sections/{section}/clips/{clip}/script")
async def script(
    paper_id: PaperId, section: MockSection, clip: ClipIndex, db: DbSession, learner: CurrentLearner
) -> dict:
    """The lines for the browser's own voice when the server audio failed; counts as a play."""
    return await clip_script(db, learner.id, paper_id, section, clip)


def _download(name: str, data: bytes, media_type: str) -> Response:
    return Response(content=data, media_type=media_type, headers={
        "Content-Disposition": f'attachment; filename="{name}"',
        "Cache-Control": "private, no-store",
    })


@router.get("/papers/{paper_id}/export/pdf")
async def export_pdf(paper_id: PaperId, db: DbSession, learner: CurrentLearner) -> Response:
    """The paper as a printable PDF; solutions and transcripts only for Teile already revealed."""
    name, data = await paper_pdf(db, learner.id, paper_id)
    return _download(name, data, "application/pdf")


@router.get("/papers/{paper_id}/export/audio")
async def export_audio(paper_id: PaperId, db: DbSession, learner: CurrentLearner) -> Response:
    """Every Hören text as MP3 in one ZIP (a full paper only after it is handed in)."""
    name, data = await paper_audio(db, learner.id, paper_id)
    return _download(name, data, "application/zip")
