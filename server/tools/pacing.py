"""Deterministic offline pacing and time-to-kill estimator (S-025). No network, no RNG.

    python server/tools/pacing.py [data_dir]

Assumptions (all tunable below): the player always hunts the best xp/s option it can fight (mob level <= level + MAX_OVER),
kills are paced by TTK + OVERHEAD_S, claims every available quest at once (plus QUEST_OVERHEAD_S each) and repeats a daily
once per DAILY_PERIOD_S of play. It is a solo model: group dungeons (max_players > 1) and their quests are left out. Gear: best base per slot with req_level <= level, enhanced +level//4. Free points all go
into the class attack attribute. DPS = basic attack + ability rotation (cooldowns, cast times), average crit, variance 1,
scaled by an uptime factor per mob rank (dodging, repositioning).
"""
import sys
from pathlib import Path
from types import SimpleNamespace

from haelion_server.data import GameData, load_game_data
from haelion_server.world.stats import stats_for

DATA_DIR = Path(__file__).resolve().parents[2] / "shared" / "data"
MAX_OVER = 2
OVERHEAD_S = {"normal": 8.0, "elite": 15.0, "boss": 0.0}
UPTIME = {"normal": 0.85, "elite": 0.75, "boss": 0.65}
QUEST_OVERHEAD_S = 90.0
DUNGEON_OVERHEAD_S = 150.0
DAILY_PERIOD_S = 3 * 3600
STEP_S = 30.0
OFFHAND = {"shield": "shield", "bow": "quiver", "mace": "tome"}


def _gear(data: GameData, class_id: str, level: int) -> dict[str, SimpleNamespace]:
    weapon_type = data.classes[class_id]["weapon"].split("_")[0]
    wanted = {"weapon": weapon_type, "offhand": OFFHAND.get(weapon_type, weapon_type)}
    best: dict[str, tuple[int, str]] = {}
    for bid, b in data.items["bases"].items():
        slot = b.get("slot")
        if slot is None or b.get("unique") or b["req_level"] > level:
            continue
        if slot in wanted and b["type"] != wanted[slot]:
            continue
        key = (b["req_level"], bid)
        if slot not in best or key > best[slot]:
            best[slot] = key
    return {s: SimpleNamespace(base=bid, enhance=level // 4, affixes=[]) for s, (_, bid) in best.items()}


def player_stats(data: GameData, class_id: str, level: int) -> dict[str, float]:
    cls = data.classes[class_id]
    free = data.balance["growth"]["free_points_per_level"] * (level - 1)
    alloc = {a: 0 for a in ("str", "dex", "int", "vit")}
    alloc[cls["attack_attribute"]] = free
    return stats_for(data, class_id, level, alloc, _gear(data, class_id, level))[1]


def class_dps(data: GameData, class_id: str, level: int, defense: float, uptime: float,
              st: dict[str, float] | None = None) -> float:
    """Single-target damage per second of the basic attack plus the damaging abilities in a greedy rotation."""
    cfg, cls = data.balance["damage"], data.classes[class_id]
    st = st or player_stats(data, class_id, level)
    crit = 1 + min(1.0, st["crit"]) * (cfg["crit_multiplier"] - 1)
    mit = 1 - defense / (defense + cfg["k"] * level)

    def hit(pct: float) -> float:
        return st["attack"] * pct * mit * crit

    basic = cls["basic_attack"]
    busy, dps = 0.0, 0.0
    for aid in cls["abilities"]:
        ab = data.abilities[aid]
        if "skill_pct" not in ab:
            continue
        busy += ab["cast_time_s"] / ab["cooldown_s"]
        dps += hit(ab["skill_pct"]) / ab["cooldown_s"]
    dps += hit(basic["skill_pct"]) * st["atk_speed"] / basic["interval_s"] * max(0.0, 1 - busy)
    return dps * uptime


def mob_hp(data: GameData, mob_id: str) -> float:
    m = data.mobs[mob_id]
    return m["hp"] * m.get("elite", {}).get("hp_mult", 1)


def ttk(data: GameData, class_id: str, level: int, mob_id: str) -> float:
    m = data.mobs[mob_id]
    return mob_hp(data, mob_id) / class_dps(data, class_id, level, m["defense"], UPTIME[m["rank"]])


def hp_lost_pct(data: GameData, class_id: str, level: int, mob_id: str) -> float:
    """Share of the player's max HP one fight takes off: the mob's basic hits plus its abilities on cooldown, no dodging."""
    m, st = data.mobs[mob_id], player_stats(data, class_id, level)
    atk = m["attack"] * m.get("elite", {}).get("dmg_mult", 1)
    mit = 1 - st["defense"] / (st["defense"] + data.balance["damage"]["k"] * m["level"])
    dps = 0.0
    for aid in m["abilities"]:
        ab = data.abilities[aid]
        dps += atk * ab["skill_pct"] * mit / ab["cooldown_s"]
    dps += atk * mit / m["attack_interval_s"]
    return 100 * dps * ttk(data, class_id, level, mob_id) / st["hp"]


def xp_factor(data: GameData, player_lvl: int, mob_lvl: int) -> float:
    cfg = data.balance["xp"]
    over = max(0, player_lvl - mob_lvl - cfg["level_diff_free"])
    return min(1.0, max(cfg["min_factor"], 1 - cfg["level_diff_penalty"] * over))


def mob_xp(data: GameData, mob_id: str, level: int) -> float:
    m = data.mobs[mob_id]
    return m["xp_reward"] * m.get("elite", {}).get("xp_mult", 1) * xp_factor(data, level, m["level"])


def _spawn_stats(data: GameData, region_id: str) -> dict[str, tuple[int, float]]:
    """mob id -> (spawn count, respawn_s) of the open-world region."""
    out: dict[str, int] = {}
    for sp in data.regions[region_id]["mob_spawns"]:
        out[sp["mob"]] = out.get(sp["mob"], 0) + sp["count"]
    return {mid: (n, data.mobs[mid]["respawn_s"]) for mid, n in out.items()}


def _options(data: GameData, class_id: str, level: int,
             region_id: str) -> list[tuple[float, float, dict[str, float]]]:
    """(xp per second, share of time it can absorb, kills per second by mob id) for each farmable option, best first."""
    opts = []
    for mid, (count, respawn) in _spawn_stats(data, region_id).items():
        m = data.mobs[mid]
        if m["level"] > level + MAX_OVER:
            continue
        cycle = ttk(data, class_id, level, mid) + OVERHEAD_S[m["rank"]]
        share = min(1.0, count / respawn * cycle)
        opts.append((mob_xp(data, mid, level) / cycle, share, {mid: 1 / cycle}))
    for did, d in data.dungeons.items():
        if d["max_players"] > 1 or level < d["min_level"] or data.mobs[d["boss"]]["level"] > level + MAX_OVER:
            continue
        reg = data.regions[d["region"]]
        xp = time = 0.0
        kills: dict[str, float] = {}
        for sp in reg["mob_spawns"]:
            xp += sp["count"] * mob_xp(data, sp["mob"], level)
            time += sp["count"] * (ttk(data, class_id, level, sp["mob"]) + OVERHEAD_S["normal"])
            kills[sp["mob"]] = kills.get(sp["mob"], 0) + sp["count"]
        boss = reg["boss_spawn"]["boss"]
        xp += mob_xp(data, boss, level)
        time += ttk(data, class_id, level, boss) + DUNGEON_OVERHEAD_S
        kills[boss] = 1
        opts.append((xp / time, 1.0, {m: n / time for m, n in kills.items()}))
    return sorted(opts, key=lambda o: o[:2], reverse=True)


def xp_rate(data: GameData, class_id: str, level: int, region_id: str = "greenvale") -> float:
    rate, left = 0.0, 1.0
    for per_s, share, _ in _options(data, class_id, level, region_id):
        take = min(share, left)
        rate += per_s * take
        left -= take
        if left <= 0:
            break
    return rate


def simulate(data: GameData, class_id: str, target: int = 20, region_id: str = "greenvale",
             limit_h: float = 400.0) -> dict[int, float]:
    """Level -> cumulative hours at which it is first reached (level 1 = 0)."""
    quests = sorted(data.quests.items(), key=lambda kv: kv[1]["min_level"])
    level, xp, t = 1, 0.0, 0.0
    reached = {1: 0.0}
    claimed: set[str] = set()
    next_daily: dict[str, float] = {}
    rates: dict[int, float] = {}
    while level < target and t < limit_h * 3600:
        for qid, q in quests:
            if q["min_level"] > level or any(
                    o["type"] == "pvp_kill"
                    or o["type"] == "clear_dungeon" and data.dungeons[o["dungeon"]]["max_players"] > 1
                    for o in q["objectives"]):
                continue
            if q["type"] == "daily":
                if next_daily.get(qid, 0.0) > t:
                    continue
                next_daily[qid] = t + DAILY_PERIOD_S
            elif qid in claimed or any(p not in claimed for p in q.get("prerequisites", [])):
                continue
            claimed.add(qid)
            xp += q["rewards"]["xp"]
            t += QUEST_OVERHEAD_S
        while level < target and xp >= data.xp_to_next(level):
            xp -= data.xp_to_next(level)
            level += 1
            reached[level] = t / 3600
        if level not in rates:
            rates[level] = xp_rate(data, class_id, level, region_id)
        rate = rates[level]
        if rate <= 0:
            break
        xp += rate * STEP_S
        t += STEP_S
    return reached


def pacing_table(data: GameData, target: int = 20) -> dict[int, dict[str, float]]:
    per_class = {c: simulate(data, c, target) for c in data.classes}
    return {lv: {c: per_class[c].get(lv, float("inf")) for c in per_class} for lv in range(1, target + 1)}


def ttk_table(data: GameData) -> list[tuple[str, int, str, dict[str, float], dict[str, float]]]:
    rows = []
    for mid, m in data.mobs.items():
        lv = m["level"]
        rows.append((mid, lv, m["rank"], {c: ttk(data, c, lv, mid) for c in data.classes},
                     {c: hp_lost_pct(data, c, lv, mid) for c in data.classes}))
    return sorted(rows, key=lambda r: r[1])


def main(argv: list[str]) -> None:
    data = load_game_data(argv[1] if len(argv) > 1 else DATA_DIR)
    table = pacing_table(data)
    classes = list(data.classes)
    print("level  " + "  ".join(f"{c:>8}" for c in classes) + "      mean  (cumulative hours)")
    for lv, row in table.items():
        vals = list(row.values())
        print(f"{lv:>5}  " + "  ".join(f"{v:8.2f}" for v in vals) + f"  {sum(vals) / len(vals):8.2f}")
    print("\nTTK seconds at the mob's own level (assumes gear and uptime from the module docstring)")
    print(f"{'mob':<18}{'lvl':>4} {'rank':<7}" + "".join(f"{c:>9}" for c in classes) + "   hp lost % per kill")
    for mid, lvl, rank, row, lost in ttk_table(data):
        print(f"{mid:<18}{lvl:>4} {rank:<7}" + "".join(f"{v:9.1f}" for v in row.values())
              + "   " + " ".join(f"{v:5.0f}" for v in lost.values()))


if __name__ == "__main__":
    main(sys.argv)
