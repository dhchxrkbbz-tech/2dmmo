"""S-057: cleric -> mage, weapon choice (wand + tome or two-handed staff), the 4 + LMB + RMB loadout."""
import sqlite3
from importlib import resources

import pytest

from conftest import DATA, flat
from haelion_server.world import inventory as inv
from haelion_server.world.inventory import InvError
from haelion_server.world.world import World
from test_combat import FixedRng, evs, mob, place, setup, tick
from test_inventory import enter, row
from test_world import FakeSession


@pytest.fixture
def cw():
    w = flat(World(DATA, rng=FixedRng()))
    w.ai.tick = lambda t: None
    return w


def feed(w, p, act, target=None):
    w.queue_input(p, p.last_queued_seq + 1, (0, 0), 0.0, act, **({"select": target.id} if target is not None else {}))
    tick(w)


def test_cleric_is_gone_and_every_class_has_a_bar_of_five_distinct_class_abilities():
    assert list(DATA.classes) == ["warrior", "ranger", "mage"]
    for cid, c in DATA.classes.items():
        ids = c["loadout"]["bar"]
        assert len(ids) == 5 and len(set(ids)) == 5, cid
        assert all(DATA.abilities[a]["class"] == cid for a in ids)
    assert DATA.classes["mage"]["loadout"]["bar"][1] == "heal_circle"
    assert not any(t.get("class") == "cleric" for t in DATA.items["types"].values())
    assert not any(b.get("type") == "mace" for b in DATA.items["bases"].values())


def test_enter_reply_carries_the_loadout(world):
    _, _, state = enter(world, cls="mage")
    bar = list(DATA.classes["mage"]["loadout"]["bar"])
    assert state["loadout"] == {"bar": bar} and state["abilities"] == bar


def test_the_former_rmb_ability_stands_on_the_bar_with_its_own_cooldown(cw):
    s, p = setup(cw, "warrior")
    m = mob(cw, 0.0, 1.5)
    hp0 = m.hp
    feed(cw, p, "ab5", target=m)
    tick(cw, 12)
    assert evs(s, "cast")[0]["ab"] == "heavy_strike" and m.hp < hp0
    cd = [e for e in evs(s, "cd")]
    assert cd[-1]["ab"] == "heavy_strike"
    n = len([e for e in evs(s, "cast") if e["ab"] == "heavy_strike"])
    feed(cw, p, "ab5")
    assert len([e for e in evs(s, "cast") if e["ab"] == "heavy_strike"]) == n


@pytest.mark.parametrize("act,idx", [("ab1", 0), ("ab2", 1), ("ab3", 2), ("ab4", 3), ("ab5", 4)])
def test_bar_slots_map_to_the_class_abilities(cw, act, idx):
    s, p = setup(cw, "mage")
    m = mob(cw, 0.0, 6.0)
    feed(cw, p, act, target=m)
    assert [e["ab"] for e in evs(s, "cast") if e["ab"] != "attack"][0] == DATA.classes["mage"]["loadout"]["bar"][idx]


def test_a_slot_past_the_bar_is_ignored_by_the_combat_layer(cw):
    s, p = setup(cw, "mage")
    feed(cw, p, "ab6", target=mob(cw, 0.0, 6.0))
    assert not [e for e in evs(s, "cast") if e["ab"] != "attack"]


def test_basic_attack_follows_the_equipped_weapon_type(cw):
    s, p, _ = enter(cw, [row(1, "wand_t1", slot="weapon"), row(2, "tome_t1", slot="offhand")], cls="mage")
    wb = DATA.classes["mage"]["weapon_basic"]
    assert cw.combat.basic_spec(p) is not None and cw.combat.basic_spec(p)["interval_s"] == wb["wand"]["interval_s"]
    s2, p2, _ = enter(cw, [row(3, "staff_t1", slot="weapon")], cls="mage", cid=2)
    assert cw.combat.basic_spec(p2)["interval_s"] == wb["staff"]["interval_s"] > wb["wand"]["interval_s"]
    s3, p3, _ = enter(cw, cls="mage", cid=3)
    assert cw.combat.basic_spec(p3) == DATA.classes["mage"]["basic_attack"]
    s4, p4, _ = enter(cw, [row(4, "sword_t1", slot="weapon")], cls="warrior", cid=4)
    assert cw.combat.basic_spec(p4) == DATA.classes["warrior"]["basic_attack"]


def test_staff_is_two_handed(world):
    s, p, _ = enter(world, [row(1, "wand_t1", slot="weapon"), row(2, "tome_t1", slot="offhand"), row(3, "staff_t1", bag=0)],
                    cls="mage")
    ops = inv.equip(world, p, 3)
    assert p.equip["weapon"].uid == 3 and "offhand" not in p.equip
    assert {p.bag[i].uid for i in range(len(p.bag)) if p.bag[i] is not None} == {1, 2}
    assert (3, None, "weapon") in ops and (1, 0, None) in ops and any(o[0] == 2 and o[2] is None for o in ops)
    inv.equip(world, p, 2)  # the book back in: the staff goes to the bag
    assert p.equip["offhand"].uid == 2 and "weapon" not in p.equip
    assert 3 in {b.uid for b in p.bag if b is not None}
    inv.equip(world, p, 1)  # a one-handed wand next to the book is fine
    assert (p.equip["weapon"].uid, p.equip["offhand"].uid) == (1, 2)


def test_two_handed_swap_with_a_full_bag_is_refused_and_changes_nothing(world):
    rows = [row(1, "wand_t1", slot="weapon"), row(2, "tome_t1", slot="offhand"), row(3, "staff_t1", bag=0)]
    rows += [row(100 + i, "sword_t1", bag=i) for i in range(1, inv.BAG_SIZE)]
    s, p, _ = enter(world, rows, cls="mage")
    assert inv.free_slots(p) == 0
    with pytest.raises(InvError) as e:
        inv.equip(world, p, 3)
    assert e.value.code == "BAG_FULL"
    assert (p.equip["weapon"].uid, p.equip["offhand"].uid, p.bag[0].uid) == (1, 2, 3)


def test_staff_requires_the_mage_class(world):
    s, p, _ = enter(world, [row(1, "staff_t1", bag=0)], cls="warrior")
    with pytest.raises(InvError) as e:
        inv.equip(world, p, 1)
    assert e.value.code == "WRONG_CLASS"


def test_migration_014_renames_class_and_maces():
    sql = resources.files("haelion_server.db").joinpath("migrations/014_class_mage.sql").read_text(encoding="utf-8")
    c = sqlite3.connect(":memory:")
    c.executescript("CREATE TABLE characters (id INTEGER PRIMARY KEY, class TEXT NOT NULL);"
                    "CREATE TABLE items (uid INTEGER PRIMARY KEY, base TEXT NOT NULL);"
                    "INSERT INTO characters VALUES (1, 'cleric'), (2, 'warrior');"
                    "INSERT INTO items VALUES (1, 'mace_t1'), (2, 'mace_t2'), (3, 'tome_t1'), (4, 'sword_t1');")
    c.executescript(sql)
    assert [r[0] for r in c.execute("SELECT class FROM characters ORDER BY id")] == ["mage", "warrior"]
    assert [r[0] for r in c.execute("SELECT base FROM items ORDER BY uid")] == ["wand_t1", "wand_t2", "tome_t1", "sword_t1"]
    assert not any(b.startswith("mace") for b in DATA.items["bases"])
