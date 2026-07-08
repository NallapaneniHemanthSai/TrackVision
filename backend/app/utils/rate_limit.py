"""A small in-memory sliding-window rate limiter.

Process-local only (no Redis/shared store), which is sufficient for the current
single-process deployment. A distributed limiter is a Phase 4 concern. The clock
is injectable so the logic is fully unit-testable without sleeping.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock


class SlidingWindowRateLimiter:
    def __init__(self, max_events: int, window_seconds: float) -> None:
        self.max_events = max_events
        self.window_seconds = window_seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow(self, key: str, now: float | None = None) -> bool:
        """Record an event for `key` and return whether it is within the limit.

        Returns False (and does not record the event) when `key` already has
        `max_events` events inside the trailing window.
        """
        current = time.monotonic() if now is None else now
        cutoff = current - self.window_seconds
        with self._lock:
            events = self._events[key]
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= self.max_events:
                return False
            events.append(current)
            return True

    def clear(self) -> None:
        with self._lock:
            self._events.clear()
