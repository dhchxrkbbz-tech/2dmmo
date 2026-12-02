from typing import Any

from ..items import Item
from . import inventory
from .inventory import InvError, Op


def _gear(world: Any, p: Any, uid: Any, where_ok: tuple[str, ...]) -> tuple[str, Any, Item]:
    where, key = inventory._find(p, uid)
    if where not in where_ok:
        raise InvError("INVALID_INPUT", "equipped items cannot be salvaged")
    it = p.bag[key] if where == "bag" else p.equip[key]
    if world.data.items["bases"][it.base].get("kind") == "material":
        raise InvError("INVALID_INPUT", "materials cannot be processed")
    return where, key, it


def salvage(world: Any, p: Any, uid: Any) -> list[Op]:
    _, idx, it = _gear(world, p, uid, ("bag",))
    data = world.data
    tier = str(data.items["bases"][it.base]["tier"])
    yields = {m: t["tier"][tier] * t["rarity"][it.rarity] for m, t in data.balance["salvage"].items()}
    yields = {m: n for m, n in yields.items() if n}
    p.bag[idx] = None
    if sum(inventory.slots_needed(data, p, m, n) for m, n in yields.items()) > inventory.free_slots(p):
        p.bag[idx] = it
        raise InvError("BAG_FULL", "not enough bag space for the materials")
    inventory._done(world, p, {idx}, set())
    ops: list[Op] = [(it.uid,)]
    for m, n in yields.items():
        ops += inventory.add(world, p, Item(0, m, "common", 1, qty=n))
    return ops


def enhance(world: Any, p: Any, uid: Any) -> list[Op]:
    where, key, it = _gear(world, p, uid, ("bag", "equip"))
    if not world.in_city(p):
        raise InvError("NOT_IN_CITY", "enhancing is only possible in the city")
    cfg = world.data.balance["enhance"]
    if it.enhance >= cfg["max_level"]:
        raise InvError("MAX_LEVEL", "item is at the maximum enhancement level")
    cost = cfg["levels"][it.enhance]
    if p.gold < cost["gold"]:
        raise InvError("NOT_ENOUGH_GOLD", f"needs {cost['gold']} gold")
    if any(inventory.count(p, m) < n for m, n in cost["materials"].items()):
        raise InvError("NOT_ENOUGH_MATERIALS", "not enough materials")
    p.gold -= cost["gold"]
    ops: list[Op] = []
    idxs: set[int] = set()
    for m, n in cost["materials"].items():
        o, i = inventory.take(p, m, n)
        ops += o
        idxs |= i
    ok = world.item_rng.random() < cost["success"]
    if ok:
        it.enhance += 1
        ops.append(("enhance", it.uid, it.enhance))
        if where == "bag":
            idxs.add(key)
    world.combat._emit_own(p, {"k": "gold", "gold": p.gold})
    world.combat._emit_own(p, {"k": "enhance", "uid": it.uid, "ok": ok, "level": it.enhance})
    inventory._done(world, p, idxs, {key} if ok and where == "equip" else set())
    return ops
