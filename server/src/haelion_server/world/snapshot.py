from typing import Any

from .entities import Entity, Player
from .spatial import SpatialGrid

FIELDS = ("pos", "yaw", "hp", "hp_max", "state", "eq")


def _val(f: str, v: Any) -> Any:
    return dict(v) if f == "eq" else v


def build_snapshot(
    player: Player, grid: SpatialGrid, entities: dict[int, Entity], aoi: float, tick: int
) -> dict[str, Any] | None:
    """Delta snapshot for one recipient; None when there is nothing new to tell."""
    r2 = aoi * aoi
    visible: dict[int, Entity] = {}
    for eid in grid.candidates(player.x, player.z, aoi):
        e = entities[eid]
        dx, dz = e.x - player.x, e.z - player.z
        if dx * dx + dz * dz <= r2:
            visible[eid] = e
    for eid, e in player.loot.items():
        if (e.x - player.x) ** 2 + (e.z - player.z) ** 2 <= r2:
            visible[eid] = e

    ents: list[dict[str, Any]] = []
    known = player.known
    for eid, e in visible.items():
        old = known.get(eid)
        if old is None:
            ents.append({"id": eid, "kind": e.kind, "proto": e.proto, **{f: _val(f, v) for f, v in zip(FIELDS, e.sig)}})
            if e.kind == "loot":
                ents[-1]["rarity"] = e.rarity
            elif e.boss:
                ents[-1]["boss"] = True
        elif old != e.sig:
            ents.append({"id": eid, **{f: _val(f, n) for f, o, n in zip(FIELDS, old, e.sig) if o != n}})
        else:
            continue
        known[eid] = e.sig
    gone = [eid for eid in known if eid not in visible]
    for eid in gone:
        del known[eid]

    if not ents and not gone and player.sent_ack == player.ack:
        return None
    player.sent_ack = player.ack
    return {"tick": tick, "ack": player.ack, "ents": ents, "gone": gone}


def save_sig(p: Player, region_id: str) -> tuple:
    """Persistent character state; equal signatures mean nothing needs saving."""
    return (region_id, round(p.x, 2), round(p.z, 2), round(p.yaw, 2), p.hp, p.last_city, p.level, p.xp, p.free_points, p.gold, tuple(p.alloc.values()), tuple(sorted(p.waypoints)))
