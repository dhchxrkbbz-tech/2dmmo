import asyncio
import json
import logging

from .db import Database
from .db import repository as repo
from .world.entities import Player
from .world.realm import Realm
from .world.snapshot import save_at, save_fy, save_sig
from .world.world import World

log = logging.getLogger(__name__)


def char_row(p: Player, sig: tuple) -> dict:
    """The `characters` row to persist for `p`, given its current save signature."""
    _, x, z, yaw, hp = save_at(p, p.region)
    return {"char_id": p.char_id, "level": p.level, "xp": p.xp, "region": sig[0], "pos_x": x,
            "pos_z": z, "pos_fy": save_fy(p), "yaw": yaw, "hp": hp, "last_city": p.last_city,
            "free_points": p.free_points, "gold": p.gold, "waypoints": json.dumps(sig[-1]),
            "pvp_kills": p.pvp_kills, "arena_1v1": p.arena_rating["1v1"],
            "arena_3v3": p.arena_rating["3v3"],
            **{f"alloc_{a}": v for a, v in p.alloc.items()}}


class Persistence:
    """Saves changed characters in one batched DB-thread transaction; never blocks the tick."""

    def __init__(self, db: Database, world: World | Realm, interval_s: float = 30.0) -> None:
        self.db = db
        self.world = world
        self.interval_ticks = max(1, round(interval_s * world.tick_rate))
        self._tasks: set[asyncio.Task] = set()

    def tick(self, tick: int) -> None:
        urgent = getattr(self.world, "urgent_saves", None)
        if tick % self.interval_ticks == 0:
            batch = self.world.all_players()
        elif urgent:
            batch = list(urgent.values())
        else:
            return
        if urgent:
            urgent.clear()
        task = asyncio.get_running_loop().create_task(self.save(batch))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def save(self, players: list[Player]) -> None:
        rows, sigs = [], []
        trades = getattr(self.world, "trades", None)
        for p in players:
            if trades is not None and (t := trades.of(p)) is not None and t.committing:
                continue  # memory still holds the pre-trade gold; saving it now would overwrite the trade's commit
            sig = save_sig(p, p.region)
            if sig != p.saved_sig:
                rows.append(char_row(p, sig))
                sigs.append((p, sig))
        quest_rows = [(p, ids, [(p.char_id, q, p.quests.get(q)) for q in ids])
                      for p in players if (ids := set(p.quest_dirty))]
        lock_rows = [(p, ids, [(p.char_id, r, p.lockouts[r]) for r in ids if r in p.lockouts])
                     for p in players if (ids := set(p.lockout_dirty))]
        if not rows and not quest_rows and not lock_rows:
            return
        try:
            if rows:
                await self.db.run(repo.save_characters, rows)
            if quest_rows:
                await self.db.run(repo.save_quests, [e for _, _, es in quest_rows for e in es])
            if lock_rows:
                await self.db.run(repo.save_lockouts, [e for _, _, es in lock_rows for e in es])
        except Exception:
            log.exception("saving %d characters failed", len(rows))
            return
        for p, sig in sigs:
            p.saved_sig = sig
        for p, ids, _ in quest_rows:
            p.quest_dirty -= ids
        for p, ids, _ in lock_rows:
            p.lockout_dirty -= ids

    async def flush_all(self) -> None:
        """Graceful shutdown: wait for in-flight saves, then save every player still in the world."""
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        await self.save(self.world.all_players())
