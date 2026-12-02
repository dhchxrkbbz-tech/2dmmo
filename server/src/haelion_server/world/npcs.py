import math
from typing import Any

from ..items import Item, roll_item
from . import crafting, inventory, quests
from .entities import Entity, Player
from .inventory import InvError, Op

DEFAULT_RADIUS_M = 3.0
MAX_BUY_QTY = 99


def spawn(world: Any, npc_id: str, d: Any) -> Entity:
    """Static, non-combat world entity; hp is a dummy 1/1."""
    world.npc_defs[npc_id] = d
    x, z = d["pos"]
    e = Entity(world._new_id(), "npc", npc_id, x, z, d["yaw"], 1, 1)
    world._add(e)
    world.npc_ents.append(e)
    return e


def _reach(world: Any, p: Player, e: Entity) -> bool:
    radius = world.npc_defs[e.proto].get("radius", DEFAULT_RADIUS_M)
    return math.hypot(e.x - p.x, e.z - p.z) <= radius


def near(world: Any, p: Player, role: str, npc_id: Any = None) -> Any:
    """The NPC definition with `role` within interact range of the player (a given entity id, or any), else None."""
    for e in world.npc_ents:
        if (npc_id is None or e.id == npc_id) and role in world.npc_defs[e.proto]["roles"] and _reach(world, p, e):
            return world.npc_defs[e.proto]
    return None


def near_npc(world: Any, p: Player, npc_id: str) -> bool:
    return any(e.proto == npc_id and _reach(world, p, e) for e in world.npc_ents)


def require(world: Any, p: Player, role: str, what: str) -> Any:
    d = near(world, p, role)
    if d is None:
        raise InvError("NOT_NEAR_NPC", f"{what} needs a nearby {role.replace('_', ' ')}")
    return d


def _npc(world: Any, p: Player, eid: Any) -> Entity:
    e = world.entities.get(eid) if isinstance(eid, int) and not isinstance(eid, bool) else None
    if e is None or e.kind != "npc":
        raise InvError("INVALID_INPUT", "no such npc")
    if not _reach(world, p, e):
        raise InvError("TOO_FAR", "npc is out of reach")
    return e


def dialog(world: Any, p: Player, eid: Any) -> dict[str, Any]:
    e = _npc(world, p, eid)
    d = world.npc_defs[e.proto]
    quests.on_talk(world, p, e.proto)
    out: dict[str, Any] = {"id": e.id, "name": d["name"], "roles": list(d["roles"]), "dialog": d.get("dialog", ""),
                           "quests": quests.npc_lists(world, p, e.proto)}
    if "vendor" in d["roles"]:
        out["stock"] = [{"base": s["base"], "rarity": s["rarity"], "price": s["price"]} for s in d.get("stock", ())]
    if "crafter" in d["roles"]:
        out["recipes"] = crafting.recipe_ids(world)
    return out


def buy(world: Any, p: Player, eid: Any, index: Any, qty: Any = 1) -> list[Op]:
    d = world.npc_defs[_npc(world, p, eid).proto]
    stock = d.get("stock", ())
    if "vendor" not in d["roles"]:
        raise InvError("INVALID_INPUT", "npc is not a vendor")
    if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(stock):
        raise InvError("INVALID_INPUT", "no such stock entry")
    if qty is None:
        qty = 1
    if isinstance(qty, bool) or not isinstance(qty, int) or not 1 <= qty <= MAX_BUY_QTY:
        raise InvError("INVALID_INPUT", f"qty must be an integer 1..{MAX_BUY_QTY}")
    entry = stock[index]
    base = world.data.items["bases"][entry["base"]]
    if base.get("kind") != "material" and qty != 1:
        raise InvError("INVALID_INPUT", "only materials can be bought in bulk")
    cost = entry["price"] * qty
    if p.gold < cost:
        raise InvError("NOT_ENOUGH_GOLD", f"needs {cost} gold")
    if base.get("kind") == "material":
        item = Item(0, entry["base"], "common", 1, qty=qty)
    else:
        item = roll_item(world.data, entry["base"], base["req_level"], entry["rarity"], world.item_rng)
    ops = inventory.add(world, p, item)
    p.gold -= cost
    world.combat._emit_own(p, {"k": "gold", "gold": p.gold})
    return ops
