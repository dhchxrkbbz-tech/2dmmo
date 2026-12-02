from dataclasses import replace

import pytest

from conftest import DATA
from haelion_server.data import DataError, load_game_data
from haelion_server.items import Item
from haelion_server.world import inventory as inv
from haelion_server.world.stats import active_sets, stats_for
from test_combat import tick
from test_data import data_dir, edit  # noqa: F401 (data_dir is a fixture)
from test_inventory import enter, evs, row

PIECES = {"weapon": "sword_t2", "offhand": "shield_t2", "helmet": "helmet_t2_a", "chest": "chest_t2_a"}
NO_SETS = replace(DATA, sets={})


def worn(*slots):
    return {s: Item(i + 1, PIECES[s], "common", 20) for i, s in enumerate(slots)}


def set_bonus(equip):
    """(attributes, derived) with the set bonuses minus the same equipment without sets."""
    attrs, derived = stats_for(DATA, "warrior", 20, {}, equip)
    base_attrs, base_derived = stats_for(NO_SETS, "warrior", 20, {}, equip)
    return ({k: v - base_attrs[k] for k, v in attrs.items()}, {k: round(v - base_derived[k], 4) for k, v in derived.items()})


def test_real_sets_one_tier2_set_per_class():
    assert set(DATA.sets) == {"vanguard_t2", "windstalker_t2", "dawnwarden_t2"}
    for s in DATA.sets.values():
        bases = [DATA.items["bases"][b] for b in s["pieces"]]
        assert 3 <= len(bases) <= 4 and {b["tier"] for b in bases} == {2}
        assert len({DATA.items["types"][b["type"]].get("class") for b in bases} - {None}) == 1


def test_thresholds_and_stacking():
    one = worn("weapon")
    assert active_sets(DATA, one) == [{"id": "vanguard_t2", "count": 1, "active": []}]
    assert set_bonus(one) == ({"str": 0, "dex": 0, "int": 0, "vit": 0}, {k: 0 for k in set_bonus(one)[1]})
    two = worn("weapon", "offhand")
    assert active_sets(DATA, two) == [{"id": "vanguard_t2", "count": 2, "active": [2]}]
    attrs, derived = set_bonus(two)
    assert derived["defense"] == 8 and derived["hp"] == 30 and derived["attack"] == 0 and attrs["str"] == 0
    four = worn("weapon", "offhand", "helmet", "chest")
    assert active_sets(DATA, four) == [{"id": "vanguard_t2", "count": 4, "active": [2, 4]}]
    attrs, derived = set_bonus(four)
    assert attrs["str"] == 4 and derived["hp"] == 30
    assert derived["attack"] == 12 + 2.0 * 4 and derived["defense"] == 8 + 0.5 * 4


def test_event_and_unequip_removes_bonus(world):
    s, p, state = enter(world, [row(i + 1, b, slot=sl) for i, (sl, b) in enumerate(PIECES.items())], level=20)
    assert state["sets"] == [{"id": "vanguard_t2", "count": 4, "active": [2, 4]}]
    str_full, atk_full = state["attributes"]["str"], p.atk
    inv.unequip(world, p, "chest")
    tick(world)
    st = evs(s, "stats")[-1]
    assert st["sets"] == [{"id": "vanguard_t2", "count": 3, "active": [2]}]
    assert st["attributes"]["str"] == str_full - 4 and p.atk < atk_full - 12
    for slot in ("weapon", "offhand", "helmet"):
        inv.unequip(world, p, slot)
    tick(world)
    st = evs(s, "stats")[-1]
    assert st["sets"] == [] and st["derived"]["defense"] == stats_for(NO_SETS, "warrior", 20, {}, {})[1]["defense"]


def test_other_class_pieces_do_not_mix_sets():
    equip = {"weapon": Item(1, "bow_t2", "common", 20), "helmet": Item(2, "helmet_t2_a", "common", 20)}
    assert active_sets(DATA, equip) == [{"id": "vanguard_t2", "count": 1, "active": []},
                                        {"id": "windstalker_t2", "count": 1, "active": []}]


@pytest.mark.parametrize("fn,expect", [
    (lambda o: o["vanguard_t2"]["pieces"].append("ghost"), "unknown gear base 'ghost'"),
    (lambda o: o["vanguard_t2"]["pieces"].append("enhance_shard"), "unknown gear base 'enhance_shard'"),
    (lambda o: o["vanguard_t2"]["pieces"].__setitem__(1, "sword_t2"), "already in set 'vanguard_t2'"),
    (lambda o: o["vanguard_t2"]["pieces"].__setitem__(1, "sword_t1"), "distinct slots"),
    (lambda o: o["vanguard_t2"].__setitem__("pieces", ["sword_t2"]), "at least 2 base ids"),
    (lambda o: o["windstalker_t2"]["pieces"].__setitem__(0, "sword_t2"), "already in set 'vanguard_t2'"),
    (lambda o: o["vanguard_t2"]["bonuses"].__setitem__("5", {"hp": 1}), "threshold '5' must be an integer in \\[2, 4\\]"),
    (lambda o: o["vanguard_t2"]["bonuses"].__setitem__("1", {"hp": 1}), "threshold '1'"),
    (lambda o: o["vanguard_t2"]["bonuses"]["2"].__setitem__("luck", 1), "unknown stat 'luck'"),
    (lambda o: o["vanguard_t2"]["bonuses"]["2"].__setitem__("hp", -3), "'hp' must be > 0"),
    (lambda o: o["vanguard_t2"]["bonuses"].__setitem__("3", {}), "must be a non-empty object"),
    (lambda o: o["vanguard_t2"].pop("bonuses"), "'bonuses' must be an object"),
])
def test_broken_sets_fail_with_clear_error(data_dir, fn, expect):  # noqa: F811
    edit(data_dir, "sets", fn)
    with pytest.raises(DataError, match=expect):
        load_game_data(data_dir)
