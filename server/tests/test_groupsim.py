import sys
from pathlib import Path

import pytest

from conftest import DATA

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import groupsim  # noqa: E402
import pacing  # noqa: E402

LEVELS = (15, 18, 20)
P = groupsim.PARTIES


def fight(boss, n, level):
    return groupsim.boss_fight(DATA, boss, P[n], level)


@pytest.mark.parametrize("level", LEVELS)
def test_group_boss_takes_two_and_a_half_to_four_minutes_with_three(level):
    r = fight("drowned_warlord", 3, level)
    assert 150 <= r["ttk"] <= 240, r
    assert r["ttk"] < 0.8 * r["enrage_s"], r


@pytest.mark.parametrize("level", LEVELS)
def test_raid_boss_takes_five_to_seven_minutes_with_ten_and_beats_the_enrage_with_five(level):
    r10, r5 = fight("ashen_colossus", 10, level), fight("ashen_colossus", 5, level)
    assert 300 <= r10["ttk"] <= 420, r10
    assert r5["ttk"] < 0.9 * r5["enrage_s"], r5
    assert r10["ttk"] < 0.9 * r10["enrage_s"], r10


@pytest.mark.parametrize("boss,n", [("drowned_warlord", 3), ("ashen_colossus", 5), ("ashen_colossus", 10)])
@pytest.mark.parametrize("level", LEVELS)
def test_healers_keep_the_tank_alive_when_telegraphs_are_dodged(boss, n, level):
    r = fight(boss, n, level)
    assert r["tank_in_dps"] <= 0.8 * r["heal_dps"], r
    assert r["max_hit"] < 0.3 * r["tank_hp"], r


def test_solo_crypt_boss_stays_well_below_the_enrage_for_every_class():
    (row,) = [r for r in pacing.ttk_table(DATA) if r[0] == "whisper_lich"]
    for c, t in row[3].items():
        assert t <= 150, (c, t)
        assert t < DATA.bosses["whisper_lich"]["enrage_s"] * 0.85, (c, t)


@pytest.mark.parametrize("dungeon,n,level,lo,hi", [
    *[("sunken_bastion", 3, lv, 20, 40) for lv in LEVELS],
    ("ashen_sanctum", 10, 20, 20, 40),
    ("ashen_sanctum", 5, 20, 20, 60),
])
def test_trash_pulls_take_twenty_to_forty_seconds(dungeon, n, level, lo, hi):
    pulls = groupsim.trash_pulls(DATA, dungeon)
    assert len(pulls) >= 5
    for mobs in pulls:
        r = groupsim.pull(DATA, dungeon, mobs, P[n], level)
        assert lo <= r["ttk"] <= hi, (mobs, r)
        assert r["tank_net_loss_pct"] < 50, (mobs, r)


def test_every_template_mob_is_part_of_exactly_one_pull():
    for dungeon in ("sunken_bastion", "ashen_sanctum"):
        total = sum(sp["count"] for sp in DATA.regions[DATA.dungeons[dungeon]["region"]]["mob_spawns"])
        assert sum(len(p) for p in groupsim.trash_pulls(DATA, dungeon)) == total


def test_expected_gear_wears_the_class_set():
    for cls, base in (("warrior", "sword_t2"), ("ranger", "bow_t2"), ("cleric", "mace_t2")):
        gear = groupsim.expected_gear(DATA, cls, 18)
        assert gear["weapon"].base == base
        assert sum(it.base in next(s for s in DATA.sets.values() if base in s["pieces"])["pieces"]
                   for it in gear.values()) == 4
