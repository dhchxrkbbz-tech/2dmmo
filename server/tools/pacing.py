"""Deterministic offline pacing and time-to-kill estimator (S-025). No network, no RNG.

    python server/tools/pacing.py [data_dir] [--region=<id>] [--target=<level>]

Assumptions (all tunable below): the player always hunts the best xp/s option it can fight (mob level <= level + MAX_OVER),
kills are paced by TTK + OVERHEAD_S plus the walk to the next camp (the world is one 1.5 km map, W-007c: camp distances from
the region data, speed from balance), claims every available quest at once (QUEST_OVERHEAD_S each plus the walk between
its NPC and the nearest waypoint, both ways) and repeats a daily once per DAILY_PERIOD_S of play. Mob camps inside the pvp
zone (Ember Wastes) are left out, like the pvp quests. It is a solo model: group dungeons (max_players > 1) and their quests are left out. Gear: best base per slot with req_level <= level, enhanced +level//4. Free points all go
into the class attack attribute. DPS = basic attack + ability rotation (cooldowns, cast times), average crit, variance 1,
scaled by an uptime factor per mob rank (dodging, repositioning).
"""
import math
import sys
from pathlib import Path
from types import SimpleNamespace

from haelion_server.data import GameData, load_game_data
from haelion_server.world.stats import stats_for

DATA_DIR = Path(__file__).resolve().parents[2] / "shared" / "data"
MAX_OVER = 2
OVERHEAD_S = {"normal": 5.0, "elite": 12.0, "boss": 0.0}  # in-camp only (loot, repositioning); the walk between camps is added explicitly
UPTIME = {"normal": 0.85, "elite": 0.75, "boss": 0.65}
DUNGEON_TRASH_OVERHEAD_S = 8.0
QUEST_OVERHEAD_S = 90.0
DUNGEON_OVERHEAD_S = 150.0
DAILY_PERIOD_S = 3 * 3600
STEP_S = 30.0
REST_ABOVE_PCT = 40.0  # a player rests only when a kill took more than this share of its max hp
OFFHAND = {"sword": "shield", "bow": "quiver", "wand": "tome"}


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


def loadout(cls: dict) -> tuple[dict, list[str]]:
    """The class's auto-attack for the modelled starting weapon type and its ability bar."""
    basic = (cls.get("weapon_basic") or {}).get(cls["weapon"].split("_")[0], cls["basic_attack"])
    return basic, list(cls["loadout"]["bar"])


def mob_dodge(data: GameData, mob_id: str) -> float:
    """The miss chance of a hit on this mob (balance.dodge_stat)."""
    cfg, m = data.balance["dodge_stat"], data.mobs[mob_id]
    return min(cfg["cap"], m.get("dodge", cfg["mob_by_rank"][m["rank"]]))


def class_dps(data: GameData, class_id: str, level: int, defense: float, uptime: float,
              st: dict[str, float] | None = None, miss: float = 0.0) -> float:
    """Single-target damage per second of the auto-attack plus the damaging abilities in a greedy rotation; `miss` is the
    target's dodge chance (S-063: homing and target lock leave only the miss roll)."""
    cfg, cls = data.balance["damage"], data.classes[class_id]
    st = st or player_stats(data, class_id, level)
    crit = 1 + min(1.0, st["crit"]) * (cfg["crit_multiplier"] - 1)
    mit = 1 - defense / (defense + cfg["k"] * level)

    def hit(pct: float) -> float:
        return st["attack"] * pct * mit * crit

    basic, ids = loadout(cls)
    busy, dps = 0.0, 0.0
    for aid in ids:
        ab = data.abilities[aid]
        if "skill_pct" not in ab:
            continue
        busy += ab["cast_time_s"] / ab["cooldown_s"]
        dps += hit(ab["skill_pct"]) / ab["cooldown_s"]
    dps += hit(basic["skill_pct"]) * st["atk_speed"] / basic["interval_s"] * max(0.0, 1 - busy)
    return dps * uptime * (1 - miss)


def avg_hit(data: GameData, class_id: str, level: int, defense: float, st: dict[str, float] | None = None) -> float:
    """Average damage of one landed hit in the class's rotation (basic attacks and damaging abilities, crit averaged).
    Single target; misses do not change what a landed hit does."""
    cls = data.classes[class_id]
    basic, ids = loadout(cls)
    abilities = [data.abilities[a] for a in ids if "skill_pct" in data.abilities[a]]
    rate = sum(1 / ab["cooldown_s"] for ab in abilities)
    busy = sum(ab["cast_time_s"] / ab["cooldown_s"] for ab in abilities)
    st = st or player_stats(data, class_id, level)
    rate += st["atk_speed"] / basic["interval_s"] * max(0.0, 1 - busy)
    return class_dps(data, class_id, level, defense, 1.0, st) / rate


def hits_to_kill(data: GameData, class_id: str, level: int, mob_id: str) -> float:
    m = data.mobs[mob_id]
    return mob_hp(data, mob_id) / avg_hit(data, class_id, level, m["defense"])


def mob_hp(data: GameData, mob_id: str) -> float:
    m = data.mobs[mob_id]
    return m["hp"] * m.get("elite", {}).get("hp_mult", 1)


def ttk(data: GameData, class_id: str, level: int, mob_id: str) -> float:
    m = data.mobs[mob_id]
    return mob_hp(data, mob_id) / class_dps(data, class_id, level, m["defense"], UPTIME[m["rank"]],
                                            miss=mob_dodge(data, mob_id))


def hp_lost_pct(data: GameData, class_id: str, level: int, mob_id: str) -> float:
    """Share of the player's max HP one fight takes off: the mob's basic hits plus its abilities on cooldown, each hit
    missing with the player's dodge chance."""
    m, st = data.mobs[mob_id], player_stats(data, class_id, level)
    atk = m["attack"] * m.get("elite", {}).get("dmg_mult", 1)
    mit = 1 - st["defense"] / (st["defense"] + data.balance["damage"]["k"] * m["level"])
    dps = 0.0
    for aid in m["abilities"]:
        ab = data.abilities[aid]
        dps += atk * ab["skill_pct"] * mit / ab["cooldown_s"]
    interval = m["attack_interval_s"] * (1.0 if m["rank"] == "boss" else data.balance["ai"]["attack_interval_mult"])
    dps += atk * mit / interval  # S-055: non-boss mobs attack `attack_interval_mult` x less often
    t = ttk(data, class_id, level, mob_id)
    return max(0.0, 100 * dps * (1 - st["dodge"]) * t / st["hp"] - data.balance["hp_regen"]["in_combat_pct_per_s"] * t)


def rest_s(data: GameData, class_id: str, level: int, mob_id: str) -> float:
    """Downtime after a kill (S-065): only the hp lost beyond REST_ABOVE_PCT is waited out, at the out-of-combat regen rate
    after its delay; smaller losses regenerate while the player walks on."""
    cfg = data.balance["hp_regen"]
    over = hp_lost_pct(data, class_id, level, mob_id) - REST_ABOVE_PCT
    return cfg["out_combat_delay_s"] + over / cfg["out_combat_pct_per_s"] if over > 0 else 0.0


def xp_factor(data: GameData, player_lvl: int, mob_lvl: int) -> float:
    cfg = data.balance["xp"]
    over = max(0, player_lvl - mob_lvl - cfg["level_diff_free"])
    return min(1.0, max(cfg["min_factor"], 1 - cfg["level_diff_penalty"] * over))


def mob_xp(data: GameData, mob_id: str, level: int) -> float:
    m = data.mobs[mob_id]
    return m["xp_reward"] * m.get("elite", {}).get("xp_mult", 1) * xp_factor(data, level, m["level"])


def _speed(data: GameData) -> float:
    return float(data.balance["player"]["move_speed_mps"])


def _camps(data: GameData, region_id: str) -> list[dict]:
    """Mob groups of the open-world region outside its pvp zone."""
    reg = data.regions[region_id]
    zones = data.terrains[reg["terrain"]].zones if "terrain" in reg else None
    groups = [sp for sp in reg["mob_spawns"] if zones is None or not zones.at(*sp["pos"]).pvp]
    for cp in reg.get("camps", ()):  # hand-placed camps (the island): `size` mobs, the camp's own respawn delay; the elite counts as a normal mob
        tpl = data.camps["templates"][cp["template"]]
        groups.append({"mob": cp["mob"], "pos": cp["pos"], "count": cp["size"],
                       "respawn_s": cp.get("respawn_s", tpl.get("respawn_s", data.camps["respawn_s"]))})
    return groups


def _walk_s(data: GameData, a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1]) / _speed(data)


def _waypoint_walk_s(data: GameData, region_id: str, pos: tuple[float, float]) -> float:
    """Seconds from the nearest waypoint of the region to `pos` and back."""
    wps = data.regions[region_id].get("waypoints", ())
    return 2 * min((_walk_s(data, pos, w["pos"]) for w in wps), default=0.0)


def _spawn_stats(data: GameData, region_id: str) -> dict[str, tuple[int, float, float]]:
    """mob id -> (spawn count, respawn_s, walk seconds per kill): after a camp the player walks to the nearest other camp of
    the same mob (a mob with a single camp waits for its respawn instead, which `share` already limits)."""
    camps: dict[str, list[dict]] = {}
    for sp in _camps(data, region_id):
        camps.setdefault(sp["mob"], []).append(sp)
    out: dict[str, tuple[int, float, float]] = {}
    for mid, groups in camps.items():
        count = sum(g["count"] for g in groups)
        hop = sum(min((_walk_s(data, g["pos"], o["pos"]) for o in groups if o is not g), default=0.0) for g in groups)
        respawn = sum(g["count"] * g.get("respawn_s", data.mobs[mid]["respawn_s"]) for g in groups) / count
        out[mid] = (count, respawn, hop / count)
    return out


def _options(data: GameData, class_id: str, level: int,
             region_id: str) -> list[tuple[float, float, dict[str, float]]]:
    """(xp per second, share of time it can absorb, kills per second by mob id) for each farmable option, best first."""
    opts = []
    for mid, (count, respawn, hop_s) in _spawn_stats(data, region_id).items():
        m = data.mobs[mid]
        if m["level"] > level + MAX_OVER:
            continue
        cycle = ttk(data, class_id, level, mid) + OVERHEAD_S[m["rank"]] + hop_s + rest_s(data, class_id, level, mid)
        share = min(1.0, count / respawn * cycle)
        opts.append((mob_xp(data, mid, level) * data.regions[region_id].get("xp_mult", 1) / cycle, share, {mid: 1 / cycle}))
    for did, d in data.dungeons.items():
        if d["max_players"] > 1 or level < d["min_level"] or data.mobs[d["boss"]]["level"] > level + MAX_OVER \
                or d["entrance"]["region"] != region_id:
            continue
        reg = data.regions[d["region"]]
        xp = 0.0
        time = _waypoint_walk_s(data, d["entrance"]["region"], d["entrance"]["pos"])
        kills: dict[str, float] = {}
        for sp in reg["mob_spawns"]:
            xp += sp["count"] * mob_xp(data, sp["mob"], level)
            time += sp["count"] * (ttk(data, class_id, level, sp["mob"]) + DUNGEON_TRASH_OVERHEAD_S)
            kills[sp["mob"]] = kills.get(sp["mob"], 0) + sp["count"]
        boss = reg["boss_spawn"]["boss"]
        xp += mob_xp(data, boss, level)
        time += ttk(data, class_id, level, boss) + DUNGEON_OVERHEAD_S
        kills[boss] = 1
        opts.append((xp / time, 1.0, {m: n / time for m, n in kills.items()}))
    return sorted(opts, key=lambda o: o[:2], reverse=True)


def xp_rate(data: GameData, class_id: str, level: int, region_id: str = "haelion") -> float:
    rate, left = 0.0, 1.0
    for per_s, share, _ in _options(data, class_id, level, region_id):
        take = min(share, left)
        rate += per_s * take
        left -= take
        if left <= 0:
            break
    return rate


def simulate(data: GameData, class_id: str, target: int = 20, region_id: str = "haelion",
             limit_h: float = 400.0) -> dict[int, float]:
    """Level -> cumulative hours at which it is first reached (level 1 = 0)."""
    quests = sorted(((qid, q) for qid, q in data.quests.items() if data.npcs[q["giver"]]["region"] == region_id),
                    key=lambda kv: kv[1]["min_level"])  # only the quests of this region's NPCs (the island has none yet)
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
            t += QUEST_OVERHEAD_S + sum(_waypoint_walk_s(data, region_id, data.npcs[n]["pos"])
                                        for n in {q["giver"], q.get("turn_in", q["giver"])})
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


def pacing_table(data: GameData, target: int = 20, region_id: str = "haelion") -> dict[int, dict[str, float]]:
    per_class = {c: simulate(data, c, target, region_id) for c in data.classes}
    return {lv: {c: per_class[c].get(lv, float("inf")) for c in per_class} for lv in range(1, target + 1)}


def ttk_table(data: GameData) -> list[tuple[str, int, str, dict[str, float], dict[str, float]]]:
    rows = []
    for mid, m in data.mobs.items():
        lv = m["level"]
        rows.append((mid, lv, m["rank"], {c: ttk(data, c, lv, mid) for c in data.classes},
                     {c: hp_lost_pct(data, c, lv, mid) for c in data.classes}))
    return sorted(rows, key=lambda r: r[1])


def veteran_hits(data: GameData, class_id: str, level: int, mob_id: str) -> float:
    """Hits to kill the camp elite ("veteran", camps.json `elite.hp_mult`) made of a normal mob."""
    m = data.mobs[mob_id]
    return m["hp"] * data.camps["elite"]["hp_mult"] / avg_hit(data, class_id, level, m["defense"])


def hits_table(data: GameData) -> dict[str, dict[str, tuple[float, float]]]:
    """Rank (normal | veteran | elite) -> class -> (min, max) hits to kill over the fightable mobs at their own level."""
    out: dict[str, dict[str, tuple[float, float]]] = {}
    for mid, m in data.mobs.items():
        if m.get("wildlife") == "flee" or m["rank"] == "boss":
            continue
        ranks = {"normal": hits_to_kill} if m["rank"] == "normal" else {"elite": hits_to_kill}
        if m["rank"] == "normal" and "wildlife" not in m:
            ranks["veteran"] = veteran_hits
        for rank, fn in ranks.items():
            for c in data.classes:
                lo, hi = out.setdefault(rank, {}).get(c, (math.inf, 0.0))
                v = fn(data, c, m["level"], mid)
                out[rank][c] = (min(lo, v), max(hi, v))
    return out


def main(argv: list[str]) -> None:
    flags = dict(a[2:].split("=", 1) for a in argv[1:] if a.startswith("--") and "=" in a)  # --region=<id> --target=<level>
    paths = [a for a in argv[1:] if not a.startswith("--")]
    data = load_game_data(paths[0] if paths else DATA_DIR)
    table = pacing_table(data, int(flags.get("target", 20)), flags.get("region", "haelion"))
    classes = list(data.classes)
    print("level  " + "  ".join(f"{c:>8}" for c in classes) + "      mean  (cumulative hours)")
    for lv, row in table.items():
        vals = list(row.values())
        print(f"{lv:>5}  " + "  ".join(f"{v:8.2f}" for v in vals) + f"  {sum(vals) / len(vals):8.2f}")
    print("\nHits to kill (min-max over the mobs at their own level; veteran = camp elite)")
    for rank, per_class in hits_table(data).items():
        print(f"{rank:<8}" + "".join(f"{c:>8} {lo:4.1f}-{hi:4.1f}" for c, (lo, hi) in per_class.items()))
    print("\nTTK seconds at the mob's own level (assumes gear and uptime from the module docstring)")
    print(f"{'mob':<18}{'lvl':>4} {'rank':<7}" + "".join(f"{c:>9}" for c in classes) + "   hp lost % per kill")
    for mid, lvl, rank, row, lost in ttk_table(data):
        print(f"{mid:<18}{lvl:>4} {rank:<7}" + "".join(f"{v:9.1f}" for v in row.values())
              + "   " + " ".join(f"{v:5.0f}" for v in lost.values()))


if __name__ == "__main__":
    main(sys.argv)
