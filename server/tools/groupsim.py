"""Deterministic group / raid balance simulator (S-039). No network, no RNG; expected values only.

    python server/tools/groupsim.py [data_dir]

Assumptions (all tunable below), on top of the solo model in pacing.py:
- Gear: per slot the best tier-2 base with req_level <= level, except that the class's 4-piece set is worn (its
  bonuses apply). Items are 60% rare / 40% epic; every affix stat is equally likely, so each stat gets the expected
  value of the real roll (ilvl = player level); all gear is enhanced +3.
- Free points: warrior 50% str / 50% vit, ranger all dex, mage all int.
- A healer contributes HEALER_DPS_SHARE of its damage (it spends its time on heal_circle and positioning), a tank
  TANK_DPS_SHARE; everyone is under the per-rank uptime of pacing.UPTIME.
- Adds are killed one after the other by the whole group (no cleave), the boss takes no damage meanwhile.
- Every mob hit on the tank misses with the tank's dodge stat (1 - dodge), every player hit on a mob with the mob's; a mage's
  heal_circle heals heal_pct of the tank's max HP once per cooldown and is never wasted.
"""
import math
import sys
from types import SimpleNamespace

import pacing
from haelion_server.data import GameData, load_game_data
from haelion_server.world.stats import stats_for

DATA_DIR = pacing.DATA_DIR
EPIC_SHARE = 0.4
ENHANCE = 3
HEALER_DPS_SHARE = 0.5
TANK_DPS_SHARE = 0.9
PULL_LINK_M = 5.0
OFFHAND = {"sword": "shield", "bow": "quiver", "wand": "tome"}
ALLOC = {"warrior": {"str": 0.5, "vit": 0.5}, "ranger": {"dex": 1.0}, "mage": {"int": 1.0}}
PARTIES = {
    3: ("warrior", "ranger", "mage"),
    5: ("warrior", "ranger", "ranger", "ranger", "mage"),
    10: ("warrior", "warrior", "ranger", "ranger", "ranger", "ranger", "ranger", "mage", "mage", "mage"),
}
SHARE = {"warrior": TANK_DPS_SHARE, "ranger": 1.0, "mage": HEALER_DPS_SHARE}


def expected_gear(data: GameData, class_id: str, level: int) -> dict[str, SimpleNamespace]:
    items = data.items
    weapon_type = data.classes[class_id]["weapon"].split("_")[0]
    wanted = {"weapon": weapon_type, "offhand": OFFHAND[weapon_type]}
    set_pieces = next((s["pieces"] for s in data.sets.values() if f"{weapon_type}_t2" in s["pieces"]), [])
    best: dict[str, tuple[int, str]] = {}
    for bid, b in items["bases"].items():
        slot = b.get("slot")
        if slot is None or b.get("unique") or b["tier"] != 2 or b["req_level"] > level:
            continue
        if slot in wanted and b["type"] != wanted[slot]:
            continue
        key = (bid in set_pieces, b["req_level"], bid)
        if slot not in best or key > best[slot]:
            best[slot] = key
    n_aff = (1 - EPIC_SHARE) * items["rarities"]["rare"]["affixes"] + EPIC_SHARE * items["rarities"]["epic"]["affixes"]
    p_stat = n_aff / len(items["affixes"])
    gear = {}
    for slot, (_, _, bid) in best.items():
        scale = 1 + items["ilvl_scale"] * max(0, level - items["bases"][bid]["req_level"])
        affixes = [(stat, p_stat * sum(a["tiers"]["2"]) / 2 * scale) for stat, a in items["affixes"].items()]
        gear[slot] = SimpleNamespace(base=bid, enhance=ENHANCE, affixes=affixes)
    return gear


def geared_stats(data: GameData, class_id: str, level: int) -> dict[str, float]:
    free = data.balance["growth"]["free_points_per_level"] * (level - 1)
    alloc = {a: 0 for a in ("str", "dex", "int", "vit")}
    for a, share in ALLOC[class_id].items():
        alloc[a] = round(free * share)
    return stats_for(data, class_id, level, alloc, expected_gear(data, class_id, level))[1]


def party_dps(data: GameData, party: tuple[str, ...], level: int, defense: float, uptime: float,
              miss: float = 0.0) -> float:
    cache: dict[str, float] = {}
    total = 0.0
    for c in party:
        if c not in cache:
            cache[c] = pacing.class_dps(data, c, level, defense, uptime, geared_stats(data, c, level), miss) * SHARE[c]
        total += cache[c]
    return total


def _mob_dps_on(data: GameData, mob_id: str, atk: float, abilities: list[str], cd_mult: float,
                victim: dict[str, float]) -> float:
    """Damage per second a mob inflicts on one victim: basic attacks and abilities alike, each missing with the
    victim's dodge chance (S-063: no telegraphs, nothing to step out of)."""
    m = data.mobs[mob_id]
    mit = 1 - victim["defense"] / (victim["defense"] + data.balance["damage"]["k"] * m["level"])
    dps = atk * mit / m["attack_interval_s"]
    for aid in abilities:
        ab = data.abilities[aid]
        dps += atk * ab["skill_pct"] * mit / (ab["cooldown_s"] * cd_mult)
    return dps * (1 - victim["dodge"])


def boss_fight(data: GameData, boss_id: str, party: tuple[str, ...], level: int) -> dict[str, float]:
    boss, spec = data.mobs[boss_id], data.bosses[boss_id]
    sc = spec.get("scaling", {"hp_per_extra_player": 0, "dmg_per_extra_player": 0})
    extra = len(party) - 1
    hp = boss["hp"] * (1 + sc["hp_per_extra_player"] * extra)
    atk = boss["attack"] * (1 + sc["dmg_per_extra_player"] * extra)
    dps = party_dps(data, party, level, boss["defense"], pacing.UPTIME["boss"], pacing.mob_dodge(data, boss_id))
    ttk, add_s = hp / dps, 0.0
    for ph in spec["phases"]:
        if "adds" in ph:
            a = data.mobs[ph["adds"]["mob"]]
            add_s += ph["adds"]["count"] * pacing.mob_hp(data, ph["adds"]["mob"]) / party_dps(
                data, party, level, a["defense"], pacing.UPTIME["normal"], pacing.mob_dodge(data, ph["adds"]["mob"]))
    tank = geared_stats(data, "warrior", level)
    n_heal = party.count("mage")
    heal_pct = data.abilities["heal_circle"]["heal_pct"] / data.abilities["heal_circle"]["cooldown_s"]
    worst_in = max_hit = 0.0
    for ph in spec["phases"]:
        a = atk * ph.get("dmg_mult", 1.0)
        worst_in = max(worst_in, _mob_dps_on(data, boss_id, a, ph["abilities"], ph.get("cooldown_mult", 1.0), tank))
        mit = 1 - tank["defense"] / (tank["defense"] + data.balance["damage"]["k"] * boss["level"])
        max_hit = max(max_hit, max(a * data.abilities[x]["skill_pct"] * mit for x in ph["abilities"]))
    return {"hp": hp, "dps": dps, "ttk": ttk + add_s, "add_s": add_s, "enrage_s": spec["enrage_s"],
            "tank_hp": tank["hp"], "tank_in_dps": worst_in, "heal_dps": (n_heal * heal_pct + data.balance["hp_regen"]["in_combat_pct_per_s"] / 100) * tank["hp"],
            "max_hit": max_hit}


def trash_pulls(data: GameData, dungeon_id: str) -> list[list[str]]:
    """Pulls of the instance template: spawn entries within PULL_LINK_M of each other (single linkage) pull together."""
    entries = data.regions[data.dungeons[dungeon_id]["region"]]["mob_spawns"]
    groups: list[list[int]] = []
    for i, sp in enumerate(entries):
        near = [g for g in groups if any(math.dist(sp["pos"], entries[j]["pos"]) <= PULL_LINK_M for j in g)]
        merged = [i] + [j for g in near for j in g]
        groups = [g for g in groups if g not in near] + [merged]
    return [[m for j in sorted(g) for m in [entries[j]["mob"]] * entries[j]["count"]] for g in groups]


def pull(data: GameData, dungeon_id: str, mobs: list[str], party: tuple[str, ...], level: int) -> dict[str, float]:
    """Kill time of a pull (mobs die one after the other, with the dungeon's trash HP multipliers) and the tank's net
    HP loss: all mobs hit the tank while they live, the mages' heal_circle counters it."""
    tank = geared_stats(data, "warrior", level)
    mult = data.dungeons[dungeon_id].get("trash_hp_mult", {})
    heal = party.count("mage") * data.abilities["heal_circle"]["heal_pct"] / data.abilities["heal_circle"]["cooldown_s"] \
        + data.balance["hp_regen"]["in_combat_pct_per_s"] / 100  # the mages' heal_circle plus the tank's own regeneration
    t, lost = 0.0, 0.0
    for m in mobs:
        md = data.mobs[m]
        t += pacing.mob_hp(data, m) * mult.get(md["rank"], 1) / party_dps(
            data, party, level, md["defense"], pacing.UPTIME[md["rank"]], pacing.mob_dodge(data, m))
        atk = md["attack"] * md.get("elite", {}).get("dmg_mult", 1)
        lost += _mob_dps_on(data, m, atk, md["abilities"], 1.0, tank) * t
    return {"ttk": t, "tank_net_loss_pct": max(0.0, 100 * (lost - heal * tank["hp"] * t) / tank["hp"])}


def main(argv: list[str]) -> None:
    data = load_game_data(argv[1] if len(argv) > 1 else DATA_DIR)
    print("boss fights (expected gear; ttk includes add kills)")
    for boss, n in (("whisper_lich", 1), ("drowned_warlord", 3), ("ashen_colossus", 5), ("ashen_colossus", 10)):
        for lv in (15, 18, 20):
            party = PARTIES[n] if n > 1 else ("warrior",)
            r = boss_fight(data, boss, party, lv)
            print(f"{boss:<16} n={n:<2} L{lv}  ttk {r['ttk']:6.1f}s enrage {r['enrage_s']}s  tank in {r['tank_in_dps']:5.1f}/s "
                  f"heal {r['heal_dps']:5.1f}/s  max hit {r['max_hit']:5.1f} / hp {r['tank_hp']:.0f}")
    for dungeon, n in (("sunken_bastion", 3), ("ashen_sanctum", 5), ("ashen_sanctum", 10)):
        print(f"\n{dungeon} trash pulls with {n} players (ttk s / tank net hp loss %)")
        for mobs in trash_pulls(data, dungeon):
            print(f"  {','.join(sorted(set(mobs))):<34} x{len(mobs)}  " + "  ".join(
                f"L{lv} {(r := pull(data, dungeon, mobs, PARTIES[n], lv))['ttk']:5.1f}s/{r['tank_net_loss_pct']:3.0f}%"
                for lv in (15, 18, 20)))


if __name__ == "__main__":
    main(sys.argv)
