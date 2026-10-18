"""Slowing down password and invite-code guessing (in memory, per server process)."""

import time
from collections import deque
from collections.abc import Callable

from app.core.errors import TooManyAttemptsError

MAX_LOGIN_FAILURES = 5
MAX_INVITE_FAILURES = 10
WINDOW_SECS = 15 * 60


class FailureLimiter:
    """At most ``max_failures`` failures per key within ``window_secs``; then the key waits."""

    def __init__(self, max_failures: int, window_secs: float, clock: Callable[[], float] = time.monotonic) -> None:
        self.max_failures = max_failures
        self.window_secs = window_secs
        self._clock = clock
        self._failures: dict[str, deque[float]] = {}

    def _recent(self, key: str) -> deque[float]:
        failures = self._failures.get(key)
        if failures is None:
            return deque()
        cutoff = self._clock() - self.window_secs
        while failures and failures[0] <= cutoff:
            failures.popleft()
        if not failures:
            del self._failures[key]
        return failures

    def check(self, key: str) -> None:
        if len(self._recent(key)) >= self.max_failures:
            raise TooManyAttemptsError("Zu viele Versuche. Bitte warte 15 Minuten und versuche es dann erneut.")

    def failed(self, key: str) -> None:
        self._failures.setdefault(key, deque()).append(self._clock())

    def succeeded(self, key: str) -> None:
        self._failures.pop(key, None)


login_failures = FailureLimiter(MAX_LOGIN_FAILURES, WINDOW_SECS)
invite_failures = FailureLimiter(MAX_INVITE_FAILURES, WINDOW_SECS)
