import asyncio
import logging
import time
from collections.abc import Callable

System = Callable[[int], None]

log = logging.getLogger(__name__)


class GameLoop:
    def __init__(self, tick_rate: int) -> None:
        self.dt = 1.0 / tick_rate
        self.tick = 0
        self._systems: list[System] = []
        self._stop = asyncio.Event()

    def add_system(self, system: System) -> None:
        self._systems.append(system)

    def stop(self) -> None:
        self._stop.set()

    async def run(self) -> None:
        next_at = time.monotonic()
        while not self._stop.is_set():
            self.tick += 1
            for system in self._systems:
                try:
                    system(self.tick)
                except Exception:
                    log.exception("system %s failed on tick %d", getattr(system, "__qualname__", system), self.tick)
            next_at += self.dt
            delay = next_at - time.monotonic()
            if delay < -1.0:
                next_at = time.monotonic()
                delay = 0.0
            try:
                await asyncio.wait_for(self._stop.wait(), max(delay, 0.0))
            except asyncio.TimeoutError:
                pass
