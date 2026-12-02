import json

import pytest

from conftest import DATA, join as ws_join, recv_until
from haelion_server.db import repository as repo
from haelion_server.items import Item
from haelion_server.world import inventory as inv
from haelion_server.world.world import World
from test_persist import db, make_char  # noqa: F401 (db is a fixture)
from test_world import FakeSession, char


def row(uid, base, bag=None, slot=None):
    return {**Item(uid, base, "common", 1).to_row(), "uid": uid, "bag_idx": bag, "equip_slot": slot}


def enter(world, rows=(), cls="warrior", level=1, cid=1):
    s = FakeSession()
    p, state = world.enter(s, {**char(cid, cls), "level": level, "items": list(rows)})
    return s, p, state


def tick(world):
    world.tick(world.tick_no + 1)


def evs(s, kind):
    return [e for t, d in s.sent if t == "ev" for e in d["list"] if e["k"] == kind]


def test_equip_swaps_and_recomputes_stats(world):
    s, p, state = enter(world, [row(1, "sword_t1", slot="weapon"), row(2, "sword_t2", bag=3)], level=11)
    atk0 = state["derived"]["attack"]
    assert p.atk == atk0
    ops = inv.equip(world, p, 2)
    assert ops == [(2, None, "weapon"), (1, 3, None)]
    assert p.equip["weapon"].uid == 2 and p.bag[3].uid == 1
    tick(world)
    st = evs(s, "stats")[-1]
    assert st["derived"]["attack"] == atk0 + 18 - 6 == p.atk
    assert evs(s, "inv") == [{"k": "inv", "bag": {"3": inv.view(p.bag[3])}, "equip": {"weapon": inv.view(p.equip["weapon"])}}]


def test_unequip_and_hp_clamped(world):
    s, p, _ = enter(world, [row(1, "chest_t2_b", slot="chest")], level=20)
    full = p.hp_max
    p.hp = full
    ops = inv.unequip(world, p, "chest")
    assert ops == [(1, 0, None)] and p.bag[0].uid == 1 and "chest" not in p.equip
    assert p.hp_max < full and p.hp == p.hp_max


def test_attribute_item_stats_feed_formulas(world):
    rows = [{**row(1, "ring_t1_a", bag=0), "affixes": json.dumps([["str", 5], ["hp", 20]])}]
    s, p, state = enter(world, rows)
    base_atk, base_hp = state["derived"]["attack"], state["derived"]["hp"]
    inv.equip(world, p, 1)
    tick(world)
    st = evs(s, "stats")[-1]
    assert st["attributes"]["str"] == state["attributes"]["str"] + 5
    assert st["derived"]["attack"] == base_atk + 10 and st["derived"]["hp"] == base_hp + 20


def test_validation_errors(world):
    s, p, _ = enter(world, [row(1, "bow_t1", bag=0), row(2, "sword_t2", bag=1), row(3, "sword_t1", slot="weapon")])
    for fn, args, code in [
        (inv.equip, (1,), "WRONG_CLASS"), (inv.equip, (2,), "LEVEL_TOO_LOW"),
        (inv.equip, (99,), "INVALID_INPUT"), (inv.equip, ("1",), "INVALID_INPUT"), (inv.equip, (True,), "INVALID_INPUT"),
        (inv.equip, (3,), "INVALID_INPUT"), (inv.unequip, ("ring",), "INVALID_INPUT"), (inv.unequip, ("hat",), "INVALID_INPUT"),
        (inv.move_item, (1, 30), "INVALID_INPUT"), (inv.move_item, (1, -1), "INVALID_INPUT"),
        (inv.move_item, (1, "2"), "INVALID_INPUT"), (inv.move_item, (3, 1), "BAG_FULL"), (inv.drop_item, (99,), "INVALID_INPUT"),
        (inv.drop_item, (3,), "INVALID_INPUT"),
    ]:
        with pytest.raises(inv.InvError) as e:
            fn(world, p, *args)
        assert e.value.code == code, (fn.__name__, args)
    assert p.bag[0].uid == 1 and p.equip["weapon"].uid == 3


def test_bag_full_on_unequip(world):
    rows = [row(i + 10, "helmet_t1_a", bag=i) for i in range(30)] + [row(1, "sword_t1", slot="weapon")]
    _, p, _ = enter(world, rows)
    with pytest.raises(inv.InvError) as e:
        inv.unequip(world, p, "weapon")
    assert e.value.code == "BAG_FULL" and "weapon" in p.equip


def test_move_and_drop(world):
    s, p, _ = enter(world, [row(1, "helmet_t1_a", bag=0), row(2, "boots_t1_a", bag=5), row(3, "sword_t1", slot="weapon")])
    assert inv.move_item(world, p, 1, 5) == [(1, 5, None), (2, 0, None)]
    assert (p.bag[0].uid, p.bag[5].uid) == (2, 1)
    assert inv.move_item(world, p, 1, 9) == [(1, 9, None)] and p.bag[5] is None
    assert inv.move_item(world, p, 3, 7) == [(3, 7, None)] and not p.equip
    assert inv.drop_item(world, p, 3) == [(3,)] and p.bag[7] is None


def test_starter_kit_per_class():
    for cls, weapon, offhand in (("warrior", "sword_t1", "shield_t1"), ("ranger", "bow_t1", "quiver_t1"),
                                 ("cleric", "mace_t1", "tome_t1")):
        kit = inv.starter_kit(DATA, cls)
        assert [(it.base, it.rarity, slot) for it, _, slot in kit] == [(weapon, "common", "weapon"), (offhand, "common", "offhand")]


def test_eq_in_entstate_full_then_delta(world):
    s1, p1, _ = enter(world, [row(1, "sword_t1", slot="weapon"), row(2, "helmet_t1_a", bag=0),
                              row(3, "ring_t1_a", slot="ring")], cid=1)
    s2, p2, _ = enter(world, cid=2)
    tick(world)
    first = next(e for e in s2.snaps()[-1]["ents"] if e["id"] == p1.id)
    assert first["eq"] == {"weapon": "weapon_sword_t1"}
    assert next(e for e in s2.snaps()[-1]["ents"] if e["id"] == p2.id)["eq"] == {}
    n = len(s2.snaps())
    inv.equip(world, p1, 2)
    tick(world)
    delta = next(e for e in s2.snaps()[n]["ents"] if e["id"] == p1.id)
    assert delta["eq"] == {"weapon": "weapon_sword_t1", "helmet": "helmet_t1_a"} and "kind" not in delta


async def test_persistence_round_trip(db):  # noqa: F811
    w = World(DATA)
    c = await make_char(db, 1)
    await db.run(repo.insert_items, c["id"], [(Item(0, b, "common", 1).to_row(), i, s) for b, i, s in
                                              [("sword_t1", None, "weapon"), ("helmet_t1_a", 0, None), ("boots_t1_a", 1, None)]])
    c["items"] = await db.run(repo.load_items, c["id"])
    s, p, _ = enter(w, c["items"])
    p.char_id = c["id"]
    uids = {it.base: it.uid for it in [*p.bag, *p.equip.values()] if it}
    ops = (inv.equip(w, p, uids["helmet_t1_a"]) + inv.unequip(w, p, "weapon")
           + inv.move_item(w, p, uids["boots_t1_a"], 7) + inv.drop_item(w, p, uids["sword_t1"]))
    await db.run(repo.apply_item_ops, ops)
    bag, equip = inv.load(DATA, await db.run(repo.load_items, c["id"]))
    assert [i.base if i else None for i in bag].index("boots_t1_a") == 7
    assert {s: i.base for s, i in equip.items()} == {"helmet": "helmet_t1_a"}
    assert sum(i is not None for i in bag) == 1


async def test_ws_starter_kit_inventory_and_equip_flow(ws):
    msg = await ws_join(ws, "alice", "Hero", "ranger")
    assert msg["t"] == "world_enter" and msg["d"]["self"]["xp"] == 0
    inventory = await recv_until(ws, lambda m: m["t"] == "inventory")
    d = inventory["d"]
    assert d["gold"] == 0 and len(d["bag"]) == 30 and all(b is None for b in d["bag"])
    assert {s: i["base"] for s, i in d["equip"].items()} == {"weapon": "bow_t1", "offhand": "quiver_t1"}
    assert d["equip"]["weapon"]["rarity"] == "common" and d["equip"]["weapon"]["affixes"] == []
    uid = d["equip"]["weapon"]["uid"]
    await ws.send(json.dumps({"t": "unequip", "d": {"slot": "weapon"}}))
    ev = await recv_until(ws, lambda m: m["t"] == "ev" and any(e["k"] == "inv" for e in m["d"]["list"]))
    assert next(e for e in ev["d"]["list"] if e["k"] == "inv") == {
        "k": "inv", "bag": {"0": d["equip"]["weapon"]}, "equip": {"weapon": None}}
    await ws.send(json.dumps({"t": "equip", "d": {"uid": 123456}}))
    assert (await recv_until(ws, lambda m: m["t"] == "error"))["d"]["code"] == "INVALID_INPUT"
    await ws.send(json.dumps({"t": "equip", "d": {"uid": uid}}))
    ev = await recv_until(ws, lambda m: m["t"] == "ev" and any(e["k"] == "inv" for e in m["d"]["list"]))
    assert next(e for e in ev["d"]["list"] if e["k"] == "inv")["equip"]["weapon"]["uid"] == uid
