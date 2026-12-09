from dataclasses import replace
from typing import Any

from ..data import SLOTS, GameData
from ..items import Item
from .progression import refresh_stats

BAG_SIZE = 30
VISIBLE_SLOTS = ("weapon", "offhand", "helmet", "chest", "gloves", "boots")

# (uid, bag_idx, equip_slot) moves an item; (uid,) deletes it. Persisted by the caller on the DB thread.
Op = tuple


class InvError(Exception):
    def __init__(self, code: str, msg: str) -> None:
        super().__init__(msg)
        self.code, self.msg = code, msg


def load(data: GameData, rows: Any) -> tuple[list[Item | None], dict[str, Item]]:
    bag: list[Item | None] = [None] * BAG_SIZE
    equip: dict[str, Item] = {}
    for r in rows:
        if r["base"] not in data.items["bases"]:
            continue
        it = Item.from_row(r)
        if r["equip_slot"] is not None:
            equip[r["equip_slot"]] = it
        elif r["bag_idx"] is not None and 0 <= r["bag_idx"] < BAG_SIZE:
            bag[r["bag_idx"]] = it
    return bag, equip


def visible(data: GameData, equip: dict[str, Item]) -> tuple[tuple[str, str], ...]:
    return tuple((s, data.items["bases"][equip[s].base]["model"]) for s in VISIBLE_SLOTS if s in equip)


def view(it: Item | None) -> dict[str, Any] | None:
    if it is None:
        return None
    return {"uid": it.uid, "base": it.base, "rarity": it.rarity, "ilvl": it.ilvl,
            "affixes": [[s, v] for s, v in it.affixes], "enhance": it.enhance, "bound": it.bound, "qty": it.qty}


def full_view(p: Any) -> dict[str, Any]:
    return {"gold": p.gold, "bag": [view(i) for i in p.bag], "equip": {s: view(i) for s, i in p.equip.items()}}


def starter_kit(data: GameData, class_id: str) -> list[tuple[Item, int | None, str]]:
    kit = []
    weapon_type = data.classes[class_id]["weapon"].split("_")[0]  # starting weapon type (a mage can also wield a staff)
    for slot in ("weapon", "offhand"):
        for bid, b in sorted(data.items["bases"].items()):
            if b.get("slot") == slot and b["tier"] == 1 and b["req_level"] == 1 \
                    and data.items["types"][b["type"]].get("class") == class_id \
                    and (slot != "weapon" or b["type"] == weapon_type):
                kit.append((Item(0, bid, "common", 1), None, slot))
                break
    return kit


def _find(p: Any, uid: Any) -> tuple[str, Any]:
    if isinstance(uid, bool) or not isinstance(uid, int):
        raise InvError("INVALID_INPUT", "uid must be an integer")
    for i, it in enumerate(p.bag):
        if it is not None and it.uid == uid:
            return "bag", i
    for s, it in p.equip.items():
        if it.uid == uid:
            return "equip", s
    raise InvError("INVALID_INPUT", "no such item")


def _free(p: Any) -> int:
    for i, it in enumerate(p.bag):
        if it is None:
            return i
    raise InvError("BAG_FULL", "bag is full")


def _done(world: Any, p: Any, bag: set[int], slots: set[str]) -> None:
    ev: dict[str, Any] = {"k": "inv", "bag": {str(i): view(p.bag[i]) for i in sorted(bag)},
                          "equip": {s: view(p.equip.get(s)) for s in sorted(slots)}}
    world.combat._emit_own(p, ev)
    if slots:
        p.eq = visible(world.data, p.equip)
        refresh_stats(world, world.combat, p)


def _cap(data: GameData, base: str) -> int:
    return data.items["bases"][base].get("stack", 1)


def slots_needed(data: GameData, p: Any, base: str, qty: int) -> int:
    """Free bag slots needed to add `qty` of `base`, after topping up existing stacks."""
    cap = _cap(data, base)
    space = sum(cap - b.qty for b in p.bag if b is not None and b.base == base) if cap > 1 else 0
    return -(-max(0, qty - space) // cap)


def free_slots(p: Any) -> int:
    return sum(b is None for b in p.bag)


def add(world: Any, p: Any, item: Item) -> list[Op]:
    """Add an item, topping up existing stacks first. New stacks get a uid only after the DB insert:
    `announce` tells the owner then. Raises BAG_FULL before changing anything."""
    cap, qty = _cap(world.data, item.base), item.qty
    if slots_needed(world.data, p, item.base, qty) > free_slots(p):
        raise InvError("BAG_FULL", "bag is full")
    ops: list[Op] = []
    changed: set[int] = set()
    if cap > 1:
        for i, b in enumerate(p.bag):
            if qty and b is not None and b.base == item.base and b.qty < cap:
                n = min(cap - b.qty, qty)
                b.qty += n
                qty -= n
                ops.append(("qty", b.uid, b.qty))
                changed.add(i)
    for i in [i for i, b in enumerate(p.bag) if b is None]:
        if not qty:
            break
        n = min(cap, qty)
        qty -= n
        p.bag[i] = new = item if n == item.qty else replace(item, qty=n)
        ops.append(("new", new, i))
    if changed:
        _done(world, p, changed, set())
    return ops


def count(p: Any, base: str) -> int:
    return sum(b.qty for b in p.bag if b is not None and b.base == base)


def take(p: Any, base: str, qty: int) -> tuple[list[Op], set[int]]:
    """Remove `qty` of `base` from the bag stacks (caller checked `count`); returns the ops and changed bag indices."""
    ops: list[Op] = []
    idxs: set[int] = set()
    for i, b in enumerate(p.bag):
        if qty and b is not None and b.base == base:
            n = min(b.qty, qty)
            qty -= n
            b.qty -= n
            idxs.add(i)
            if b.qty:
                ops.append(("qty", b.uid, b.qty))
            else:
                p.bag[i] = None
                ops.append((b.uid,))
    return ops, idxs


def announce(world: Any, p: Any, ops: list[Op]) -> None:
    idxs = {op[2] for op in ops if op[0] == "new"}
    if idxs:
        _done(world, p, idxs, set())


def equip(world: Any, p: Any, uid: Any) -> list[Op]:
    where, idx = _find(p, uid)
    if where != "bag":
        raise InvError("INVALID_INPUT", "item is already equipped")
    it = p.bag[idx]
    base = world.data.items["bases"][it.base]
    if "slot" not in base:
        raise InvError("INVALID_INPUT", "item cannot be equipped")
    cls = world.data.items["types"][base["type"]].get("class")
    if cls is not None and cls != p.proto:
        raise InvError("WRONG_CLASS", "item is for another class")
    if p.level < base["req_level"]:
        raise InvError("LEVEL_TOO_LOW", f"requires level {base['req_level']}")
    slot = base["slot"]
    types, bases = world.data.items["types"], world.data.items["bases"]
    other_slot = None  # a two-handed weapon and an off-hand exclude each other: the other item goes to the bag
    if types[base["type"]].get("two_handed"):
        other_slot = "offhand"
    elif slot == "offhand" and (w := p.equip.get("weapon")) is not None and types[bases[w.base]["type"]].get("two_handed"):
        other_slot = "weapon"
    old, other = p.equip.get(slot), p.equip.get(other_slot)
    p.equip[slot], p.bag[idx] = it, old
    bag, slots = {idx}, {slot}
    ops: list[Op] = [(it.uid, None, slot)] + ([(old.uid, idx, None)] if old else [])
    if other is not None:
        try:
            j = _free(p)
        except InvError:
            p.equip[slot], p.bag[idx] = old, it
            if old is None:
                del p.equip[slot]
            raise
        del p.equip[other_slot]
        p.bag[j] = other
        ops.append((other.uid, j, None))
        bag.add(j)
        slots.add(other_slot)
    _done(world, p, bag, slots)
    return ops


def unequip(world: Any, p: Any, slot: Any) -> list[Op]:
    if slot not in SLOTS or slot not in p.equip:
        raise InvError("INVALID_INPUT", "nothing equipped in that slot")
    idx = _free(p)
    it = p.equip.pop(slot)
    p.bag[idx] = it
    _done(world, p, {idx}, {slot})
    return [(it.uid, idx, None)]


def move_item(world: Any, p: Any, uid: Any, to: Any) -> list[Op]:
    if isinstance(to, bool) or not isinstance(to, int) or not 0 <= to < BAG_SIZE:
        raise InvError("INVALID_INPUT", f"'to' must be a bag index 0..{BAG_SIZE - 1}")
    where, src = _find(p, uid)
    if where == "bag":
        if src == to:
            return []
        p.bag[src], p.bag[to] = p.bag[to], p.bag[src]
        ops = [(p.bag[to].uid, to, None)] + ([(p.bag[src].uid, src, None)] if p.bag[src] else [])
        _done(world, p, {src, to}, set())
        return ops
    if p.bag[to] is not None:
        raise InvError("BAG_FULL", "target bag slot is occupied")
    it = p.equip.pop(src)
    p.bag[to] = it
    _done(world, p, {to}, {src})
    return [(it.uid, to, None)]


def drop_item(world: Any, p: Any, uid: Any) -> list[Op]:
    where, key = _find(p, uid)
    if where != "bag":
        raise InvError("INVALID_INPUT", "equipped items cannot be dropped")
    it, p.bag[key] = p.bag[key], None
    _done(world, p, {key}, set())
    return [(it.uid,)]
