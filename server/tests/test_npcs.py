import json

import pytest

from conftest import DATA, join as ws_join, move_to, recv_until
from haelion_server.data import DataError, load_game_data
from haelion_server.world import enhance as enh
from haelion_server.world import inventory as inv
from haelion_server.world import loot, npcs, progression
from test_combat import place
from test_data import data_dir, edit  # noqa: F401 (data_dir is a fixture)
from test_inventory import enter, evs, row, tick

MERCHANT, SMITH, TRAINER = "merchant_brenna", "blacksmith_doran", "trainer_selene"


def ent(w, proto):
    return next(e for e in w.npc_ents if e.proto == proto)


def stand(w, proto, dx=1.0, **kw):
    s, p, _ = enter(w, **kw)
    e = ent(w, proto)
    place(w, p, e.x + dx, e.z)
    return s, p, e


def test_real_npcs_validate_and_live_in_their_regions(city, world):
    assert {n["region"] for n in DATA.npcs.values()} == {"haelion_city", "greenvale"}
    assert {e.proto for e in city.npc_ents} == {k for k, n in DATA.npcs.items() if n["region"] == "haelion_city"}
    assert {e.proto for e in world.npc_ents} == {k for k, n in DATA.npcs.items() if n["region"] == "greenvale"}
    roles = {r for n in DATA.npcs.values() for r in n["roles"]}
    assert roles == {"vendor", "crafter", "enhancer", "trainer", "quest_giver"}


@pytest.mark.parametrize("fn,expect", [
    (lambda o: o[MERCHANT].__setitem__("region", "nowhere"), "unknown region"),
    (lambda o: o[MERCHANT].__setitem__("pos", [999, 0]), "inside the region bounds"),
    (lambda o: o[MERCHANT].__setitem__("roles", ["vendor", "wizard"]), "'roles' must be"),
    (lambda o: o[MERCHANT].__setitem__("roles", []), "'roles' must be"),
    (lambda o: o[MERCHANT]["stock"][0].__setitem__("base", "ghost"), "unknown base 'ghost'"),
    (lambda o: o[MERCHANT]["stock"][0].__setitem__("rarity", "mythic"), "unknown rarity"),
    (lambda o: o[MERCHANT]["stock"][0].__setitem__("price", 0), "'price' must be > 0"),
    (lambda o: o[SMITH].__setitem__("stock", [{"base": "sword_t1", "rarity": "common", "price": 1}]), "only vendors"),
    (lambda o: o[SMITH].__setitem__("radius", -1), "'radius' must be > 0"),
    (lambda o: o[SMITH].pop("name"), "missing field 'name'"),
])
def test_npc_validation(data_dir, fn, expect):  # noqa: F811
    edit(data_dir, "npcs", fn)
    with pytest.raises(DataError, match=expect):
        load_game_data(data_dir)


def test_interact_range_and_dialog(city):
    s, p, e = stand(city, MERCHANT, dx=2.5)
    d = npcs.dialog(city, p, e.id)
    assert d["id"] == e.id and d["name"] == DATA.npcs[MERCHANT]["name"] and d["roles"] == ["vendor"]
    assert d["stock"][0] == dict(DATA.npcs[MERCHANT]["stock"][0]) and d["dialog"]
    s, p, e = stand(city, SMITH, cid=2)
    assert "stock" not in npcs.dialog(city, p, e.id)
    place(city, p, e.x + 3.5, e.z)
    with pytest.raises(inv.InvError) as x:
        npcs.dialog(city, p, e.id)
    assert x.value.code == "TOO_FAR"
    for bad in (99999, "x", None, p.id):
        with pytest.raises(inv.InvError) as x:
            npcs.dialog(city, p, bad)
        assert x.value.code == "INVALID_INPUT"


def test_npc_visible_in_snapshot_and_not_attackable(city):
    s, p, e = stand(city, MERCHANT)
    tick(city)
    first = next(en for sn in s.snaps() for en in sn["ents"] if en["id"] == e.id)
    assert first == {"id": e.id, "kind": "npc", "proto": MERCHANT, "pos": (e.x, e.z), "yaw": DATA.npcs[MERCHANT]["yaw"],
                     "hp": 1, "hp_max": 1, "state": "idle", "eq": {}}
    n = len(s.snaps())
    for _ in range(3):
        tick(city)
    assert not any(en["id"] == e.id for sn in s.snaps()[n:] for en in sn["ents"])
    assert not city.combat._valid(p, e, False)


def first_stock(base):
    return next(i for i, s in enumerate(DATA.npcs[MERCHANT]["stock"]) if s["base"] == base)


def test_buy_gear_gold_and_events(city):
    s, p, e = stand(city, MERCHANT)
    i = first_stock("chest_t1_b")
    entry = DATA.npcs[MERCHANT]["stock"][i]
    p.gold = entry["price"] - 1
    with pytest.raises(inv.InvError) as x:
        npcs.buy(city, p, e.id, i)
    assert x.value.code == "NOT_ENOUGH_GOLD" and p.gold == entry["price"] - 1
    p.gold = entry["price"] + 5
    ops = npcs.buy(city, p, e.id, i, 1)
    it = p.bag[ops[0][2]]
    assert p.gold == 5 and (it.base, it.rarity, it.ilvl) == ("chest_t1_b", "rare", 6) and len(it.affixes) == DATA.items["rarities"]["rare"]["affixes"]
    tick(city)
    assert evs(s, "gold")[-1]["gold"] == 5


def test_buy_bag_full_and_material_stacking(city):
    s, p, e = stand(city, MERCHANT)
    shard, i = "enhance_shard", first_stock("enhance_shard")
    price = DATA.npcs[MERCHANT]["stock"][i]["price"]
    p.gold = 10 ** 6
    ops = npcs.buy(city, p, e.id, i, 60)
    assert [(o[0], o[1].qty) for o in ops] == [("new", 60)] and p.gold == 10 ** 6 - 60 * price
    ops = npcs.buy(city, p, e.id, i, 50)
    assert [o[0] for o in ops] == ["qty", "new"] and sorted(b.qty for b in p.bag if b) == [11, 99]
    gear = first_stock("helmet_t1_a")
    for _ in range(inv.free_slots(p)):
        npcs.buy(city, p, e.id, gear)
    gold = p.gold
    with pytest.raises(inv.InvError) as x:
        npcs.buy(city, p, e.id, gear)
    assert x.value.code == "BAG_FULL" and p.gold == gold
    p.bag[next(k for k, b in enumerate(p.bag) if b and b.base != shard)] = None
    assert [o[0] for o in npcs.buy(city, p, e.id, i, 88)] == ["qty"]
    assert sorted(b.qty for b in p.bag if b and b.base == shard) == [99, 99]


def test_buy_validation(city):
    s, p, e = stand(city, MERCHANT)
    p.gold = 10 ** 6
    for idx, qty in ((99, 1), (-1, 1), ("0", 1), (True, 1), (0, 2), (first_stock("enhance_shard"), 0),
                     (first_stock("enhance_shard"), 100), (first_stock("enhance_shard"), 1.5)):
        with pytest.raises(inv.InvError) as x:
            npcs.buy(city, p, e.id, idx, qty)
        assert x.value.code == "INVALID_INPUT", (idx, qty)
    smith = ent(city, SMITH)
    place(city, p, smith.x + 1, smith.z)
    with pytest.raises(inv.InvError) as x:
        npcs.buy(city, p, smith.id, 0)
    assert x.value.code == "INVALID_INPUT"
    place(city, p, e.x + 10, e.z)
    with pytest.raises(inv.InvError) as x:
        npcs.buy(city, p, e.id, 0)
    assert x.value.code == "TOO_FAR"


def test_sell_enhance_respec_need_the_right_npc(city):
    s, p, _ = enter(city, [row(1, "helmet_t1_a", bag=0)])
    p.gold, p.free_points, p.alloc = 1000, 0, {"str": 2, "dex": 0, "int": 0, "vit": 0}
    far = ent(city, MERCHANT)
    place(city, p, far.x + 3.5, far.z)
    for call in (lambda: loot.sell(city, p, 1), lambda: enh.enhance(city, p, 1), lambda: npcs.require(city, p, "trainer", "respec")):
        with pytest.raises(inv.InvError) as x:
            call()
        assert x.value.code == "NOT_NEAR_NPC"
    place(city, p, far.x + 1, far.z)
    with pytest.raises(inv.InvError) as x:
        enh.enhance(city, p, 1)
    assert x.value.code == "NOT_NEAR_NPC"
    assert loot.sell(city, p, 1) == [(1,)]
    smith = ent(city, SMITH)
    place(city, p, smith.x + 1, smith.z)
    p.bag[0] = inv.Item(2, "boots_t1_a", "common", 1)
    with pytest.raises(inv.InvError) as x:
        loot.sell(city, p, 2)
    assert x.value.code == "NOT_NEAR_NPC"
    with pytest.raises(inv.InvError) as x:
        enh.enhance(city, p, 2)
    assert x.value.code in ("NOT_ENOUGH_MATERIALS", "NOT_ENOUGH_GOLD")
    assert enh.salvage(city, p, 2)
    tr = ent(city, TRAINER)
    place(city, p, tr.x, tr.z + 1)
    assert npcs.require(city, p, "trainer", "respec")["name"]
    progression.respec(city, p)
    assert p.free_points == 2


async def test_ws_npc_interact_and_buy(ws, realm):
    await ws_join(ws, "alice", "Hero")
    await recv_until(ws, lambda m: m["t"] == "inventory")
    p = realm.all_players()[0]
    w = move_to(realm, p, "haelion_city", 8.0, 4.0)
    e = ent(w, MERCHANT)
    await ws.send(json.dumps({"t": "npc_interact", "d": {"id": e.id}, "rid": 5}))
    m = await recv_until(ws, lambda m: m["t"] == "npc_dialog")
    assert m["d"]["id"] == e.id and m["d"]["stock"] and m["d"]["roles"] == ["vendor"]
    await ws.send(json.dumps({"t": "buy", "d": {"npc": e.id, "index": 0}}))
    assert (await recv_until(ws, lambda m: m["t"] == "error"))["d"]["code"] == "NOT_ENOUGH_GOLD"
    p.gold = 500
    i = first_stock("enhance_shard")
    await ws.send(json.dumps({"t": "buy", "d": {"npc": e.id, "index": i, "qty": 3}}))
    ev = await recv_until(ws, lambda m: m["t"] == "ev" and any(x["k"] == "inv" for x in m["d"]["list"]))
    got = next(x for x in ev["d"]["list"] if x["k"] == "inv")["bag"]
    slot = next(iter(got))
    assert got[slot]["base"] == "enhance_shard" and got[slot]["qty"] == 3 and got[slot]["uid"] > 0
    assert p.gold == 500 - 3 * DATA.npcs[MERCHANT]["stock"][i]["price"]
    place(w, p, 0.0, 0.0)
    await ws.send(json.dumps({"t": "npc_interact", "d": {"id": e.id}}))
    assert (await recv_until(ws, lambda m: m["t"] == "error"))["d"]["code"] == "TOO_FAR"
