"""The Bausteine tab: chunk sets with the learner's progress, review results, and sentences
shown as bricks."""

from fastapi import APIRouter

from app.api.deps import CurrentLearner, DbSession, TeacherConfig
from app.schemas.bausteine import BausteineResponse, BrickReviewRequest, BrickState
from app.schemas.brick_sentences import (
    BrickSentenceList,
    BrickSentenceView,
    SentenceSource,
    TypedSentenceRequest,
    WriteSentencesRequest,
)
from app.services.bausteine.progress import bausteine_view, review_brick
from app.services.bausteine.sentences import (
    add_typed_sentence,
    collect_sentences,
    list_sentences,
    remove_sentence,
    split_again,
    write_sentences,
)
from app.services.exam.levels import normalize_exam_level

router = APIRouter(prefix="/api/mira/bausteine", tags=["mira-bausteine"])


@router.get("", response_model=BausteineResponse)
async def get_bausteine(db: DbSession, learner: CurrentLearner, config: TeacherConfig) -> BausteineResponse:
    """The brick sets of the practised level with each brick's mastery."""
    return await bausteine_view(db, learner.id, normalize_exam_level(config.exam_level).value)


@router.post("/review", response_model=BrickState)
async def post_brick_review(data: BrickReviewRequest, db: DbSession, learner: CurrentLearner) -> BrickState:
    """How an exercise with one brick ended; schedules its next review."""
    return await review_brick(db, learner.id, data.chunk_id, data.outcome)


@router.get("/sentences", response_model=BrickSentenceList)
async def get_sentences(db: DbSession, learner: CurrentLearner, source: SentenceSource) -> BrickSentenceList:
    """One source's sentences, and how many Tafel sentences are still to be collected."""
    return await list_sentences(db, learner.id, source)


@router.post("/sentences", response_model=BrickSentenceView)
async def post_typed_sentence(
    data: TypedSentenceRequest, db: DbSession, learner: CurrentLearner, config: TeacherConfig
) -> BrickSentenceView:
    """A typed sentence, corrected where needed, as bricks."""
    level = normalize_exam_level(config.exam_level).value
    return await add_typed_sentence(db, learner.id, level, data.text)


@router.post("/sentences/write", response_model=list[BrickSentenceView])
async def post_write_sentences(
    data: WriteSentencesRequest, db: DbSession, learner: CurrentLearner, config: TeacherConfig
) -> list[BrickSentenceView]:
    """New sentences on one brick set's topic."""
    level = normalize_exam_level(config.exam_level).value
    return await write_sentences(db, learner.id, level, data.set_id, data.count)


@router.post("/sentences/collect", response_model=BrickSentenceList)
async def post_collect_sentences(
    db: DbSession, learner: CurrentLearner, config: TeacherConfig, earlier: bool = False
) -> BrickSentenceList:
    """Split the next corrected Tafel sentences into bricks (``earlier``: older ones)."""
    level = normalize_exam_level(config.exam_level).value
    return await collect_sentences(db, learner.id, level, earlier)


@router.post("/sentences/{sentence_id}/split", response_model=BrickSentenceView)
async def post_split_sentence(
    sentence_id: int, db: DbSession, learner: CurrentLearner, config: TeacherConfig
) -> BrickSentenceView:
    level = normalize_exam_level(config.exam_level).value
    return await split_again(db, learner.id, level, sentence_id)


@router.delete("/sentences/{sentence_id}", response_model=None)
async def delete_sentence(sentence_id: int, db: DbSession, learner: CurrentLearner) -> dict[str, int]:
    await remove_sentence(db, learner.id, sentence_id)
    return {"removed": sentence_id}
