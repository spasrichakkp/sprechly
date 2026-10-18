"""Time helpers. The database stores naive UTC timestamps."""

from datetime import UTC, datetime


def utc_now() -> datetime:
    """Current time as naive UTC, the format of every DateTime column."""
    return datetime.now(UTC).replace(tzinfo=None)


def to_naive_utc(value: datetime | None) -> datetime | None:
    """A browser timestamp with a time zone as naive UTC; naive values are kept."""
    if value is None or value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)
