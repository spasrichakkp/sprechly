"""The "Heute" page in one read: today's plan, the last 14 days, the mistake map and exam results.

Daily goals are fixed and small on purpose: a plan that can be finished. Nothing here is a
grade or a certificate; progress means fewer corrections, mistakes mastered, better results.
"""

from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mira import ExamLevel
from app.repositories import flashcards as cards_repo
from app.repositories import mistakes as mistakes_repo
from app.schemas.progress import DailyGoals, TodayResponse
from app.services.progress.activity import collect_activity
from app.services.progress.days import LocalDays
from app.services.progress.plan import area_progress, exam_progress, focus_area, next_exam_part
from app.services.tafel.notebook import TAFEL_CARD_SOURCE

DAILY_GOALS = DailyGoals(cards=20, turns=20, fixes=5)


async def today_view(db: AsyncSession, user_id: int, level: ExamLevel, offset_minutes: int) -> TodayResponse:
    days = LocalDays.for_offset(offset_minutes)
    activity = await collect_activity(db, user_id, days)
    mistakes = await mistakes_repo.all_mistakes(db, user_id)
    # The review tab counts due cards by the server's date (services/srs/review.py); so does this.
    due = await cards_repo.due_cards(db, user_id, date.today())
    tafel_cards = await cards_repo.cards_from(db, user_id, TAFEL_CARD_SOURCE)
    areas = area_progress(mistakes, activity)
    exam = await exam_progress(db, user_id, level, days)
    return TodayResponse(
        date=days.today,
        level=level.value,
        goals=DAILY_GOALS,
        today=activity.days[days.today],
        cards_due=len(due),
        focus=focus_area(areas, mistakes, tafel_cards),
        next_exam=next_exam_part(exam, days.today),
        days=list(activity.days.values()),
        streak=activity.streak(days.today),
        weeks=activity.weeks(days.today),
        areas=areas,
        exam=exam,
    )
