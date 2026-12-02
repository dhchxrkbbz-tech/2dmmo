import time
from collections import deque
from collections.abc import Callable
from typing import Any

DEFAULT_KEY = "default"
STRIKE_LIMIT, STRIKE_WINDOW_S = 50, 10.0


class RateLimiter:
    """Per-connection, per-message-type sliding windows. `limits` maps a type to [count, window_s] (null = unlimited);
    unlisted types share the "default" bucket, so unknown types cannot be used to flood. Rejected messages count as
    strikes; sustained abuse (`abusive`) means the connection should be closed."""

    def __init__(self, limits: dict[str, Any], clock: Callable[[], float] = time.monotonic) -> None:
        self._limits, self._clock = limits, clock
        self._hits: dict[str, deque[float]] = {}
        self._strikes: deque[float] = deque()

    def allow(self, t: str) -> bool:
        key = t if t in self._limits else DEFAULT_KEY
        limit = self._limits.get(key)
        if limit is None:
            return True
        count, window = limit
        now = self._clock()
        q = self._hits.setdefault(key, deque())
        while q and now - q[0] >= window:
            q.popleft()
        if len(q) < count:
            q.append(now)
            return True
        self._strikes.append(now)
        return False

    def abusive(self) -> bool:
        now = self._clock()
        while self._strikes and now - self._strikes[0] >= STRIKE_WINDOW_S:
            self._strikes.popleft()
        return len(self._strikes) >= STRIKE_LIMIT
