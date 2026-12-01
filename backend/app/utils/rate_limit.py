"""Sliding-window limiter held in memory (one process only; use Redis if you scale out)."""
import threading
import time
from collections import defaultdict, deque


class SlidingWindowLimiter:
    def __init__(self, clock=time.monotonic, max_keys: int = 10_000):
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()   # sync routes run in a thread pool
        self._clock = clock
        self._max_keys = max_keys

    def allow(self, key: str, limit: int, window_seconds: int) -> bool:
        now = self._clock()
        with self._lock:
            if len(self._hits) >= self._max_keys:
                self._prune(now, window_seconds)
            hits = self._hits[key]
            while hits and now - hits[0] >= window_seconds:
                hits.popleft()
            if len(hits) >= limit:
                return False
            hits.append(now)
            return True

    def _prune(self, now: float, window_seconds: int) -> None:
        """Stops an attacker with random emails from growing memory without bound."""
        for key in [k for k, v in self._hits.items() if not v or now - v[-1] >= window_seconds]:
            del self._hits[key]

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
