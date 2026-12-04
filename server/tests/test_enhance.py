import json

import pytest

from conftest import DATA, near, as_city, join as ws_join, move_to, recv_until
from haelion_server.data import DataError, load_game_data
from haelion_server.db import repository as repo
from haelion_server.items import Item
from haelion_server.world import enhance as enh
from haelion_server.world import inventory as inv
from haelion_server.world.stats import item_stats
from haelion_server.world.world import World
from test_combat import place, tick
from test_data import data_dir, edit  # noqa: F401 (data_dir is a fixture)
from test_inventory import enter, evs, row
from test_persist import db, make_char  # noqa: F401 (db is a fixture)

CFG = DATA.balance["enhance"]
SHARD, DUST = "enhance_shard", "arcane_dust"


class Roll:
    def __init__(self, v):
        self.v = v

    def random(self):
        return self.v


def mat(uid, base, qty, bag):
    return {**row(uid, base, bag=bag), "qty": qty}


def city(world, rows, level=1, gold=0, roll=0.0):
    s, p, _ = enter(as_city(world), rows, level=level)
    place(world, p, *world.region.spawn)
    p.gold = gold
    world.item_rng = Roll(roll)
    return s, p


def test_salvage_yields_by_rarity_and_tier(world):
    rows = [{**row(1, "helmet_t2_a", bag=0), "rarity": "epic"}, row(2, "boots_t1_a", bag=1),
            {**row(3, "ring_t1_a", bag=2), "rarity": "legendary"}]
    s, p, _ = enter(world, rows)
    ops = enh.salvage(world, p, 1)
    assert ops[0] == (1,) and [(o[0], o[1].base, o[1].qty, o[2]) for o in ops[1:]] == [
        ("new", SHARD, 8, 0), ("new", DUST, 2, 3)]
    ops = enh.salvage(world, p, 2)
    assert ops == [(2,), ("qty", 0, 9)] and p.bag[0].qty == 9 and p.bag[1] is None
    enh.salvage(world, p, 3)
    assert (p.bag[0].qty, p.bag[3].qty) == (17, 5) and p.bag[2] is None
    tick(world)
    assert evs(s, "inv")[0]["bag"] == {"0": None}


def test_salvage_splits_over_stack_cap_and_needs_space(world):
    s, p, _ = enter(world, [mat(1, SHARD, 98, 0), {**row(2, "helmet_t2_a", bag=1), "rarity": "epic"}])
    ops = enh.salvage(world, p, 2)
    assert (p.bag[0].qty, p.bag[1].qty, p.bag[1].base) == (99, 7, SHARD) and ops[0] == (2,) and ops[1] == ("qty", 1, 99)
    assert ops[2][0] == "new" and ops[2][2] == 1
    p.bag[:] = [Item(100 + i, "boots_t1_a", "common", 1) for i in range(30)]
    p.bag[0] = Item(1, "helmet_t2_a", "epic", 5)
    with pytest.raises(inv.InvError) as e:
        enh.salvage(world, p, 1)
    assert e.value.code == "BAG_FULL" and p.bag[0].uid == 1


def test_salvage_rejects_equipped_materials_unknown(world):
    s, p, _ = enter(world, [row(1, "sword_t1", slot="weapon"), mat(2, SHARD, 5, 0)])
    for uid in (1, 2, 99, "2", True):
        with pytest.raises(inv.InvError) as e:
            enh.salvage(world, p, uid)
        assert e.value.code == "INVALID_INPUT"
    assert p.equip["weapon"].uid == 1 and p.bag[0].qty == 5


def test_enhance_success_costs_and_event(world):
    c = CFG["levels"][4]
    rows = [{**row(1, "helmet_t1_a", bag=0), "enhance": 4}, mat(2, SHARD, 10, 1), mat(3, DUST, 1, 2)]
    s, p = city(world, rows, gold=c["gold"] + 7)
    ops = enh.enhance(world, p, 1)
    assert p.bag[0].enhance == 5 and p.gold == 7
    assert p.bag[1].qty == 10 - c["materials"][SHARD] and p.bag[2] is None
    assert ops == [("qty", 2, 2), (3,), ("enhance", 1, 5)]
    tick(world)
    assert evs(s, "enhance") == [{"k": "enhance", "uid": 1, "ok": True, "level": 5}]
    assert evs(s, "gold") == [{"k": "gold", "gold": 7}]
    last = evs(s, "inv")[-1]
    assert last["bag"]["0"]["enhance"] == 5 and last["bag"]["2"] is None and last["bag"]["1"]["qty"] == 2


def test_enhance_failure_consumes_cost_but_never_downgrades(world):
    c = CFG["levels"][3]
    assert c["success"] < 1
    rows = [{**row(1, "helmet_t1_a", bag=0), "enhance": 3}, mat(2, SHARD, 50, 1)]
    s, p = city(world, rows, gold=1000, roll=0.999)
    ops = enh.enhance(world, p, 1)
    assert p.bag[0].enhance == 3 and p.gold == 1000 - c["gold"] and p.bag[1].qty == 50 - c["materials"][SHARD]
    assert not any(o[0] == "enhance" for o in ops)
    tick(world)
    assert evs(s, "enhance") == [{"k": "enhance", "uid": 1, "ok": False, "level": 3}]


def test_enhance_success_boundary_uses_chance(world):
    c = CFG["levels"][3]
    for roll, ok in ((c["success"] - 0.001, True), (c["success"], False)):
        rows = [{**row(1, "helmet_t1_a", bag=0), "enhance": 3}, mat(2, SHARD, 50, 1)]
        s, p = city(world, rows, gold=1000, roll=roll)
        enh.enhance(world, p, 1)
        assert (p.bag[0].enhance == 4) is ok


def test_enhance_errors_and_order(world):
    c = CFG["levels"][0]
    rows = [row(1, "helmet_t1_a", bag=0), mat(2, SHARD, c["materials"][SHARD] - 1, 1),
            {**row(3, "boots_t1_a", bag=2), "enhance": CFG["max_level"]}]
    s, p = city(world, rows)
    for uid, code in ((1, "NOT_ENOUGH_GOLD"), (3, "MAX_LEVEL"), (2, "INVALID_INPUT"), (99, "INVALID_INPUT")):
        with pytest.raises(inv.InvError) as e:
            enh.enhance(world, p, uid)
        assert e.value.code == code
    p.gold = c["gold"]
    with pytest.raises(inv.InvError) as e:
        enh.enhance(world, p, 1)
    assert e.value.code == "NOT_ENOUGH_MATERIALS" and p.gold == c["gold"] and p.bag[1].qty == c["materials"][SHARD] - 1
    place(world, p, 0.0, 0.0)
    p.bag[1].qty = 99
    with pytest.raises(inv.InvError) as e:
        enh.enhance(world, p, 1)
    assert e.value.code == "NOT_NEAR_NPC" and p.gold == c["gold"] and p.bag[0].enhance == 0


def test_enhanced_stats_feed_derived_and_equipped_refresh(world):
    s, p = city(world, [row(1, "sword_t1", slot="weapon"), mat(2, SHARD, 10, 0), mat(3, DUST, 1, 1)], gold=CFG["levels"][4]["gold"])
    atk0 = p.atk
    p.equip["weapon"].enhance = 4
    inv._done(world, p, set(), {"weapon"})
    assert p.atk == pytest.approx(atk0 + 6 * 4 * CFG["stat_pct_per_level"])
    ops = enh.enhance(world, p, 1)
    assert ("enhance", 1, 5) in ops and p.equip["weapon"].enhance == 5
    assert p.atk == pytest.approx(atk0 + 6 * 5 * CFG["stat_pct_per_level"])
    tick(world)
    assert evs(s, "stats")[-1]["derived"]["attack"] == p.atk
    assert item_stats(DATA, Item(1, "sword_t1", "common", 1, enhance=10)) == {"attack": 6 * (1 + 10 * CFG["stat_pct_per_level"])}


def test_enhance_only_scales_base_stats_not_affixes():
    it = Item(1, "helmet_t1_a", "rare", 1, (("hp", 10),), enhance=10)
    base = DATA.items["bases"]["helmet_t1_a"]["stats"]
    out = item_stats(DATA, it)
    assert out["hp"] == base.get("hp", 0) * 1.5 + 10 and out["defense"] == base["defense"] * 1.5


def test_stack_topup_and_overflow_ops(world):
    s, p, _ = enter(world, [mat(1, SHARD, 90, 0)])
    ops = inv.add(world, p, Item(0, SHARD, "common", 1, qty=120))
    assert ops[0] == ("qty", 1, 99) and [(o[0], o[1].qty, o[2]) for o in ops[1:]] == [("new", 99, 1), ("new", 12, 2)]
    assert [b.qty for b in p.bag if b] == [99, 99, 12]


async def test_db_round_trip_salvage_enhance(db):  # noqa: F811
    w = as_city(World(DATA))
    c = await make_char(db, 1)
    await db.run(repo.insert_items, c["id"], [(r, i, None) for r, i in (
        (Item(0, "helmet_t2_a", "epic", 12).to_row(), 0), (Item(0, SHARD, "common", 1, qty=5).to_row(), 1),
        (Item(0, "boots_t1_a", "common", 1).to_row(), 2))])
    c["items"] = await db.run(repo.load_items, c["id"])
    s, p, _ = enter(w, c["items"])
    p.char_id = c["id"]
    place(w, p, *w.region.spawn)
    helm = p.bag[0].uid
    ops = enh.salvage(w, p, helm)
    uids = await db.run(repo.apply_item_ops, ops, c["id"])
    for (_, it, _), uid in zip([o for o in ops if o[0] == "new"], uids):
        it.uid = uid
    p.gold, w.item_rng = 500, Roll(0.0)
    boots = p.bag[2].uid
    await db.run(repo.apply_item_ops, enh.enhance(w, p, boots), c["id"])
    bag, _ = inv.load(DATA, await db.run(repo.load_items, c["id"]))
    stacks = {b.base: b.qty for b in bag if b and b.base in (SHARD, DUST)}
    assert stacks == {SHARD: 5 + 8 - CFG["levels"][0]["materials"][SHARD], DUST: 2}
    assert next(b for b in bag if b and b.base == "boots_t1_a").enhance == 1 and not any(b and b.base == "helmet_t2_a" for b in bag)


async def test_ws_salvage_assigns_uid_and_persists(ws, realm):
    await ws_join(ws, "alice", "Hero")
    await recv_until(ws, lambda m: m["t"] == "inventory")
    p = realm.all_players()[0]
    weapon = p.equip["weapon"].uid
    await ws.send(json.dumps({"t": "salvage", "d": {"uid": weapon}}))
    assert (await recv_until(ws, lambda m: m["t"] == "error"))["d"]["code"] == "INVALID_INPUT"
    await ws.send(json.dumps({"t": "unequip", "d": {"slot": "weapon"}}))
    await recv_until(ws, lambda m: m["t"] == "ev" and any(e["k"] == "inv" for e in m["d"]["list"]))
    await ws.send(json.dumps({"t": "salvage", "d": {"uid": weapon}}))
    ev = await recv_until(ws, lambda m: m["t"] == "ev" and any(
        e["k"] == "inv" and e["bag"].get("0", {}) and e["bag"]["0"]["base"] == SHARD for e in m["d"]["list"]))
    got = next(e["bag"]["0"] for e in ev["d"]["list"] if e["k"] == "inv" and e["bag"].get("0"))
    assert got["qty"] == 1 and got["uid"] > 0 and p.bag[0].uid == got["uid"]
    await ws.send(json.dumps({"t": "enhance", "d": {"uid": got["uid"]}}))
    assert (await recv_until(ws, lambda m: m["t"] == "error"))["d"]["code"] == "INVALID_INPUT"
    offhand = p.equip["offhand"].uid
    await ws.send(json.dumps({"t": "enhance", "d": {"uid": offhand}}))
    assert (await recv_until(ws, lambda m: m["t"] == "error"))["d"]["code"] == "NOT_NEAR_NPC"
    move_to(realm, p, "haelion", *near("npc_blacksmith_doran", 0.0, -2.0))
    await ws.send(json.dumps({"t": "enhance", "d": {"uid": offhand}}))
    assert (await recv_until(ws, lambda m: m["t"] == "error"))["d"]["code"] == "NOT_ENOUGH_GOLD"


@pytest.mark.parametrize("fn,expect", [
    (lambda o: o["enhance"]["levels"].pop(), "'levels' must be a list with exactly 'max_level'"),
    (lambda o: o["enhance"]["levels"][5].__setitem__("success", 0.99), "must not rise above the previous level"),
    (lambda o: o["enhance"]["levels"][0].__setitem__("materials", {"gold_dust": 1}), "must map material ids"),
    (lambda o: o["enhance"]["levels"][0]["materials"].__setitem__(SHARD, 0), "must map material ids"),
    (lambda o: o["salvage"].__setitem__("gold_dust", o["salvage"][SHARD]), "unknown material"),
    (lambda o: o["salvage"][SHARD]["tier"].pop("2"), "'tier' must have exactly"),
    (lambda o: o["enhance"].__setitem__("stat_pct_per_level", -1), "'stat_pct_per_level' must be >= 0"),
])
def test_broken_economy_fails_with_clear_error(data_dir, fn, expect):  # noqa: F811
    edit(data_dir, "balance", fn)
    with pytest.raises(DataError, match=expect):
        load_game_data(data_dir)


@pytest.mark.parametrize("fn,expect", [
    (lambda o: o["bases"][SHARD].__setitem__("stack", 1), "'stack' must be an integer >= 2"),
    (lambda o: o["bases"][SHARD].__setitem__("kind", "gem"), "'kind' must be 'material'"),
    (lambda o: o["bases"][SHARD].pop("model"), "missing field 'model'"),
])
def test_broken_material_fails_with_clear_error(data_dir, fn, expect):  # noqa: F811
    edit(data_dir, "items", fn)
    with pytest.raises(DataError, match=expect):
        load_game_data(data_dir)
