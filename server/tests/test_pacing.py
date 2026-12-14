import sys
from pathlib import Path

import pytest

from conftest import DATA

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import pacing  # noqa: E402

CLASSES = list(DATA.classes)
HOURS = {c: pacing.simulate(DATA, c) for c in CLASSES}


def mean_hours(level):
    return sum(HOURS[c][level] for c in CLASSES) / len(CLASSES)


def test_pacing_hits_the_region_targets():
    # S-056: levels 1-10 are fast (1-2 h). Level 20 moved from 9-14 h to 3.5-6.5 h with the 2-3 hit kills and the xp raise.
    assert 1.0 <= mean_hours(10) <= 2.0, mean_hours(10)
    assert 3.5 <= mean_hours(20) <= 6.5, mean_hours(20)
    for c in CLASSES:
        assert 1.0 <= HOURS[c][10] <= 2.0, (c, HOURS[c][10])
        assert 3.5 <= HOURS[c][20] <= 7.0, (c, HOURS[c][20])


def test_pacing_is_monotone_and_complete():
    for c in CLASSES:
        assert sorted(HOURS[c]) == list(range(1, 21))
        hs = [HOURS[c][lv] for lv in range(1, 21)]
        assert all(b > a for a, b in zip(hs[:-1], hs[1:-1])) and hs[-1] >= hs[-2]


def test_pacing_is_deterministic():
    assert pacing.simulate(DATA, "ranger") == HOURS["ranger"]


@pytest.mark.parametrize("rank,lo,hi", [("normal", 1.2, 4.0), ("elite", 10.0, 30.0)])
def test_ttk_bands_by_rank(rank, lo, hi):
    rows = [r for r in pacing.ttk_table(DATA) if r[2] == rank and DATA.mobs[r[0]].get("wildlife") != "flee"]  # game that runs is not a fight
    assert rows
    for mid, _, _, per_class, _ in rows:
        for c, t in per_class.items():
            assert lo <= t <= hi, (mid, c, t)


@pytest.mark.parametrize("rank,lo,hi", [("normal", 1.8, 3.3), ("veteran", 4.0, 7.0), ("elite", 13.5, 21.5)])
def test_hits_to_kill_bands_by_rank(rank, lo, hi):
    """User decision (S-056): normal 2-3 hits, veteran (camp elite) 5-6, elite 15-20, for every class at the mob's level."""
    for c, (low, high) in pacing.hits_table(DATA)[rank].items():
        assert lo <= low and high <= hi, (rank, c, low, high)


def test_solo_boss_ttk_is_under_two_and_a_half_minutes_and_beats_the_enrage():
    """Group and raid bosses are checked with the group simulator (test_groupsim.py)."""
    solo = {d["boss"] for d in DATA.dungeons.values() if d["max_players"] == 1}
    rows = [r for r in pacing.ttk_table(DATA) if r[0] in solo]
    assert rows
    for mid, _, _, per_class, _ in rows:
        enrage = DATA.bosses[mid]["enrage_s"]
        floor = 90 if DATA.mobs[mid].get("variant_of") else 110  # the level-10 isle lich (S-064) is a shorter solo fight
        assert floor <= sum(per_class.values()) / len(per_class) <= 180
        assert all(75 <= t <= 150 and t < enrage for t in per_class.values()), (mid, per_class)


def test_main_quest_chain_is_linear_with_rising_levels():
    main = {q: d for q, d in DATA.quests.items() if d["type"] == "main"}
    assert len(main) == 10
    roots = [q for q, d in main.items() if not d.get("prerequisites")]
    assert len(roots) == 1
    nxt = {}
    for q, d in main.items():
        pre = d.get("prerequisites", [])
        assert len(pre) <= 1 and all(p in main for p in pre), q
        for p in pre:
            assert p not in nxt, f"{p} has two successors"
            nxt[p] = q
    chain, cur = [], roots[0]
    while cur:
        chain.append(cur)
        cur = nxt.get(cur)
    assert set(chain) == set(main)
    levels = [main[q]["min_level"] for q in chain]
    assert levels == sorted(levels) and levels[0] == 1 and 16 <= levels[-1] <= 20
    assert any(o["type"] == "clear_dungeon" for q in chain for o in main[q]["objectives"])
    (last,) = main[chain[-1]]["objectives"]
    assert (last["type"], last["mob"]) == ("kill", "bandit_chieftain")


def test_quest_levels_fit_their_targets():
    for qid, q in DATA.quests.items():
        for o in q["objectives"]:
            if o["type"] == "clear_dungeon":
                assert q["min_level"] >= DATA.dungeons[o["dungeon"]]["min_level"], qid
            if o["type"] in ("kill", "collect"):
                mobs = [o["mob"]] if o["type"] == "kill" else [s["mob"] for s in o["from"]]
                assert all(DATA.mobs[m]["level"] - 8 <= q["min_level"] <= DATA.mobs[m]["level"] + 3 for m in mobs), qid


def test_quest_mix_and_counts():
    by_type = {t: [d for d in DATA.quests.values() if d["type"] == t] for t in ("main", "side", "daily")}
    assert len(by_type["side"]) >= 6 and len(by_type["daily"]) == 3
    kinds = {o["type"] for q in by_type["side"] for o in q["objectives"]}
    assert {"kill", "collect", "explore", "talk"} <= kinds
    assert sum(1 for q in DATA.quests.values() if q["rewards"].get("choices")) >= 3
