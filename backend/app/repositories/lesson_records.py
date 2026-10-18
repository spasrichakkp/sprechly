"""Exercise results of the lessons (``mira_lesson_records``)."""

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mira import MiraLessonRecord


async def delete_all(db: AsyncSession, user_id: int) -> None:
    await db.execute(delete(MiraLessonRecord).where(MiraLessonRecord.user_id == user_id))
