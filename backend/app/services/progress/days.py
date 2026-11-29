"""The learner's own calendar days. Timestamps are stored as naive UTC; the browser sends its
offset (``Date.getTimezoneOffset()``: minutes UTC − local, e.g. -120 in Berlin in summer), so
"today" ends at the learner's midnight. An offset, not a zone name, so Windows needs no tzdata."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Self

from app.core.clock import utc_now

MAX_OFFSET_MINUTES = 14 * 60


@dataclass(frozen=True)
class LocalDays:
    offset_minutes: int
    now: datetime  # naive UTC

    @classmethod
    def for_offset(cls, offset_minutes: int, now: datetime | None = None) -> Self:
        offset = max(-MAX_OFFSET_MINUTES, min(MAX_OFFSET_MINUTES, int(offset_minutes)))
        return cls(offset_minutes=offset, now=now or utc_now())

    def date_of(self, moment: datetime) -> date:
        return (moment - timedelta(minutes=self.offset_minutes)).date()

    @property
    def today(self) -> date:
        return self.date_of(self.now)

    def start_of(self, day: date) -> datetime:
        """The learner's midnight of day, as naive UTC."""
        return datetime.combine(day, datetime.min.time()) + timedelta(minutes=self.offset_minutes)

    def last_days(self, count: int) -> list[date]:
        """The last count days, oldest first, ending today."""
        return [self.today - timedelta(days=back) for back in range(count - 1, -1, -1)]
