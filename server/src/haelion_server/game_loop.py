import asyncio
import logging
import time
from collections import deque
from collections.abc import Callable

System = Callable[[int], None]

STATS_EVERY_S = 10.0
RECENT_TICKS = 12000  # the p95 of dev_stats covers at most the last ten minutes at 20 Hz

log = logging.getLogger(__name__)


class GameLoop:
    def __init__(self, tick_rate: int) -> None:
        self.dt = 1.0 / tick_rate
        self.tick = 0
        self._systems: list[System] = []
        self._stop = asyncio.Event()
        self._cost_sum = self._cost_max = 0.0
        self._cost_n = 0
        self._tot_sum = self._tot_max = 0.0
        self._tot_n = 0
        self._recent: deque[float] = deque(maxlen=RECENT_TICKS)

    def add_system(self, system: System) -> None:
        self._systems.append(system)

    def stop(self) -> None:
        self._stop.set()

    def stats(self, reset: bool = False) -> dict[str, float]:
        """Tick cost since start (or the last reset), for the dev_stats probe."""
        ordered = sorted(self._recent)
        out = {"ticks": self._tot_n, "cost_avg_ms": self._tot_sum / self._tot_n * 1000 if self._tot_n else 0.0,
               "cost_p95_ms": ordered[int(len(ordered) * 0.95) - 1 if len(ordered) >= 20 else -1] * 1000 if ordered else 0.0,
               "cost_max_ms": self._tot_max * 1000}
        if reset:
            self._tot_sum = self._tot_max = 0.0
            self._tot_n = 0
            self._recent.clear()
        return out

    def _record_cost(self, seconds: float) -> None:
        self._recent.append(seconds)
        self._tot_sum += seconds
        self._tot_max = max(self._tot_max, seconds)
        self._tot_n += 1
        self._cost_sum += seconds
        self._cost_max = max(self._cost_max, seconds)
        self._cost_n += 1
        if self._cost_n >= round(STATS_EVERY_S / self.dt):
            log.info("tick cost avg %.2f ms, max %.2f ms over %d ticks",
                     self._cost_sum / self._cost_n * 1000, self._cost_max * 1000, self._cost_n)
            self._cost_sum = self._cost_max = 0.0
            self._cost_n = 0

    async def run(self) -> None:
        next_at = time.monotonic()
        while not self._stop.is_set():
            self.tick += 1
            started = time.perf_counter()
            for system in self._systems:
                try:
                    system(self.tick)
                except Exception:
                    log.exception("system %s failed on tick %d", getattr(system, "__qualname__", system), self.tick)
            self._record_cost(time.perf_counter() - started)
            next_at += self.dt
            delay = next_at - time.monotonic()
            if delay < -1.0:
                next_at = time.monotonic()
                delay = 0.0
            try:
                await asyncio.wait_for(self._stop.wait(), max(delay, 0.0))
            except asyncio.TimeoutError:
                pass
