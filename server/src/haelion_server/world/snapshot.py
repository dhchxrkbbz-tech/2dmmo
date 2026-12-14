from typing import Any

from ..wire import Shared
from .entities import Entity, Player
from .spatial import SpatialGrid

FIELDS = ("pos", "yaw", "hp", "hp_max", "state", "eq", "pvp", "jy", "fy", "level")  # `pvp`, `jy`, `fy` and `level` change over time: a delta carries them, a full entry only when true / above 0 / not null / for a player


def _val(f: str, v: Any) -> Any:
    return dict(v) if f == "eq" else v


def _full(eid: int, e: Entity) -> dict[str, Any]:
    ent = Shared(id=eid, kind=e.kind, proto=e.proto, **{f: _val(f, v) for f, v in zip(FIELDS[:-4], e.sig)})
    if e.sig[7]:
        ent["jy"] = e.sig[7]
    if e.sig[8] is not None:
        ent["fy"] = e.sig[8]
    if e.kind == "player":
        ent["name"], ent["char_id"], ent["level"] = e.name, e.char_id, e.sig[9]
    if e.kind == "loot":
        ent["rarity"] = e.rarity
    elif e.boss:
        ent["boss"] = True
    elif e.pvp:
        ent["pvp"] = True
        if (arena := getattr(e, "arena", None)) is not None:
            ent["team"] = arena.team
    if e.kind == "mob":
        if e.elite:
            ent["elite"], ent["name"] = True, e.name
        if e.night:
            ent["night"] = True
    return ent


def _delta(eid: int, old: Any, new: Any) -> dict[str, Any]:
    return Shared(id=eid, **{f: _val(f, n) for f, o, n in zip(FIELDS, old, new) if o != n})


def _entry(cache: dict[Any, Any], eid: int, e: Entity, old: Any, sig: Any) -> dict[str, Any]:
    """The entity's entry for a recipient that last saw `old` (None: new to it); built once per distinct `old`."""
    if old is None:
        ent = cache.get(eid)
        if ent is None:
            ent = cache[eid] = _full(eid, e)
        return ent
    key = (eid, id(old))
    hit = cache.get(key)
    if hit is None:
        hit = cache[key] = (old, _delta(eid, old, sig))  # `old` stays referenced, so its id cannot be reused
    return hit[1]


def build_snapshot(
    player: Player, grid: SpatialGrid, entities: dict[int, Entity], aoi: float, tick: int,
    cache: dict[Any, Any] | None = None,
) -> dict[str, Any] | None:
    """Delta snapshot for one recipient; None when there is nothing new to tell.

    `cache` is shared by all recipients of one tick: the entity dicts it holds are built once and referenced from every
    snapshot that needs them (the dicts are never modified afterwards), keyed by the entity and the sig the recipient last saw.
    """
    if cache is None:
        cache = {}
    r2 = aoi * aoi
    px, pz = player.x, player.z
    known = player.known
    known0 = len(known)
    ents: list[dict[str, Any]] = []
    seen = 0  # visible entities the recipient already knew

    get = known.get
    sources = ([(eid, entities[eid]) for eid in grid.candidates(px, pz, aoi)], player.loot.items())
    for src in sources:
        for eid, e in src:
            dx, dz = e.x - px, e.z - pz
            if dx * dx + dz * dz > r2:
                continue
            sig = e.sig
            old = get(eid)
            if old is sig:  # the common case: nothing to tell about this entity
                seen += 1
                continue
            if old is not None:
                seen += 1
                if old == sig:
                    continue
            ents.append(_entry(cache, eid, e, old, sig))
            known[eid] = sig

    gone: list[int] = []
    if seen < known0:  # something known is no longer in range: find it among the ids that are
        visible = {eid for src in sources for eid, e in src if (e.x - px) ** 2 + (e.z - pz) ** 2 <= r2}
        gone = [eid for eid in known if eid not in visible]
        for eid in gone:
            del known[eid]

    st = round(player.stamina)
    cs = (player.sel, player.auto, player.pause)
    if not ents and not gone and player.sent_ack == player.ack and st == player.stamina_sent and cs == player.combat_sent:
        return None
    player.sent_ack = player.ack
    snap = {"tick": tick, "ack": player.ack, "ents": ents, "gone": gone}
    if cs != player.combat_sent:
        player.combat_sent = cs
        snap["combat"] = {"target": cs[0] or None, "auto": cs[1], "pause": cs[2]}
    if st != player.stamina_sent:
        player.stamina_sent = st
        snap["stamina"], snap["stamina_max"] = st, round(player.stamina_max)
    return snap


def save_at(p: Player, region_id: str) -> tuple[str, float, float, float, int]:
    """Where and with what HP a character is saved: inside an arena match, at the spot it queued from."""
    if p.arena is not None:
        return p.arena.origin
    return region_id, p.x, p.z, p.yaw, p.hp


def save_fy(p: Player) -> float | None:
    """Floor height saved with a character standing on a deck; None on the ground, while falling and in an arena match."""
    return round(p.fy, 2) if p.deck is not None and p.arena is None else None


def save_sig(p: Player, region_id: str) -> tuple:
    """Persistent character state; equal signatures mean nothing needs saving."""
    rid, x, z, yaw, hp = save_at(p, region_id)
    return (rid, round(x, 2), round(z, 2), round(yaw, 2), hp, save_fy(p), p.last_city, p.level, p.xp, p.free_points, p.gold, tuple(p.alloc.values()),
            p.pvp_kills, tuple(sorted(p.arena_rating.items())), tuple(sorted(p.waypoints)))
