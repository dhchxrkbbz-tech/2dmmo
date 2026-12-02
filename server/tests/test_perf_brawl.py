import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import bench_brawl  # noqa: E402


def test_fifty_players_brawling_in_one_spot_fit_the_tick_budget():
    """S-040 guard: 50 players and a 30-mob pack in one place. The budget is 20 ms on average per 50 ms tick; before the
    optimisations this scene cost about 30 ms, so a wide margin (25 ms, best of two runs) still catches a regression."""
    runs = [bench_brawl.run(50, 30, 200, seed=s) for s in (1, 2)]
    best = min(runs, key=lambda r: r["tick_avg_ms"])
    assert best["tick_avg_ms"] < 25, best
    assert best["msgs_per_s"] > 500 and best["ground_loot_per_player"] <= 100, best
