import random

import pytest

from conftest import DATA
from haelion_server.data import DataError, load_game_data
from haelion_server.items import roll_item, roll_rarity
from test_data import data_dir, edit  # noqa: F401 (data_dir is a fixture)

AFFIX_COUNT = {"common": 0, "rare": 1, "epic": 2, "legendary": 3}


def test_real_items_cover_slots_tiers_and_classes():
    bases = [b for b in DATA.items["bases"].values() if "kind" not in b]
    assert {b["slot"] for b in bases} == {"weapon", "offhand", "helmet", "chest", "gloves", "boots", "ring"}
    assert {b["tier"] for b in bases} == {1, 2}
    for cls, weapon, offhand in (("warrior", "sword", "shield"), ("ranger", "bow", "quiver"), ("cleric", "mace", "tome")):
        assert DATA.items["types"][weapon]["class"] == cls and DATA.items["types"][offhand]["class"] == cls
    assert "class" not in DATA.items["types"]["helmet"]


@pytest.mark.parametrize("fn,expect", [
    (lambda o: o["bases"]["sword_t1"].__setitem__("slot", "hands"), "bases.sword_t1: unknown slot 'hands'"),
    (lambda o: o["bases"]["sword_t1"].__setitem__("slot", "offhand"), "does not fit slot 'offhand'"),
    (lambda o: o["bases"]["sword_t1"]["stats"].__setitem__("luck", 1), "unknown stat 'luck'"),
    (lambda o: o["affixes"].__setitem__("luck", o["affixes"]["hp"]), "affixes.luck: unknown stat"),
    (lambda o: o["affixes"]["hp"]["tiers"].__setitem__("2", [10, 40]), "tier 2 range overlaps the previous tier"),
    (lambda o: o["affixes"]["hp"]["tiers"].__setitem__("1", [9, 5]), "must be \\[min, max\\]"),
    (lambda o: o["tiers"]["2"].__setitem__("levels", [8, 20]), "tiers.2: 'levels' must start"),
    (lambda o: o["bases"]["sword_t2"].__setitem__("req_level", 3), "'req_level' must be an integer within tier"),
    (lambda o: o["rarities"]["rare"].__setitem__("affixes", 2), "rarities.rare: 'affixes' must be 1"),
    (lambda o: o["types"]["bow"].__setitem__("class", "wizard"), "unknown class 'wizard'"),
    (lambda o: o["bases"]["sword_t1"].__setitem__("unique", True), "unique items need"),
])
def test_broken_items_fail_with_clear_error(data_dir, fn, expect):  # noqa: F811
    edit(data_dir, "items", fn)
    with pytest.raises(DataError, match=expect):
        load_game_data(data_dir)


@pytest.mark.parametrize("rarity", AFFIX_COUNT)
def test_affix_count_by_rarity_and_no_duplicate_stats(rarity):
    for seed in range(50):
        it = roll_item(DATA, "helmet_t1_a", 5, rarity, random.Random(seed))
        stats = [s for s, _ in it.affixes]
        assert len(stats) == AFFIX_COUNT[rarity] and len(set(stats)) == len(stats)
        assert (it.uid, it.enhance, it.bound, it.rarity, it.base, it.ilvl) == (0, 0, False, rarity, "helmet_t1_a", 5)


def test_roll_deterministic_with_seed():
    a = roll_item(DATA, "sword_t2", 15, "legendary", random.Random(7))
    assert a == roll_item(DATA, "sword_t2", 15, "legendary", random.Random(7))
    assert a != roll_item(DATA, "sword_t2", 15, "legendary", random.Random(8))
    assert [roll_rarity(DATA, random.Random(3)) for _ in range(5)] == [roll_rarity(DATA, random.Random(3)) for _ in range(5)]


def test_values_scale_with_tier_and_ilvl():
    def hp_max(base, ilvl):
        vals = []
        for seed in range(300):
            it = roll_item(DATA, base, ilvl, "legendary", random.Random(seed))
            vals += [v for s, v in it.affixes if s == "hp"]
        return min(vals), max(vals)

    lo1, hi1 = hp_max("helmet_t1_a", 1)
    lo2, hi2 = hp_max("helmet_t2_a", 11)
    assert 5 <= lo1 and hi1 <= 15 and 16 <= lo2 and hi2 <= 35
    assert hp_max("helmet_t1_a", 10)[1] > hi1
    rolled = roll_item(DATA, "helmet_t1_a", 1, "legendary", random.Random(1)).affixes
    assert all(isinstance(v, int) == (s not in ("crit", "atk_speed")) for s, v in rolled)


def test_rarity_weights_respected():
    rng = random.Random(1)
    counts = {r: 0 for r in AFFIX_COUNT}
    for _ in range(2000):
        counts[roll_rarity(DATA, rng)] += 1
    assert counts["common"] > counts["rare"] > counts["epic"] > counts["legendary"] > 0


def test_unique_base_fixed_affixes_and_bound(data_dir):  # noqa: F811
    edit(data_dir, "items", lambda o: o["bases"].__setitem__("boss_blade", {
        **o["bases"]["sword_t1"], "unique": True, "affixes": [{"stat": "attack", "value": 9}, {"stat": "crit", "value": 0.05}]}))
    gd = load_game_data(data_dir)
    it = roll_item(gd, "boss_blade", 3, "common", random.Random(1))
    assert it.bound and it.rarity == "legendary" and it.affixes == (("attack", 9), ("crit", 0.05))
