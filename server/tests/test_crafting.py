import json
import random

import pytest

from conftest import DATA, near, join as ws_join, move_to, recv_until
from haelion_server.data import DataError, load_game_data
from haelion_server.items import Item
from haelion_server.world import crafting, npcs
from haelion_server.world import inventory as inv
from test_combat import place, tick
from test_data import data_dir, edit  # noqa: F401 (data_dir is a fixture)
from test_inventory import enter, evs, row


class Roll(random.Random):
    """choices() picks the first (v=0) or last (v=1) rarity with a positive weight."""

    def __init__(self, v):
        super().__init__(0)
        self.v = v

    def choices(self, pop, weights):
        ok = [p for p, w in zip(pop, weights) if w]
        return [ok[-1] if self.v else ok[0]]


def mat(uid, base, qty, bag):
    return {**row(uid, base, bag=bag), "qty": qty}


def smithy(world, rows, level=1, gold=0):
    npcs.spawn(world, "test_smith", {"name": "Smith", "pos": world.region.spawn, "yaw": 0.0, "model": "npc_blacksmith",
                                     "roles": ["crafter"]})
    s, p, _ = enter(world, rows, level=level)
    place(world, p, *world.region.spawn)
    p.gold = gold
    return s, p


def codes(world, p, rid, qty=1):
    with pytest.raises(inv.InvError) as e:
        crafting.craft(world, p, rid, qty)
    return e.value.code


def test_craft_material_conversion_consumes_and_produces(world):
    s, p = smithy(world, [mat(1, "bone_dust", 25, 0)], gold=100)
    ops = crafting.craft(world, p, "bone_to_dust", 2)
    assert ops[0] == ("qty", 1, 5) and ops[1][0] == "new" and (ops[1][1].base, ops[1][1].qty) == ("arcane_dust", 2)
    assert p.bag[0].qty == 5 and p.gold == 90
    tick(world)
    assert evs(s, "gold")[-1]["gold"] == 90 and evs(s, "inv")


def test_craft_gear_rolls_fixed_rarity_and_empties_stacks(world):
    s, p = smithy(world, [mat(1, "wolf_pelt", 4, 0), mat(2, "enhance_shard", 5, 1)], level=4, gold=30)
    ops = crafting.craft(world, p, "pelt_jerkin")
    assert ops[0] == (1,) and ops[1] == ("qty", 2, 3) and p.bag[1].qty == 3 and p.gold == 0
    made = ops[2][1]
    assert (made.base, made.rarity, made.ilvl, len(made.affixes)) == ("chest_t1_a", "rare", 1, 1) and p.bag[0] is made


def test_craft_rarity_weights(world):
    world.item_rng = Roll(0)
    s, p = smithy(world, [mat(1, "wolf_pelt", 6, 0), mat(2, "enhance_shard", 4, 1)], level=8, gold=60)
    assert crafting.craft(world, p, "greaves_of_the_pack")[-1][1].rarity == "rare"
    s, p = smithy(world, [mat(1, "wolf_pelt", 6, 0), mat(2, "enhance_shard", 4, 1)], level=8, gold=60)
    world.item_rng = Roll(1)
    assert crafting.craft(world, p, "greaves_of_the_pack")[-1][1].rarity == "epic"


def test_craft_failures_are_atomic(world):
    s, p = smithy(world, [mat(1, "bone_dust", 10, 0)], level=1, gold=5)
    snap = lambda: ([(b.uid, b.base, b.qty) for b in p.bag if b], p.gold)
    before = snap()
    assert codes(world, p, "nope") == "INVALID_INPUT"
    assert codes(world, p, None) == "INVALID_INPUT"
    assert codes(world, p, "bone_to_dust", 0) == "INVALID_INPUT"
    assert codes(world, p, "bone_to_dust", True) == "INVALID_INPUT"
    assert codes(world, p, "pelt_jerkin", 2) == "INVALID_INPUT"
    assert codes(world, p, "pelt_jerkin") == "LEVEL_TOO_LOW"
    assert codes(world, p, "bone_to_dust", 2) == "NOT_ENOUGH_GOLD"
    p.gold = 100
    assert codes(world, p, "bone_to_dust", 2) == "NOT_ENOUGH_MATERIALS"
    assert snap() == (before[0], 100)
    p.bag[:] = [Item(100 + i, "boots_t1_a", "common", 1) for i in range(30)]
    p.bag[0] = Item(1, "bone_dust", "common", 1, qty=15)
    p.bag[2] = Item(3, "arcane_dust", "common", 1, qty=99)
    full = ([(b.uid, b.base, b.qty) for b in p.bag], 100)
    assert codes(world, p, "bone_to_dust") == "BAG_FULL"
    assert ([(b.uid, b.base, b.qty) for b in p.bag], p.gold) == full


def test_craft_bag_full_ok_when_inputs_free_a_slot(world):
    s, p = smithy(world, [mat(1, "bone_dust", 10, 0)], gold=10)
    p.bag[:] = [Item(100 + i, "boots_t1_a", "common", 1) for i in range(30)]
    p.bag[0] = Item(1, "bone_dust", "common", 1, qty=10)
    ops = crafting.craft(world, p, "bone_to_dust")
    assert ops[0] == (1,) and p.bag[0].base == "arcane_dust"


def test_craft_needs_crafter_nearby(world):
    s, p, _ = enter(world, [mat(1, "bone_dust", 10, 0)])
    p.gold = 50
    assert codes(world, p, "bone_to_dust") == "NOT_NEAR_NPC"


def test_crafter_dialog_lists_recipes(city):
    s, p, _ = enter(city)
    place(city, p, *near("npc_blacksmith_doran", 0.0, -2.0))
    doran = next(e for e in city.npc_ents if e.proto == "blacksmith_doran")
    assert npcs.dialog(city, p, doran.id)["recipes"] == list(DATA.recipes)
    merchant = next(e for e in city.npc_ents if e.proto == "merchant_brenna")
    place(city, p, *near("npc_merchant_brenna", 0.0, -2.0))
    assert "recipes" not in npcs.dialog(city, p, merchant.id)


async def test_ws_craft_announces_uids(ws, realm):
    await ws_join(ws, "alice", "Hero")
    await recv_until(ws, lambda m: m["t"] == "inventory")
    p = realm.all_players()[0]
    p.bag[5], p.gold = Item(9999, "bone_dust", "common", 1, qty=20), 50
    await ws.send(json.dumps({"t": "craft", "d": {"recipe": "bone_to_dust"}}))
    assert (await recv_until(ws, lambda m: m["t"] == "error"))["d"]["code"] == "NOT_NEAR_NPC"
    move_to(realm, p, "haelion", *near("npc_blacksmith_doran", 0.0, -2.0))
    await ws.send(json.dumps({"t": "craft", "d": {"recipe": "bone_to_dust", "qty": 2}}))
    ev = await recv_until(ws, lambda m: m["t"] == "ev" and any(e["k"] == "craft" for e in m["d"]["list"]))
    got = next(e for e in ev["d"]["list"] if e["k"] == "craft")
    made = next(b for b in p.bag if b and b.base == "arcane_dust")
    assert got["recipe"] == "bone_to_dust" and got["uids"] == [made.uid] and made.uid > 0 and made.qty == 2


@pytest.mark.parametrize("fn,expect", [
    (lambda o: o["pelt_jerkin"]["result"].pop("rarity"), "exactly one of 'rarity' or 'rarity_weights'"),
    (lambda o: o["pelt_jerkin"]["result"].__setitem__("qty", 2), "gear results must have qty 1"),
    (lambda o: o["pelt_jerkin"]["result"].__setitem__("base", "nope"), "unknown result base"),
    (lambda o: o["pelt_jerkin"].__setitem__("level", 0), "'level' must be >= 1"),
    (lambda o: o["pelt_jerkin"].__setitem__("station", "vendor"), "'station' must be 'crafter'"),
    (lambda o: o["pelt_jerkin"]["inputs"].append({"base": "skeleton_charm", "qty": 1}), "non-quest material"),
    (lambda o: o["pelt_jerkin"]["inputs"].append({"base": "sword_t1", "qty": 1}), "non-quest material"),
    (lambda o: o["pelt_jerkin"]["inputs"].append({"base": "wolf_pelt", "qty": 1}), "must be distinct"),
    (lambda o: o["pelt_jerkin"].__setitem__("inputs", []), "'inputs' must be a non-empty list"),
    (lambda o: o["pelt_jerkin"]["result"].__setitem__("rarity", "mythic"), "unknown rarity"),
    (lambda o: o["bandit_hood"].__setitem__("level", 5), "recipe level must be >= the result's req_level"),
    (lambda o: o["bone_to_dust"]["result"].__setitem__("rarity", "rare"), "a material result has no rarity"),
    (lambda o: o["bone_to_dust"]["inputs"][0].__setitem__("qty", 0), "'qty' must be"),
])
def test_broken_recipes_fail(data_dir, fn, expect):
    edit(data_dir, "recipes", fn)
    with pytest.raises(DataError) as e:
        load_game_data(data_dir)
    assert expect in str(e.value)


def test_broken_loot_materials_fail(data_dir):
    edit(data_dir, "loot", lambda o: o["skeleton"]["materials"][0].__setitem__("base", "skeleton_charm"))
    with pytest.raises(DataError, match="non-quest material"):
        load_game_data(data_dir)
