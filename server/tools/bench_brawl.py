"""In-process worst-case benchmark (S-040): many players in one region at one spot, fighting a dense mob pack.

    python server/tools/bench_brawl.py [--players 50] [--mobs 30] [--ticks 600] [--profile] [--json]

All players stand within 6 m of each other in Greenvale and attack / use abilities / dodge against the pack, a few of
them chat on `say`; the pack is topped up to --mobs living mobs every second. The fake sessions encode every outgoing
message with the real JsonCodec (as Session.send_nowait does), so the tick cost includes snapshot building, delta
diffing and JSON encoding; only the websocket send and the input decoding are left out (see bench_live.py).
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

from haelion_server.data import load_game_data
from haelion_server.net.codec import JsonCodec
from haelion_server.world import social
from haelion_server.world.realm import Realm

DATA_DIR = Path(__file__).resolve().parents[2] / "shared" / "data"
CLASSES = ("warrior", "ranger", "cleric")
PACK = ("forest_wolf", "cultist_acolyte", "bandit_cutthroat", "dire_wolf")
SPOT = (700.0, 900.0)  # Greenvale crossroads
WARMUP_TICKS = 40


class CountingSession:
    """Stands in for net.session.Session: encodes like the real one and counts what would go on the wire."""

    codec = JsonCodec()

    def __init__(self, totals: Counter, counts: Counter) -> None:
        self.player = None
        self.account_id = None
        self.totals, self.counts = totals, counts

    def send_nowait(self, t: str, d: dict, rid=None) -> None:
        raw = self.codec.encode(t, d, rid)
        self.totals[t] += len(raw)
        self.counts[t] += 1


def build(players: int, mobs: int, seed: int):
    data = load_game_data(DATA_DIR)
    realm = Realm(data, rng=random.Random(seed))
    gc.collect()
    gc.freeze()  # like __main__ does after startup
    world = realm.worlds["haelion"]
    cx, cz = SPOT
    totals: Counter = Counter()
    counts: Counter = Counter()
    ps = []
    for i in range(players):
        ang = i / players * math.tau
        char = {"id": i + 1, "name": f"P{i + 1}", "class": CLASSES[i % 3], "level": 20, "entered": True,
                "region": "haelion", "pos_x": cx + 4 * math.cos(ang), "pos_z": cz + 4 * math.sin(ang), "yaw": 0.0,
                "hp": 1}
        p, _ = realm.enter(CountingSession(totals, counts), char)
        p.hp = p.hp_max = 10**6  # nobody dies: the worst case is everybody fighting all the time
        p.refresh_sig()
        ps.append(p)
    assert len(world.players) == players
    return data, realm, world, ps, (cx, cz), totals, counts


def top_up(world, centre, want: int, rng: random.Random) -> None:
    for m in [m for m in world.mobs if m.state == "dead" and m.spawn.get("brawl")]:
        world.remove_mob(m)
    alive = sum(1 for m in world.mobs if m.spawn.get("brawl"))
    for i in range(max(0, want - alive)):
        world.spawn_mob({"mob": PACK[rng.randrange(len(PACK))], "pos": centre, "radius": 6, "brawl": True})


def drive(world, ps, rng: random.Random, seq: int) -> None:
    """One input per player: step toward the nearest living mob, use a random ability now and then."""
    alive = [m for m in world.mobs if m.state != "dead"]
    for p in ps:
        foe = min(alive, key=lambda m: (m.x - p.x) ** 2 + (m.z - p.z) ** 2, default=None)
        move, act, target = (0.0, 0.0), None, None
        if foe is not None:
            dx, dz = foe.x - p.x, foe.z - p.z
            d = math.hypot(dx, dz) or 1.0
            move = (dx / d, dz / d) if d > 2.0 else (0.0, 0.0)
            if rng.random() < 0.15:
                act = rng.choice(("attack", "attack", "attack", "ab1", "ab2", "dodge"))
                target = (foe.x, foe.z)
        world.queue_input(p, seq, move, math.atan2(move[0], move[1]), act, target)


def run(players: int, mobs: int, ticks: int, seed: int = 1, profile: bool = False) -> dict:
    rng = random.Random(seed)
    data, realm, world, ps, centre, totals, counts = build(players, mobs, seed)
    top_up(world, centre, mobs, rng)
    costs: list[float] = []
    prof = cProfile.Profile() if profile else None
    for t in range(1, ticks + WARMUP_TICKS + 1):
        if t % 20 == 1:
            top_up(world, centre, mobs, rng)
        drive(world, ps, rng, t)
        if t % 120 == 0:
            for p in rng.sample(ps, 3):
                social.chat(realm, p, "say", "for glory!")
        if t == WARMUP_TICKS + 1:
            totals.clear()
            counts.clear()
        started = time.perf_counter()
        if prof is not None and t > WARMUP_TICKS:
            prof.enable()
        realm.tick(t)
        if prof is not None and t > WARMUP_TICKS:
            prof.disable()
        if t > WARMUP_TICKS:
            costs.append(time.perf_counter() - started)
    seconds = ticks / realm.tick_rate
    ms = sorted(c * 1000 for c in costs)
    out = {
        "players": players, "ticks": ticks, "pack_mobs": sum(1 for m in world.mobs if m.spawn.get("brawl")),
        "entities_in_world": len(world.entities), "ground_loot_per_player": statistics.fmean(len(p.loot) for p in ps),
        "tick_avg_ms": statistics.fmean(ms), "tick_p95_ms": ms[int(len(ms) * 0.95) - 1], "tick_max_ms": ms[-1],
        "msgs_per_s": sum(counts.values()) / seconds, "bytes_per_s": sum(totals.values()) / seconds,
        "bytes_per_client_per_s": sum(totals.values()) / seconds / players,
        "bytes_by_type": {t: round(b / seconds / players) for t, b in totals.most_common(5)},
    }
    return out | ({"profile": prof} if prof is not None else {})


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--players", type=int, default=50)
    ap.add_argument("--mobs", type=int, default=30)
    ap.add_argument("--ticks", type=int, default=600)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--profile", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    res = run(args.players, args.mobs, args.ticks, args.seed, args.profile)
    prof = res.pop("profile", None)
    print(json.dumps(res, indent=None if args.json else 2))
    if prof is not None:
        stats = pstats.Stats(prof, stream=sys.stdout).strip_dirs().sort_stats("tottime")
        print("\ntop 10 by own time")
        stats.print_stats(10)
        print("top 10 by cumulative time")
        stats.sort_stats("cumulative").print_stats(14)


if __name__ == "__main__":
    main()
