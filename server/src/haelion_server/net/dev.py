"""Load-test helpers, registered only when HAELION_DEV_CHEATS=1; otherwise these types are UNKNOWN_TYPE."""
import math
from collections.abc import Callable
from typing import Any

from ..items import Item, roll_item
from ..world import environment, loot, progression
from ..world.realm import Realm
from .codec import Envelope
from .dispatcher import Dispatcher, ProtocolError
from .session import Session

LoopStats = Callable[[bool], dict[str, float]]
MAX_SPAWN = 40
MAX_MOBS = 400


def _int(v: Any, lo: int, hi: int, what: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise ProtocolError("INVALID_INPUT", f"{what} must be an integer in {lo}..{hi}")
    return v


def _num(v: Any) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ProtocolError("INVALID_INPUT", "expected a finite number")
    return float(v)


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
        world.combat._emit_own(p, {"k": "xp", "amt": 0, "xp": p.xp, "xp_next": progression.xp_next(world.data, p.level)})
        world.combat._emit(p.x, p.z, {"k": "level", "id": p.id, "level": p.level})
        world.combat._emit_own(p, {"k": "gold", "gold": p.gold})
        progression.save_soon(world, p)

    async def dev_warp(session: Session, env: Envelope) -> None:
        """Stand in a dungeon's entrance portal (outside instances only)."""
        p = player_of(session)
        d = realm.data.dungeons.get(env.d.get("id")) if isinstance(env.d.get("id"), str) else None
        if d is None or p.instance is not None or p.state == "dead":
            raise ProtocolError("INVALID_INPUT", "unknown dungeon, or not warpable right now")
        ent = d["entrance"]
        (x, z), (ax, az) = ent["pos"], ent["arrive"]
        realm._relocate(p, realm.worlds[ent["region"]], x, z, math.atan2(ax - x, az - z))

    async def dev_goto(session: Session, env: Envelope) -> None:
        """Stand at (x, z) in a non-instance region (crash and load tests walk between NPCs this way)."""
        p = player_of(session)
        rid, x, z = env.d.get("region"), _num(env.d.get("x")), _num(env.d.get("z"))
        if not isinstance(rid, str) or rid not in realm.worlds or p.instance is not None or p.state == "dead":
            raise ProtocolError("INVALID_INPUT", "unknown region, or not movable right now")
        realm._relocate(p, realm.worlds[rid], x, z, 0.0)

    async def dev_loot(session: Session, env: Envelope) -> None:
        """Drop personal ground loot at the player's feet: `gold`, or an item `base` (+ `rarity`, `qty`); replies with the loot id."""
        p = player_of(session)
        world = realm.of(p)
        base, gold = env.d.get("base"), env.d.get("gold")
        if base is None:
            loot._spawn(world, p, p, "gold", gold=_int(gold, 1, 10**6, "gold"))
        else:
            if not isinstance(base, str) or base not in world.data.items["bases"]:
                raise ProtocolError("INVALID_INPUT", "unknown base")
            qty = _int(env.d.get("qty", 1), 1, 999, "qty")
            info = world.data.items["bases"][base]
            if info.get("kind") == "material":
                item = Item(0, base, "common", 1)
            else:
                item = roll_item(world.data, base, info["req_level"], env.d.get("rarity", "common"), world.item_rng)
            item.qty = qty
            loot._spawn(world, p, p, base, item=item, rarity=item.rarity)
        await session.send("dev_loot", {"id": max(p.loot)}, env.rid)

    async def dev_spawn(session: Session, env: Envelope) -> None:
        """Spawn `count` mobs of a normal or elite type around the player (brawl load test); they respawn there like any mob."""
        p = player_of(session)
        world = realm.of(p)
        mob = env.d.get("mob")
        info = world.data.mobs.get(mob) if isinstance(mob, str) else None
        if info is None or info["rank"] == "boss":
            raise ProtocolError("INVALID_INPUT", "unknown mob, or a boss")
        count = _int(env.d.get("count", 1), 1, MAX_SPAWN, "count")
        radius = _num(env.d.get("radius", 6.0))
        if not 0 <= radius <= 30 or len(world.mobs) + count > MAX_MOBS:
            raise ProtocolError("INVALID_INPUT", f"radius must be 0..30 and the region is limited to {MAX_MOBS} mobs")
        for _ in range(count):
            world.spawn_mob({"mob": mob, "pos": (p.x, p.z), "radius": radius})
        await session.send("dev_spawn", {"count": count}, env.rid)

    async def dev_boss_hp(session: Session, env: Envelope) -> None:
        """Set the current instance's boss to `pct` % HP, so phase changes, adds and marks can be triggered on demand."""
        p = player_of(session)
        fight = getattr(realm.of(p), "boss_fight", None)
        if fight is None or fight.boss.state == "dead":
            raise ProtocolError("INVALID_INPUT", "no living boss in this region")
        pct = _int(env.d.get("pct"), 1, 100, "pct")
        b = fight.boss
        b.hp = max(1, round(b.hp_max * pct / 100))
        realm.of(p).combat._touch(b)
        await session.send("dev_boss_hp", {"id": b.id, "hp": b.hp, "hp_max": b.hp_max}, env.rid)

    async def dev_time(session: Session, env: Envelope) -> None:
        """Jump the time of day for everyone (demo and lighting checks)."""
        player_of(session)
        t = _num(env.d.get("t"))
        if not 0 <= t < 1:
            raise ProtocolError("INVALID_INPUT", "t must be in 0..1")
        realm.env.set_time(t)

    async def dev_weather(session: Session, env: Envelope) -> None:
        """Force the weather of the player's weather zone (not in instances) for 10 minutes."""
        p = player_of(session)
        if p.instance is not None or p.wzone not in realm.env.zones:
            raise ProtocolError("INVALID_INPUT", "no weather here")
        kind = env.d.get("kind")
        if kind not in environment.KINDS:
            raise ProtocolError("INVALID_INPUT", f"kind must be one of {', '.join(environment.KINDS)}")
        intensity = _num(env.d.get("intensity", 1.0))
        if not 0 <= intensity <= 1:
            raise ProtocolError("INVALID_INPUT", "intensity must be in 0..1")
        wind = None
        if (w := env.d.get("wind")) is not None:
            d = w.get("dir") if isinstance(w, dict) else None
            if not isinstance(d, list) or len(d) != 2:
                raise ProtocolError("INVALID_INPUT", "wind must be {dir: [x, z], strength}")
            strength = _num(w.get("strength", 0.5))
            if not 0 <= strength <= 1:
                raise ProtocolError("INVALID_INPUT", "wind strength must be in 0..1")
            wind = (_num(d[0]), _num(d[1]), strength)
        fade = env.d.get("fade_s")
        fade_s = None if fade is None else _num(fade)
        if fade_s is not None and not 0 <= fade_s <= 120:
            raise ProtocolError("INVALID_INPUT", "fade_s must be in 0..120")
        realm.env.force_weather(p.wzone, kind, intensity, wind, fade_s)

    async def dev_stats(session: Session, env: Envelope) -> None:
        out = loop_stats(bool(env.d.get("reset"))) if loop_stats else {}
        out.update(players=len(realm.all_players()), instances=len(realm.instances))
        await session.send("dev_stats", out, env.rid)

    dispatcher.register("dev_set_level", dev_set_level)
    dispatcher.register("dev_warp", dev_warp)
    dispatcher.register("dev_goto", dev_goto)
    dispatcher.register("dev_loot", dev_loot)
    dispatcher.register("dev_spawn", dev_spawn)
    dispatcher.register("dev_boss_hp", dev_boss_hp)
    dispatcher.register("dev_time", dev_time)
    dispatcher.register("dev_weather", dev_weather)
    dispatcher.register("dev_stats", dev_stats)
