import math
from typing import Any

from ..data import RARITIES, drop_pool
from ..items import Item, roll_item
from . import inventory, npcs, progression, quests
from .entities import Loot, Player
from .inventory import InvError, Op

SCATTER_MIN_M, SCATTER_MAX_M = 0.5, 1.5


def _spawn(world: Any, p: Player, mob: Any, proto: str, **kw: Any) -> None:
    rng = world.item_rng
    a, d = rng.uniform(0, math.tau), rng.uniform(SCATTER_MIN_M, SCATTER_MAX_M)
    e = Loot(world._new_id(), "loot", proto, mob.x + math.cos(a) * d, mob.z + math.sin(a) * d, 0.0, 1, 1,
             expires=world.tick_no + round(world.data.balance["loot"]["despawn_s"] * world.tick_rate), **kw)
    e.refresh_sig()
    p.loot[e.id] = e
    if len(p.loot) > world.data.balance["loot"]["max_piles"]:
        del p.loot[next(iter(p.loot))]  # the oldest pile goes first, so a long fight cannot flood the recipient


def drop(world: Any, mob: Any) -> None:
    """Every player in the mob's threat map gets an independent roll; the drops are visible to that player only."""
    mdata = world.data.mobs[mob.proto]
    table_id = mdata.get("loot_table")
    if table_id is None:
        return
    mult = mdata.get("elite", {}).get("loot_mult", 1) * mob.loot_mult
    table, rng, items = world.data.loot[table_id], world.item_rng, world.data.items
    pool = drop_pool(items, mob.level, table.get("slots"))
    weights = table.get("rarity_weights") or {r: items["rarities"][r]["weight"] for r in RARITIES}
    if mob.night:
        night = world.data.camps["night"]
        mult *= night["loot_mult"]
        weights = {r: w * (1 if r == "common" else night["rarity_mult"]) for r, w in weights.items()}
    for pid in progression.credited(world, mob):
        p = world.players[pid]
        if world.boss_loot_denied(p, mob):
            continue
        gold = round(rng.randint(*table["gold"]) * mult) if "gold" in table else 0
        if gold > 0:
            _spawn(world, p, mob, "gold", gold=gold)
        if pool and rng.random() < table.get("item_chance", 0) * mult:
            base = rng.choice(pool)
            rarity = rng.choices(RARITIES, [weights.get(r, 0) for r in RARITIES])[0]
            item = roll_item(world.data, base, mob.level, rarity, rng)
            _spawn(world, p, mob, base, item=item, rarity=item.rarity)
        if mob.elite and pool:
            gw = world.data.camps["elite"]["guaranteed_rarity_weights"]
            base = rng.choice(pool)
            item = roll_item(world.data, base, mob.level, rng.choices(RARITIES, [gw.get(r, 0) for r in RARITIES])[0], rng)
            _spawn(world, p, mob, base, item=item, rarity=item.rarity)
        if (g := table.get("guaranteed")) is not None and pool:
            for _ in range(g["count"]):
                rarity = rng.choices(RARITIES, [g["rarity_weights"].get(r, 0) for r in RARITIES])[0]
                base = rng.choice(pool)
                item = roll_item(world.data, base, mob.level, rarity, rng)
                _spawn(world, p, mob, base, item=item, rarity=item.rarity)
        if (u := table.get("unique")) is not None and rng.random() < u["chance"]:
            base = rng.choice(u["bases"])
            item = roll_item(world.data, base, mob.level, "legendary", rng)
            _spawn(world, p, mob, base, item=item, rarity=item.rarity)
        for m in table.get("materials", ()):
            if rng.random() < m["chance"] * mult:
                _spawn(world, p, mob, m["base"], item=Item(0, m["base"], "common", 1, qty=rng.randint(*m["qty"])), rarity="common")


def drop_quest_items(world: Any, mob: Any) -> None:
    """Quest items the credited players still need drop as personal ground loot, like any other drop."""
    for pid in progression.credited(world, mob):
        p = world.players[pid]
        for base in quests.quest_drops(world, p, mob.proto) if p.quests else ():
            _spawn(world, p, mob, base, item=Item(0, base, "common", 1, bound=True), rarity="common")


def expire(world: Any, p: Player) -> None:
    """Piles are added with a constant lifetime, so they expire in insertion order: only the front needs a look."""
    while p.loot:
        eid = next(iter(p.loot))
        if world.tick_no < p.loot[eid].expires:
            break
        del p.loot[eid]


def pickup(world: Any, p: Player, eid: Any) -> list[Op]:
    if isinstance(eid, bool) or not isinstance(eid, int) or eid not in p.loot:
        raise InvError("INVALID_INPUT", "no such loot")
    e = p.loot[eid]
    if math.hypot(e.x - p.x, e.z - p.z) > world.data.balance["loot"]["pickup_range_m"]:
        raise InvError("TOO_FAR", "loot is out of reach")
    ops: list[Op] = inventory.add(world, p, e.item) if e.item is not None else []
    del p.loot[eid]
    if e.item is not None and p.quests:
        quests.on_item(world, p, e.item.base)
    if e.item is None:
        p.gold += e.gold
        world.combat._emit_own(p, {"k": "gold", "gold": p.gold})
    return ops


def sell(world: Any, p: Player, uid: Any) -> list[Op]:
    where, idx = inventory._find(p, uid)
    if where != "bag":
        raise InvError("INVALID_INPUT", "equipped items cannot be sold")
    npcs.require(world, p, "vendor", "selling")
    it = p.bag[idx]
    if it.bound:
        raise InvError("INVALID_INPUT", "bound items cannot be sold")
    items = world.data.items
    p.gold += round(items["bases"][it.base]["sell_value"] * items["rarities"][it.rarity]["sell_mult"] * it.qty)
    p.bag[idx] = None
    world.combat._emit_own(p, {"k": "gold", "gold": p.gold})
    inventory._done(world, p, {idx}, set())
    return [(it.uid,)]
