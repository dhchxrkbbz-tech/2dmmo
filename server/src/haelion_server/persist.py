import asyncio
import json
import logging

from .db import Database
from .db import repository as repo
from .world.entities import Player
from .world.realm import Realm
from .world.snapshot import save_sig
from .world.world import World

log = logging.getLogger(__name__)


class Persistence:
    """Saves changed characters in one batched DB-thread transaction; never blocks the tick."""

    def __init__(self, db: Database, world: World | Realm, interval_s: float = 30.0) -> None:
        self.db = db
        self.world = world
        self.interval_ticks = max(1, round(interval_s * world.tick_rate))
        self._tasks: set[asyncio.Task] = set()

    def tick(self, tick: int) -> None:
        if tick % self.interval_ticks == 0:
            task = asyncio.get_running_loop().create_task(self.save(self.world.all_players()))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)

    async def save(self, players: list[Player]) -> None:
        rows, sigs = [], []
        for p in players:
            sig = save_sig(p, p.region)
            if sig != p.saved_sig:
                rows.append({"char_id": p.char_id, "level": p.level, "xp": p.xp, "region": sig[0], "pos_x": p.x,
                             "pos_z": p.z, "yaw": p.yaw, "hp": p.hp, "last_city": p.last_city,
                             "free_points": p.free_points, "gold": p.gold, "waypoints": json.dumps(sig[-1]), **{f"alloc_{a}": v for a, v in p.alloc.items()}})
                sigs.append((p, sig))
        if not rows:
            return
        try:
            await self.db.run(repo.save_characters, rows)
        except Exception:
            log.exception("saving %d characters failed", len(rows))
            return
        for p, sig in sigs:
            p.saved_sig = sig

    async def flush_all(self) -> None:
        """Graceful shutdown: wait for in-flight saves, then save every player still in the world."""
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        await self.save(self.world.all_players())
