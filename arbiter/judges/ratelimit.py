"""A thread-safe requests-per-minute limiter.

Free tiers enforce per-minute limits (Gemini Flash is around 10 per minute).
Going over doesn't cost money, it just returns HTTP 429, but it wastes time on
retries. So we space requests out evenly instead: with a limit of 8 per
minute, each request starts at least 7.5 seconds after the previous one, no
matter how many worker threads are waiting.
"""

from __future__ import annotations

import threading
import time
from typing import Callable


class RateLimiter:
    def __init__(self, per_minute: float, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self.interval = 60.0 / per_minute if per_minute and per_minute > 0 else 0.0
        self._clock, self._sleep = clock, sleep
        self._lock = threading.Lock()
        self._next = 0.0

    def wait(self) -> None:
        if self.interval <= 0:
            return
        with self._lock:  # reserve the next slot, then sleep outside the lock
            now = self._clock()
            start = max(now, self._next)
            self._next = start + self.interval
        if start > now:
            self._sleep(start - now)
