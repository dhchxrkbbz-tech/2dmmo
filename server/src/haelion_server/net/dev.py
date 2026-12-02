"""Load-test helpers, registered only when HAELION_DEV_CHEATS=1; otherwise these types are UNKNOWN_TYPE."""
import math
from collections.abc import Callable
from typing import Any

from ..world import progression
from ..world.realm import Realm
from .codec import Envelope
from .dispatcher import Dispatcher, ProtocolError
from .session import Session

LoopStats = Callable[[bool], dict[str, float]]


def _int(v: Any, lo: int, hi: int, what: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise ProtocolError("INVALID_INPUT", f"{what} must be an integer in {lo}..{hi}")
    return v


def register_dev_handlers(dispatcher: Dispatcher, realm: Realm, loop_stats: LoopStats | None) -> None:
    def player_of(session: Session) -> Any:
        if session.player is None:
            raise ProtocolError("NOT_IN_WORLD", "enter the world first")
        return session.player

    async def dev_set_level(session: Session, env: Envelope) -> None:
        p = player_of(session)
        world = realm.of(p)
        level = _int(env.d.get("level"), 1, world.data.balance["xp"]["max_level"], "level")
        gold = env.d.get("gold")
        if gold is not None:
            p.gold = _int(gold, 0, 10**9, "gold")
        per = world.data.balance["growth"]["free_points_per_level"]
        p.free_points = max(0, p.free_points + (level - p.level) * per)
        p.level, p.xp = level, 0
        progression.refresh_stats(world, world.combat, p, heal=True)

    async def dev_warp(session: Session, env: Envelope) -> None:
        """Stand in a dungeon's entrance portal (outside instances only)."""
        p = player_of(session)
        d = realm.data.dungeons.get(env.d.get("id")) if isinstance(env.d.get("id"), str) else None
        if d is None or p.instance is not None or p.state == "dead":
            raise ProtocolError("INVALID_INPUT", "unknown dungeon, or not warpable right now")
        ent = d["entrance"]
        (x, z), (ax, az) = ent["pos"], ent["arrive"]
        realm._relocate(p, realm.worlds[ent["region"]], x, z, math.atan2(ax - x, az - z))

    async def dev_stats(session: Session, env: Envelope) -> None:
        out = loop_stats(bool(env.d.get("reset"))) if loop_stats else {}
        out.update(players=len(realm.all_players()), instances=len(realm.instances))
        await session.send("dev_stats", out, env.rid)

    dispatcher.register("dev_set_level", dev_set_level)
    dispatcher.register("dev_warp", dev_warp)
    dispatcher.register("dev_stats", dev_stats)
