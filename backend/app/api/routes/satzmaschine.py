"""Satzmaschine: the X-ray reading of a German text and the KI-Tutor for marked words."""

from fastapi import APIRouter

from app.api.deps import CurrentLearner, DbSession, TeacherConfig
from app.schemas.satzmaschine import (
    SatzAnalysisResponse,
    SatzAnalyzeRequest,
    SatzExplainRequest,
    SatzExplainResponse,
    SatzPrepareRequest,
    SatzPrepareResponse,
)
from app.services.exam.levels import normalize_exam_level
from app.services.satzmaschine.service import analyze_sentences, prepare_text
from app.services.satzmaschine.tutor import explain_selection

router = APIRouter(prefix="/api/mira/satzmaschine", tags=["mira-satzmaschine"])


@router.post("/prepare", response_model=SatzPrepareResponse)
async def prepare(
    data: SatzPrepareRequest, db: DbSession, learner: CurrentLearner, cfg: TeacherConfig
) -> SatzPrepareResponse:
    """Paragraphs and sentences of a text (up to ~15,000 words), each marked cached or not. No model call."""
    return await prepare_text(
        db, learner.id, data.text,
        level=normalize_exam_level(cfg.exam_level).value, explanation_language=cfg.explanation_language,
    )


@router.post("/analyze", response_model=SatzAnalysisResponse)
async def analyze(
    data: SatzAnalyzeRequest, db: DbSession, learner: CurrentLearner, cfg: TeacherConfig
) -> SatzAnalysisResponse:
    """Readings of a batch of sentences: cached ones at once, new ones one model call each."""
    return await analyze_sentences(
        db, learner.id, data.sentences,
        level=normalize_exam_level(cfg.exam_level).value, explanation_language=cfg.explanation_language,
    )


@router.post("/explain", response_model=SatzExplainResponse)
async def explain(
    data: SatzExplainRequest, db: DbSession, learner: CurrentLearner, cfg: TeacherConfig
) -> SatzExplainResponse:
    """Three short points about the words the learner marked inside one sentence."""
    return await explain_selection(
        db, learner.id, data.sentence, data.selection,
        level=normalize_exam_level(cfg.exam_level).value, explanation_language=cfg.explanation_language,
    )
