from dataclasses import replace
from typing import Any

from ..data import RARITIES
from ..items import Item, roll_item
from . import inventory, npcs
from .inventory import InvError, Op

MAX_CRAFT_QTY = 99


def recipe_ids(world: Any) -> list[str]:
    return [rid for rid, r in world.data.recipes.items() if r["station"] == "crafter"]


def craft(world: Any, p: Any, recipe_id: Any, qty: Any = 1) -> list[Op]:
    """Atomic: every check passes before anything is consumed; the product is added after the inputs are taken."""
    data = world.data
    r = data.recipes.get(recipe_id) if isinstance(recipe_id, str) else None
    if r is None:
        raise InvError("INVALID_INPUT", "unknown recipe")
    if qty is None:
        qty = 1
    if isinstance(qty, bool) or not isinstance(qty, int) or not 1 <= qty <= MAX_CRAFT_QTY:
        raise InvError("INVALID_INPUT", f"qty must be an integer 1..{MAX_CRAFT_QTY}")
    res = r["result"]
    material = data.items["bases"][res["base"]].get("kind") == "material"
    if qty != 1 and not material:
        raise InvError("INVALID_INPUT", "only materials can be crafted in bulk")
    npcs.require(world, p, r["station"], "crafting")
    if p.level < r["level"]:
        raise InvError("LEVEL_TOO_LOW", f"requires level {r['level']}")
    cost = r["gold"] * qty
    if p.gold < cost:
        raise InvError("NOT_ENOUGH_GOLD", f"needs {cost} gold")
    if any(inventory.count(p, i["base"]) < i["qty"] * qty for i in r["inputs"]):
        raise InvError("NOT_ENOUGH_MATERIALS", "not enough materials")
    saved = [replace(b) if b is not None else None for b in p.bag]
    ops: list[Op] = []
    idxs: set[int] = set()
    for i in r["inputs"]:
        o, ix = inventory.take(p, i["base"], i["qty"] * qty)
        ops += o
        idxs |= ix
    if material:
        item = Item(0, res["base"], "common", 1, qty=res["qty"] * qty)
    else:
        if "rarity" in res:
            rarity = res["rarity"]
        else:
            rarity = world.item_rng.choices(RARITIES, [res["rarity_weights"].get(x, 0) for x in RARITIES])[0]
        item = roll_item(data, res["base"], data.items["bases"][res["base"]]["req_level"], rarity, world.item_rng)
    if inventory.slots_needed(data, p, item.base, item.qty) > inventory.free_slots(p):
        p.bag[:] = saved
        raise InvError("BAG_FULL", "not enough bag space for the product")
    p.gold -= cost
    world.combat._emit_own(p, {"k": "gold", "gold": p.gold})
    inventory._done(world, p, idxs, set())
    return ops + inventory.add(world, p, item)


def announce(world: Any, p: Any, ops: list[Op], d: Any) -> None:
    """After the DB insert gave new stacks their uids: tell the owner which items the recipe produced."""
    base = world.data.recipes[d["recipe"]]["result"]["base"]
    by_uid = {b.uid: b.base for b in p.bag if b is not None}
    uids = [op[1].uid for op in ops if op[0] == "new" and op[1].base == base]
    uids += [op[1] for op in ops if op[0] == "qty" and by_uid.get(op[1]) == base]
    world.combat._emit_own(p, {"k": "craft", "recipe": d["recipe"], "uids": uids})
