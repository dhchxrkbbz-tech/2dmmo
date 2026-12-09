import json
import random

import pytest

from conftest import DATA, WILD, flat, near, as_city, join as ws_join, move_to, recv_until
from haelion_server.data import DataError, load_game_data
from haelion_server.db import repository as repo
from haelion_server.items import Item
from haelion_server.world import inventory as inv
from haelion_server.world import loot
from haelion_server.world.world import World
from test_combat import mob, place, setup, tick
from test_data import data_dir, edit  # noqa: F401 (data_dir is a fixture)
from test_inventory import row
from test_world import FakeSession, char

GOLD_LO, GOLD_HI = DATA.loot["skeleton"]["gold"]


@pytest.fixture
def lw():
    w = World(DATA)
    w.item_rng = random.Random(7)
    w.ai.tick = lambda t: None
    return w


def kill_roll(w, m, *players, n=1):
    for _ in range(n):
        m.threat = {p.id: 1.0 for p in players}
        loot.drop(w, m)


def items_of(p):
    return [l.item for l in p.loot.values() if l.item is not None]


def with_item(w, p):
    """Roll drops for p until one carries an item; returns that loot entity."""
    m = mob(w, p.x + 1.0, p.z)
    while not items_of(p):
        kill_roll(w, m, p)
    return next(l for l in p.loot.values() if l.item is not None)


def test_each_player_rolls_independently_and_sees_only_own_loot(lw):
    flat(lw)  # the haelion map is an island: the origin is in the sea and a tick would move the players
    s1, p1 = setup(lw, cid=1)
    s2, p2 = setup(lw, cid=2)
    m = mob(lw, 1.0, 0.0)
    kill_roll(lw, m, p1, p2, n=40)
    assert len(p1.loot) > 40 and len(p2.loot) > 40
    assert set(p1.loot).isdisjoint(p2.loot)
    assert [(l.proto, l.rarity) for l in p1.loot.values()] != [(l.proto, l.rarity) for l in p2.loot.values()]
    for l in p1.loot.values():
        assert (l.proto == "gold") == (l.item is None)
        assert GOLD_LO <= l.gold <= GOLD_HI or l.item is not None
    tick(lw)
    for s, p, other in ((s1, p1, p2), (s2, p2, p1)):
        ents = {e["id"]: e for e in s.snaps()[-1]["ents"]}
        assert set(p.loot) <= set(ents) and not set(other.loot) & set(ents)
        e = ents[next(iter(p.loot))]
        assert e["kind"] == "loot" and "rarity" in e and e["pos"] == (round(p.loot[e["id"]].x, 2), round(p.loot[e["id"]].z, 2))
    rarities = {l.rarity for l in p1.loot.values() if l.item}
    assert len(rarities) > 1 and all(r in DATA.items["rarities"] for r in rarities)
    gear = [l for l in p1.loot.values() if l.item and "kind" not in DATA.items["bases"][l.item.base]]
    assert gear and all(l.item.ilvl == m.level and DATA.items["bases"][l.item.base]["tier"] == 1 for l in gear)
    assert any(l.item.base == "bone_dust" for l in p1.loot.values() if l.item)


def test_only_threat_players_get_loot(lw):
    s1, p1 = setup(lw, cid=1)
    s2, p2 = setup(lw, cid=2)
    m = mob(lw, 1.0, 0.0)
    kill_roll(lw, m, p1, n=5)
    assert p1.loot and not p2.loot


def test_real_kill_drops_loot_near_mob(lw):
    s, p = setup(lw)
    m = mob(lw, 1.0, 0.0)
    m.hp, m.defense = 1, 0
    lw.combat._apply(p, m, {"skill_pct": 1.0, "effects": []})
    tick(lw)
    gold = [l for l in p.loot.values() if l.proto == "gold"]
    assert len(gold) == 1 and all(0.5 <= ((l.x - m.x) ** 2 + (l.z - m.z) ** 2) ** 0.5 <= 1.5 for l in p.loot.values())
    ents = s.snaps()[-1]["ents"]
    assert next(e for e in ents if e["id"] == gold[0].id)["proto"] == "gold"


def test_loot_despawns_after_timeout(lw):
    s, p = setup(lw)
    kill_roll(lw, mob(lw, 1.0, 0.0), p)
    ids = set(p.loot)
    tick(lw)
    ttl = round(DATA.balance["loot"]["despawn_s"] * lw.tick_rate)
    tick(lw, ttl - 2)
    assert set(p.loot) == ids
    tick(lw, 2)
    assert not p.loot
    assert set(ids) <= set(s.snaps()[-1]["gone"])


def test_pickup_gold_and_item(lw):
    s, p = setup(lw)
    kill_roll(lw, mob(lw, 1.0, 0.0), p, n=3)
    gold = next(l for l in p.loot.values() if l.item is None)
    assert loot.pickup(lw, p, gold.id) == [] and p.gold == gold.gold and gold.id not in p.loot
    tick(lw)
    assert {"k": "gold", "gold": p.gold} in [e for t, d in s.sent if t == "ev" for e in d["list"]]
    ent = with_item(lw, p)
    ops = loot.pickup(lw, p, ent.id)
    assert ops == [("new", ent.item, 0)] and p.bag[0] is ent.item and ent.id not in p.loot
    assert inv.view(ent.item)["qty"] == 1


def test_pickup_validation(lw):
    s1, p1 = setup(lw, cid=1)
    s2, p2 = setup(lw, cid=2)
    kill_roll(lw, mob(lw, 1.0, 0.0), p2, n=3)
    foreign = next(iter(p2.loot))
    for bad in (foreign, 99999, "1", True, None, 1.5):
        with pytest.raises(inv.InvError) as e:
            loot.pickup(lw, p1, bad)
        assert e.value.code == "INVALID_INPUT"
    place(lw, p2, 40.0, 0.0)
    with pytest.raises(inv.InvError) as e:
        loot.pickup(lw, p2, foreign)
    assert e.value.code == "TOO_FAR" and foreign in p2.loot
    place(lw, p2, 3.0, 0.0)
    ent = p2.loot[foreign]
    place(lw, p2, ent.x + 2.9, ent.z)
    loot.pickup(lw, p2, foreign)
    assert foreign not in p2.loot


def test_pickup_bag_full_keeps_loot(lw):
    s, p = setup(lw)
    p.bag[:] = [Item(i + 1, "helmet_t1_a", "common", 1) for i in range(30)]
    ent = with_item(lw, p)
    with pytest.raises(inv.InvError) as e:
        loot.pickup(lw, p, ent.id)
    assert e.value.code == "BAG_FULL" and ent.id in p.loot
    gold = next(l for l in p.loot.values() if l.item is None)
    loot.pickup(lw, p, gold.id)
    assert p.gold == gold.gold


def city_player(w, rows):
    s = FakeSession()
    p, _ = as_city(w).enter(s, {**char(1), "items": rows})
    place(w, p, *w.region.spawn)
    return s, p


def test_sell_prices_and_rules(lw):
    rows = [{**row(1, "helmet_t1_a", bag=0), "rarity": "epic"}, row(2, "sword_t1", slot="weapon"),
            {**row(3, "boots_t1_a", bag=1), "bound": 1}, row(4, "ring_t1_a", bag=2)]
    s, p = city_player(lw, rows)
    base = DATA.items["bases"]
    assert loot.sell(lw, p, 1) == [(1,)] and p.bag[0] is None
    assert p.gold == base["helmet_t1_a"]["sell_value"] * DATA.items["rarities"]["epic"]["sell_mult"]
    assert loot.sell(lw, p, 4) == [(4,)] and p.gold == 5 * base["helmet_t1_a"]["sell_value"] + base["ring_t1_a"]["sell_value"]
    tick(lw)
    golds = [e["gold"] for t, d in s.sent if t == "ev" for e in d["list"] if e["k"] == "gold"]
    assert golds == [p.gold - base["ring_t1_a"]["sell_value"], p.gold]
    for uid in (2, 3, 99, "1"):
        with pytest.raises(inv.InvError) as e:
            loot.sell(lw, p, uid)
        assert e.value.code == "INVALID_INPUT"
    assert p.equip["weapon"].uid == 2 and p.bag[1].uid == 3


def test_sell_requires_city(lw):
    s, p = city_player(lw, [row(1, "helmet_t1_a", bag=0)])
    place(lw, p, 0.0, 0.0)
    with pytest.raises(inv.InvError) as e:
        loot.sell(lw, p, 1)
    assert e.value.code == "NOT_NEAR_NPC" and p.bag[0] is not None and p.gold == 0


async def test_ws_pickup_persists_and_sell(ws, realm):
    await ws_join(ws, "alice", "Hero")
    await recv_until(ws, lambda m: m["t"] == "inventory")
    p = realm.all_players()[0]
    world = move_to(realm, p, "haelion", *WILD)
    world.item_rng = random.Random(3)
    ent = with_item(world, p)
    await ws.send(json.dumps({"t": "pickup", "d": {"id": ent.id}}))
    ev = await recv_until(ws, lambda m: m["t"] == "ev" and any(e["k"] == "inv" for e in m["d"]["list"]))
    got = next(e for e in ev["d"]["list"] if e["k"] == "inv")["bag"]["0"]
    assert got["base"] == ent.item.base and got["uid"] > 0 and p.bag[0].uid == got["uid"]
    await ws.send(json.dumps({"t": "sell", "d": {"uid": got["uid"]}}))
    assert (await recv_until(ws, lambda m: m["t"] == "error"))["d"]["code"] == "NOT_NEAR_NPC"
    world = move_to(realm, p, "haelion", *near("npc_merchant_brenna", 0.0, -2.0))
    await ws.send(json.dumps({"t": "sell", "d": {"uid": got["uid"]}}))
    ev = await recv_until(ws, lambda m: m["t"] == "ev" and any(e["k"] == "gold" for e in m["d"]["list"]))
    assert {"k": "inv", "bag": {"0": None}, "equip": {}} in ev["d"]["list"] and p.gold > 0
    await ws.send(json.dumps({"t": "pickup", "d": {"id": ent.id}}))
    assert (await recv_until(ws, lambda m: m["t"] == "error"))["d"]["code"] == "INVALID_INPUT"


@pytest.mark.parametrize("fn,expect", [
    (lambda o: o["skeleton"].__setitem__("gold", [5, 1]), "'gold' must be \\[min, max\\]"),
    (lambda o: o["skeleton"].__setitem__("item_chance", 1.5), "'item_chance' must be in \\[0, 1\\]"),
    (lambda o: o["skeleton"].__setitem__("rarity_weights", {"mythic": 1}), "'rarity_weights' must map"),
    (lambda o: o["skeleton"].__setitem__("rarity_weights", {"common": 0}), "'rarity_weights' must map"),
    (lambda o: o["skeleton"].__setitem__("slots", ["hands"]), "'slots' must be a list"),
])
def test_broken_loot_fails_with_clear_error(data_dir, fn, expect):  # noqa: F811
    edit(data_dir, "loot", fn)
    with pytest.raises(DataError, match=expect):
        load_game_data(data_dir)


def test_loot_table_references_validated(data_dir):  # noqa: F811
    edit(data_dir, "mobs", lambda o: o["skeleton_warrior"].__setitem__("loot_table", "ghost"))
    with pytest.raises(DataError, match="unknown loot_table 'ghost'"):
        load_game_data(data_dir)
    edit(data_dir, "mobs", lambda o: o["skeleton_warrior"].__setitem__("loot_table", "skeleton"))
    edit(data_dir, "mobs", lambda o: o["skeleton_warrior"].__setitem__("level", 25))
    with pytest.raises(DataError, match="no eligible items for level 25"):
        load_game_data(data_dir)
