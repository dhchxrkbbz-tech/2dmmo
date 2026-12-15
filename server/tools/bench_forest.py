"""In-process load test on forest_isle: N bots wander the road / trail network from site to site (decks included) and fight the
camps they pass. Reports the per-tick cost of the real Realm.tick against the 50 ms budget (20 Hz).

    python server/tools/bench_forest.py [--bots 30] [--ticks 1200] [--profile] [--json]
"""
import argparse
import cProfile
import gc
import json
import math
import pstats
import random
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import walk_bot  # noqa: E402
from bench_brawl import CLASSES, CountingSession  # noqa: E402
from haelion_server.data import load_game_data  # noqa: E402
from haelion_server.world.realm import Realm  # noqa: E402

WARMUP_TICKS = 40
FIGHT_M = 9.0


def run(bots: int, ticks: int, seed: int = 1, profile: bool = False, at_camps: bool = False) -> dict:
    rng = random.Random(seed)
    data = load_game_data(walk_bot.DATA_DIR)
    realm = Realm(data, rng=random.Random(seed), living_world=True)
    gc.collect()
    gc.freeze()
    world = realm.worlds["forest_isle"]
    feat = walk_bot.features()
    spawn = world.region.spawn
    nodes, adj, s0 = walk_bot.graph(feat, spawn)
    goals = list(walk_bot.sites(feat).values())
    totals, counts = Counter(), Counter()
    ps, plans = [], []
    for i in range(bots):
        k = rng.randrange(len(nodes))
        x, z = nodes[k]
        if at_camps:  # worst case: the bots stand in the camps, so every camp wakes at once
            x, z = goals[i % len(goals)]
        char = {"id": i + 1, "name": f"B{i + 1}", "class": CLASSES[i % 3], "level": 10, "entered": True, "region": "forest_isle",
                "pos_x": x, "pos_z": z, "yaw": 0.0, "hp": 1}
        p, _ = realm.enter(CountingSession(totals, counts), char)
        p.hp = p.hp_max = 10 ** 6
        p.refresh_sig()
        ps.append(p)
        plans.append({"path": [], "i": 0, "seq": 0, "node": k})
    costs, prof = [], cProfile.Profile() if profile else None
    for t in range(1, ticks + WARMUP_TICKS + 1):
        alive = [m for m in world.mobs if m.state != "dead"]
        for p, pl in zip(ps, plans):
            pl["seq"] += 1
            p.window_count = 0
            foe = None
            if alive:
                near = [m for m in alive if abs(m.x - p.x) < FIGHT_M and abs(m.z - p.z) < FIGHT_M]
                foe = min(near, key=lambda m: (m.x - p.x) ** 2 + (m.z - p.z) ** 2, default=None)
            if foe is not None:
                dx, dz = foe.x - p.x, foe.z - p.z
                d = math.hypot(dx, dz) or 1.0
                act = rng.choice(("ab1", "ab2", "ab3")) if rng.random() < 0.15 else None
                world.queue_input(p, pl["seq"], (dx / d, dz / d) if d > 2.0 else (0.0, 0.0), math.atan2(dx, dz), act, select=foe.id)
                continue
            if pl["i"] >= len(pl["path"]) - 1:
                a = min(range(len(nodes)), key=lambda j: math.dist((p.x, p.z), nodes[j]))
                pl["path"], pl["i"] = walk_bot.route(nodes, adj, a, rng.choice(goals)), 0
            while pl["i"] < len(pl["path"]) - 1 and math.dist((p.x, p.z), pl["path"][pl["i"]]) < walk_bot.LOOKAHEAD_M:
                pl["i"] += 1
            tx, tz = pl["path"][pl["i"]]
            dx, dz = tx - p.x, tz - p.z
            d = math.hypot(dx, dz) or 1.0
            world.queue_input(p, pl["seq"], (dx / d, dz / d), math.atan2(dx, dz), select=None)
        started = time.perf_counter()
        if prof is not None and t > WARMUP_TICKS:
            prof.enable()
        realm.tick(t)
        if prof is not None and t > WARMUP_TICKS:
            prof.disable()
        if t > WARMUP_TICKS:
            costs.append(time.perf_counter() - started)
    ms = sorted(c * 1000 for c in costs)
    out = {"bots": bots, "ticks": ticks, "mobs": len(world.mobs), "entities": len(world.entities),
           "tick_mean_ms": statistics.fmean(ms), "tick_p95_ms": ms[int(len(ms) * 0.95) - 1], "tick_max_ms": ms[-1],
           "camps_active": len(world.camps.active), "budget_ms": 1000 / realm.tick_rate, "on_deck": sum(1 for p in ps if p.deck is not None)}
    return out | ({"profile": prof} if prof is not None else {})


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bots", type=int, default=30)
    ap.add_argument("--ticks", type=int, default=1200)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--profile", action="store_true")
    ap.add_argument("--at-camps", action="store_true", help="start the bots at the camps so all of them wake")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    res = run(a.bots, a.ticks, a.seed, a.profile, a.at_camps)
    prof = res.pop("profile", None)
    res.pop("falls", None)
    print(json.dumps(res, indent=None if a.json else 2))
    if prof is not None:
        st = pstats.Stats(prof, stream=sys.stdout).strip_dirs().sort_stats("tottime")
        print("\ntop 15 by own time")
        st.print_stats(15)
        print("top 15 by cumulative time")
        st.sort_stats("cumulative").print_stats(20)


if __name__ == "__main__":
    main()
