"""W-003: terrain rules on the sample map (slope, water, rotated collision, bushes) and body blocking (D-44)."""
import json
import math
import random
import time
from pathlib import Path

import pytest

from conftest import DATA
from haelion_server.world.region import Region
from haelion_server.world.terrain import decode_png
from haelion_server.world.world import World
from test_world import join

STEP = 5.0 / 20
SAMPLE_DIR = Path(__file__).resolve().parents[2] / "shared" / "world" / "sample"
FEATURES = json.loads((SAMPLE_DIR / "features.json").read_text())
TERRAIN = DATA.terrains["sample"]


@pytest.fixture
def sample():
    return World(DATA, "sample")


def go(world, p, target, ticks):
    """Walk toward target for `ticks` ticks (feeds the input queue directly: no wall-clock flood limit)."""
    for _ in range(ticks):
        dx, dz = target[0] - p.x, target[1] - p.z
        n = math.hypot(dx, dz)
        p.inputs.append((world.tick_no + 1, (dx / n, dz / n) if n > 0.1 else (0.0, 0.0), 0.0, None, None, False))
        world.tick(world.tick_no + 1)


def stand(world, p, x, z):
    p.x, p.z = x, z
    world.grid.update(p.id, x, z)
    p.refresh_sig()


def local(obj, shape, x, z):
    """(lx, lz) of a world point in the local axes of a box of `obj`, relative to the box centre."""
    c, s = math.cos(obj["yaw"]), math.sin(obj["yaw"])
    ox, oz = shape["offset"]
    dx, dz = x - obj["pos"][0], z - obj["pos"][1]
    return dx * c - dz * s - ox, dx * s + dz * c - oz


def test_sample_region_loads_and_is_dev_only():
    reg = DATA.regions["sample"]
    assert reg["terrain"] == "sample" and reg["dev"] and not reg["city"]
    assert all(ex.get("to_region") != "sample" for r in DATA.regions.values() for ex in r.get("exits", ()))
    w = World(DATA, "sample")
    assert len(w.mobs) == 7 and all(not w.region.blocked(m.x, m.z, 0.5) and not w.region.swim_at(m.x, m.z) for m in w.mobs)
    assert not w.region.blocked(*w.region.spawn, 0.4) and w.region.terrain is TERRAIN


def test_png_decoder_matches_the_generator_metadata():
    meta = json.loads((SAMPLE_DIR / "meta.json").read_text())
    w, h, depth, samples = decode_png((SAMPLE_DIR / "height.png").read_bytes())
    assert (w, h, depth, len(samples)) == (400, 400, 16, 160000) and max(samples) == 65535 and min(samples) == 0
    assert TERRAIN.height(0.25, 0.25) == pytest.approx(meta["height_min"] + samples[0] / 65535 * (meta["height_max"] - meta["height_min"]))


def test_cliff_is_not_climbable(sample):
    _, p, _ = join(sample, pos=(104.4, 82.0))
    start_h, prev = TERRAIN.height(p.x, p.z), (p.x, p.z)
    for _ in range(80):
        go(sample, p, (113.8, 78.6), 1)
        step = math.hypot(p.x - prev[0], p.z - prev[1])
        if step > 1e-9:
            assert math.degrees(math.atan2(abs(TERRAIN.height(p.x, p.z) - TERRAIN.height(*prev)), step)) <= 40.0 + 1e-6
        prev = (p.x, p.z)
    assert math.hypot(p.x - 104.4, p.z - 82.0) > 2 and TERRAIN.height(p.x, p.z) - start_h < 4.0


def test_the_serpentine_road_is_walkable_from_plaza_to_hilltop(sample):
    road = FEATURES["roads"][0]["samples"]
    _, p, _ = join(sample, pos=tuple(road[0][:2]))
    states = set()
    for tgt in road[6::6]:
        for _ in range(40):
            go(sample, p, tgt, 1)
            states.add(p.state)
            if math.hypot(tgt[0] - p.x, tgt[1] - p.z) < 1.0:
                break
        else:
            pytest.fail(f"stuck at {p.x:.1f},{p.z:.1f} on the way to {tgt}")
    assert math.hypot(p.x - 150, p.z - 45) < 3 and TERRAIN.height(p.x, p.z) > 35
    assert states == {"move"}  # the bridge deck keeps the walker out of the river


def test_ford_wades_at_reduced_speed(sample):
    ford = FEATURES["roads"][1]["samples"]
    _, p, _ = join(sample, pos=tuple(ford[158][:2]))
    assert TERRAIN.depth(p.x, p.z) == pytest.approx(0.4, abs=0.05)
    x0, z0 = p.x, p.z
    go(sample, p, tuple(ford[169][:2]), 5)
    assert math.hypot(p.x - x0, p.z - z0) == pytest.approx(5 * STEP * 0.6, rel=0.02) and p.state == "move"
    stand(sample, p, 120, 50)
    x0 = p.x
    go(sample, p, (150, 50), 4)
    assert abs(p.x - x0) == pytest.approx(4 * STEP, rel=0.02)


def test_deep_water_swims_and_blocks_actions(sample):
    _, p, _ = join(sample, pos=(60.0, 100.0))
    assert TERRAIN.depth(p.x, p.z) > 1.2
    go(sample, p, (60.0, 100.0), 1)
    assert p.state == "swim"
    for act in ("attack", "ab1", "dodge"):
        p.inputs.append((sample.tick_no + 1, (0.0, 0.0), 0.0, act, (65.0, 100.0), False))
        sample.tick(sample.tick_no + 1)
        assert p.state == "swim" and p.next_attack == 0 and p.dodge is None and not p.cd and p.root_until == 0
    x0 = p.x
    go(sample, p, (64.0, 100.0), 1)
    assert p.x - x0 == pytest.approx(STEP * 0.7, rel=0.05)
    go(sample, p, (64.0, 100.0), 40)
    assert p.state in ("move", "idle") and TERRAIN.depth(p.x, p.z) <= 1.2
    p.inputs.append((sample.tick_no + 1, (0.0, 0.0), 0.0, "attack", (66.0, 100.0), False))
    sample.tick(sample.tick_no + 1)
    assert p.state == "attack"


def test_mobs_do_not_enter_deep_water(sample):
    m = sample.mobs[0]
    stand(sample, m, 64.0, 100.0)
    for _ in range(40):
        m.x, m.z = sample.region.move(m.x, m.z, m.x - STEP, m.z, m.radius, False)
    assert not sample.region.swim_at(m.x, m.z) and m.x > 61


def test_rotated_box_collision_bridge_railing(sample):
    bridge = next(o for o in TERRAIN.objects if o.get("bridge"))
    rail = bridge["collision"][0]
    off = rail["offset"][1]  # local z of the railing; the deck lies at larger local z
    c, s = math.cos(bridge["yaw"]), math.sin(bridge["yaw"])

    def at(lz):
        return bridge["pos"][0] + lz * s, bridge["pos"][1] + lz * c

    _, p, _ = join(sample, pos=at(off + 1.5))
    go(sample, p, at(off - 3), 30)
    lx, lz = local(bridge, rail, p.x, p.z)
    assert lz == pytest.approx(0.15 + 0.4, abs=0.03) and abs(lx) < 7  # stopped against the railing's inner face
    stand(sample, p, *at(off - 1.5))  # in the river, outside the railing
    go(sample, p, at(off + 3), 30)
    assert local(bridge, rail, p.x, p.z)[1] == pytest.approx(-(0.15 + 0.4), abs=0.03)


def test_rotated_box_push_out_at_any_yaw():
    obj = {"pos": [10.0, 10.0], "yaw": math.pi / 4,
           "collision": {"shape": "box", "size": [6.0, 1.0], "offset": [0, 0], "solid": True}}
    terrain = type("T", (), {"objects": [obj]})()
    reg = Region.from_data({**DATA.regions["sample"], "obstacles": []}, terrain)
    c = math.cos(obj["yaw"])
    # the long axis runs along (1, -1)/sqrt2 and reaches 3 m, across it the box reaches 0.5 m
    free = (10 + 2 * c + 0.95 * c, 10 - 2 * c + 0.95 * c)
    assert reg.resolve(*free, 0.4) == pytest.approx(free)
    x, z = reg.resolve(10 + 0.3 * c, 10 + 0.3 * c, 0.4)
    assert math.hypot(x - 10, z - 10) == pytest.approx(0.9, abs=1e-6) and x == pytest.approx(z)
    assert reg.blocked(10 + 3.2 * c, 10 - 3.2 * c, 0.4) and not reg.blocked(10 + 3.5 * c, 10 - 3.5 * c, 0.4)


def test_bush_slows_but_does_not_block(sample):
    bush = next(o for o in TERRAIN.objects if o["kind"] == "bush" and o["pos"][0] > 125 and o["pos"][1] > 185)
    bx, bz = bush["pos"]
    assert sample.region.speed_mult(bx, bz) == pytest.approx(0.6) and not sample.region.blocked(bx, bz, 0.4)
    assert sample.region.speed_mult(bx + 3, bz) == 1.0
    _, p, _ = join(sample, pos=(bx, bz))
    go(sample, p, (bx + 5, bz), 1)
    assert math.hypot(p.x - bx, p.z - bz) == pytest.approx(STEP * 0.6, abs=1e-6)


def test_two_players_do_not_overlap(world):
    _, a, _ = join(world, 1, pos=(0, 60))
    _, b, _ = join(world, 2, pos=(1.2, 60))
    go(world, a, (5, 60), 15)
    assert math.hypot(a.x - b.x, a.z - b.z) >= a.body + b.body - 1e-6 and a.x < b.x
    assert b.x > 1.2  # the one walked into is pushed along


def test_players_spawned_on_one_spot_spread_out(world):
    ps = [join(world, i, pos=(0, 60))[1] for i in range(1, 6)]
    for _ in range(30):
        world.tick(world.tick_no + 1)
    assert min(math.hypot(a.x - b.x, a.z - b.z) for i, a in enumerate(ps) for b in ps[i + 1:]) >= 0.75


def test_player_and_mob_do_not_overlap_and_a_boss_does_not_budge(world):
    _, p, _ = join(world, 1, pos=(0, 60))
    m = world.mobs[0]
    stand(world, m, 1.5, 60)
    m.stun_until = 10 ** 6
    go(world, p, (5, 60), 15)
    assert math.hypot(p.x - m.x, p.z - m.z) >= p.body + m.body - 1e-6 and m.x > 1.5
    m.boss = True
    stand(world, m, p.x + 0.5, p.z)
    mx = m.x
    world.tick(world.tick_no + 1)
    assert m.x == mx and math.hypot(p.x - m.x, p.z - m.z) >= p.body + m.body - 1e-6


def test_perf_fifty_players_on_the_sample(sample, capsys):
    rng = random.Random(7)
    ps = [join(sample, i, pos=(52 + rng.uniform(-8, 8), 139 + rng.uniform(-8, 8)))[1] for i in range(1, 51)]
    moves = {p.id: (rng.uniform(-1, 1), rng.uniform(-1, 1)) for p in ps}
    t0 = time.perf_counter()
    for t in range(60):
        for p in ps:
            if t % 20 == 0:
                moves[p.id] = (rng.uniform(-1, 1), rng.uniform(-1, 1))
            p.inputs.append((sample.tick_no + 1, moves[p.id], 0.0, None, None, False))
        sample.tick(sample.tick_no + 1)
    ms = (time.perf_counter() - t0) / 60 * 1000
    with capsys.disabled():
        print(f"\n50 players + 7 mobs on the sample map: {ms:.2f} ms/tick")
    assert ms < 50
