"""What the learner did on each of their last days, and how often Mira corrected them.

Counted from what the app already stores: Einfach Reden messages, the turns of exam rounds,
practice events (card ratings, own fixes), scored Modelltest Teile, speaking reports and the
Tafel's correction cards (one per checked sentence with mistakes, each with its fixes).
"""

from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import to_naive_utc
from app.core.serialization import load_json
from app.models.practice import PracticeKind, PracticeOutcome
from app.repositories import conversations as threads
from app.repositories import exam_attempts as attempts_repo
from app.repositories import exam_sessions as rounds_repo
from app.repositories import mock_exams as mock_repo
from app.repositories import practice_events as events_repo
from app.repositories import whiteboard as whiteboard_repo
from app.schemas.progress import DayActivity, WeekTotals
from app.services.mock_exam.scoring import section_was_answered
from app.services.progress.areas import area_of
from app.services.progress.days import LocalDays

SPAN_DAYS = 14
WEEK_DAYS = 7
OWN_FIX_OUTCOMES = frozenset({PracticeOutcome.CORRECT, PracticeOutcome.ACCEPTED})


@dataclass
class Activity:
    days: dict[date, DayActivity]
    # Tafel corrections per (area, "this" | "last") week.
    corrections: Counter[tuple[str, str]] = field(default_factory=Counter)

    def week_of(self, day: date, today: date) -> str | None:
        back = (today - day).days
        if back < WEEK_DAYS:
            return "this"
        return "last" if back < 2 * WEEK_DAYS else None

    def weeks(self, today: date) -> dict[str, WeekTotals]:
        totals = {"this": WeekTotals(), "last": WeekTotals()}
        for day, counts in self.days.items():
            week = self.week_of(day, today)
            if week:
                totals[week].turns += counts.turns
        for (_, week), count in self.corrections.items():
            totals[week].corrections += count
        return totals

    def streak(self, today: date) -> int:
        """Days in a row with practice, ending today, or yesterday while today is still empty."""
        active = [any((c.turns, c.cards, c.fixes, c.exam)) for _, c in sorted(self.days.items(), reverse=True)]
        if active and not active[0]:
            active = active[1:]
        run = 0
        for was_active in active:
            if not was_active:
                break
            run += 1
        return run


def _turn_time(turn: dict, fallback: datetime | None) -> datetime | None:
    try:
        return to_naive_utc(datetime.fromisoformat(str(turn["timestamp"]))) if turn.get("timestamp") else fallback
    except ValueError:
        return fallback


async def collect_activity(db: AsyncSession, user_id: int, days: LocalDays) -> Activity:
    calendar = days.last_days(SPAN_DAYS)
    since = days.start_of(calendar[0])
    activity = Activity(days={day: DayActivity(date=day) for day in calendar})

    def bump(moment: datetime | None, field_name: str) -> None:
        counts = activity.days.get(days.date_of(moment)) if moment else None
        if counts is not None:
            setattr(counts, field_name, getattr(counts, field_name) + 1)

    for moment in await threads.learner_message_times(db, user_id, since):
        bump(moment, "turns")
    for exam_round in await rounds_repo.rounds_since(db, user_id, since):
        for turn in load_json(exam_round.turns_json, []):
            if isinstance(turn, dict) and turn.get("role") == "user":
                bump(_turn_time(turn, exam_round.started_at), "turns")
    for event in await events_repo.events_since(db, user_id, since):
        if event.kind == PracticeKind.CARD_REVIEW:
            bump(event.created_at, "cards")
        elif event.outcome in OWN_FIX_OUTCOMES:
            bump(event.created_at, "fixes")
    for section in await mock_repo.scored_sections(db, user_id, since=since):
        if section_was_answered(section):
            bump(section.scored_at, "exam")
    for attempt in await attempts_repo.attempts_since(db, user_id, since):
        bump(attempt.created_at, "exam")

    for item in await whiteboard_repo.learner_corrections_since(db, user_id, since):
        week = activity.week_of(days.date_of(item.created_at), days.today)
        if week is None:
            continue
        data = load_json(item.data_json, {})
        for fix in (data.get("fixes") if isinstance(data, dict) else None) or []:
            if isinstance(fix, dict):
                activity.corrections[(area_of(fix.get("category")), week)] += 1
    return activity
