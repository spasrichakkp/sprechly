"""History of full oral exam simulations: the warm-up the browser saves and the rating.

The three rated parts are ordinary practice rounds that carry the exam's id.
"""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import to_naive_utc, utc_now
from app.core.errors import NotFoundError
from app.core.serialization import dump_json, load_json
from app.models.mira import MiraOralExam
from app.repositories import oral_exams as exams_repo
from app.schemas.oral_exam import OralExamRecord, OralExamUpsert, OralResultResponse


def exam_record(row: MiraOralExam) -> OralExamRecord:
    return OralExamRecord(
        id=row.id,
        started_at=row.started_at,
        ended_at=row.ended_at,
        revision=row.revision,
        warmup=load_json(row.warmup_json, []),
        result=load_json(row.result_json, None) if row.result_json else None,
    )


async def require_free_id(db: AsyncSession, user_id: int, exam_id: str) -> MiraOralExam | None:
    """The learner's exam with this id, None if the id is unused; another learner's id is refused."""
    row = await exams_repo.find_exam(db, exam_id)
    if row is not None and row.user_id != user_id:
        raise NotFoundError("Oral exam not found")
    return row


async def _own_row(db: AsyncSession, user_id: int, exam_id: str) -> MiraOralExam:
    row = await require_free_id(db, user_id, exam_id)
    if row is None:
        row = MiraOralExam(id=exam_id, user_id=user_id, revision=0, started_at=utc_now())
        db.add(row)
    return row


async def upsert_oral_exam(db: AsyncSession, user_id: int, exam_id: str, data: OralExamUpsert) -> OralExamRecord:
    """Save the warm-up and times; a revision not newer than the stored one is ignored."""
    row = await _own_row(db, user_id, exam_id)
    if data.revision > row.revision:
        row.warmup_json = dump_json([turn.model_dump() for turn in data.warmup])
        row.started_at = to_naive_utc(data.started_at) or row.started_at
        row.ended_at = to_naive_utc(data.ended_at) or row.ended_at
        row.revision = data.revision
        row.updated_at = utc_now()
        await db.commit()
        await db.refresh(row)
    return exam_record(row)


async def save_oral_result(db: AsyncSession, user_id: int, exam_id: str, result: OralResultResponse) -> None:
    for attempt in (1, 2):
        row = await _own_row(db, user_id, exam_id)
        row.result_json = result.model_dump_json()
        row.updated_at = utc_now()
        try:
            await db.commit()
            return
        except IntegrityError:  # the browser's first save created the row at the same moment
            await db.rollback()
            if attempt == 2:
                raise


async def list_oral_exams(db: AsyncSession, user_id: int) -> list[OralExamRecord]:
    return [exam_record(row) for row in await exams_repo.list_exams(db, user_id)]
