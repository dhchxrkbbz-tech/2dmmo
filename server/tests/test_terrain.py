"""W-003: terrain rules on the sample map (slope, water, rotated collision, bushes) and body blocking (D-44)."""
import dataclasses
import json
import math
import random
import time
from pathlib import Path

import pytest

from conftest import DATA, WILD
from haelion_server.world.region import Region
from haelion_server.world.terrain import Terrain, TerrainError, _deck, decode_png
from haelion_server.world.world import World
from test_world import join

STEP = 5.0 / 20
SAMPLE_DIR = Path(__file__).resolve().parents[2] / "shared" / "world" / "sample"
FEATURES = json.loads((SAMPLE_DIR / "features.json").read_text())
TERRAIN = DATA.terrains["sample"]
WX, WZ = WILD  # open ground inside the world edge


@pytest.fixture
def sample():
    return World(DATA, "sample")


def go(world, p, target, ticks):
    """Walk toward target for `ticks` ticks (feeds the input queue directly: no wall-clock flood limit)."""
    for _ in range(ticks):
        dx, dz = target[0] - p.x, target[1] - p.z
        n = math.hypot(dx, dz)
        p.inputs.append((world.tick_no + 1, (dx / n, dz / n) if n > 0.1 else (0.0, 0.0), 0.0, None, None, False, False, None, None))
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
    assert reg["terrain"] == "sample" and reg["dev"]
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
        p.inputs.append((sample.tick_no + 1, (0.0, 0.0), 0.0, act, (65.0, 100.0), False, False, None, None))
        sample.tick(sample.tick_no + 1)
        assert p.state == "swim" and p.next_attack == 0 and p.dodge is None and not p.cd and p.root_until == 0
    x0 = p.x
    go(sample, p, (64.0, 100.0), 1)
    assert p.x - x0 == pytest.approx(STEP * 0.7, rel=0.05)
    go(sample, p, (64.0, 100.0), 40)
    assert p.state in ("move", "idle") and TERRAIN.depth(p.x, p.z) <= 1.2
    p.inputs.append((sample.tick_no + 1, (0.0, 0.0), 0.0, "attack", (66.0, 100.0), False, False, None, None))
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
    terrain = type("T", (), {"objects": [obj], "walk_bounds": None,
                             "rules": dataclasses.replace(TERRAIN.rules, edge_margin=0.0)})()
    reg = Region.from_data({**DATA.regions["sample"], "obstacles": []}, terrain)
    c = math.cos(obj["yaw"])
    # the long axis runs along (1, -1)/sqrt2 and reaches 3 m, across it the box reaches 0.5 m
    free = (10 + 2 * c + 0.95 * c, 10 - 2 * c + 0.95 * c)
    assert reg.resolve(*free, 0.4) == pytest.approx(free)
    x, z = reg.resolve(10 + 0.3 * c, 10 + 0.3 * c, 0.4)
    assert math.hypot(x - 10, z - 10) == pytest.approx(0.9, abs=1e-6) and x == pytest.approx(z)
    assert reg.blocked(10 + 3.2 * c, 10 - 3.2 * c, 0.4) and not reg.blocked(10 + 3.5 * c, 10 - 3.5 * c, 0.4)


def test_bush_slows_but_does_not_block(sample):
    bush = next(o for o in TERRAIN.objects if o["kind"] == "bush" and sample.region.walk.contains(o["pos"][0] + 6, o["pos"][1])
                and sample.region.speed_mult(o["pos"][0] + 3, o["pos"][1]) == 1.0 and sample.region.terrain.slope_deg(*o["pos"]) < 20)
    bx, bz = bush["pos"]
    assert sample.region.speed_mult(bx, bz) == pytest.approx(0.6) and not sample.region.blocked(bx, bz, 0.4)
    assert sample.region.speed_mult(bx + 3, bz) == 1.0
    _, p, _ = join(sample, pos=(bx, bz))
    go(sample, p, (bx + 5, bz), 1)
    assert math.hypot(p.x - bx, p.z - bz) == pytest.approx(STEP * 0.6, abs=1e-6)


def test_two_players_do_not_overlap(world):
    _, a, _ = join(world, 1, pos=(WX, WZ))
    _, b, _ = join(world, 2, pos=(WX + 1.2, WZ))
    go(world, a, (WX + 5, WZ), 15)
    assert math.hypot(a.x - b.x, a.z - b.z) >= a.body + b.body - 1e-6 and a.x < b.x
    assert b.x > WX + 1.2  # the one walked into is pushed along


def test_players_spawned_on_one_spot_spread_out(world):
    ps = [join(world, i, pos=(WX, WZ))[1] for i in range(1, 6)]
    for _ in range(30):
        world.tick(world.tick_no + 1)
    assert min(math.hypot(a.x - b.x, a.z - b.z) for i, a in enumerate(ps) for b in ps[i + 1:]) >= 0.75


def test_player_and_mob_do_not_overlap_and_a_boss_does_not_budge(world):
    _, p, _ = join(world, 1, pos=(WX, WZ))
    m = world.mobs[0]
    stand(world, m, WX + 1.5, WZ)
    m.stun_until = 10 ** 6
    go(world, p, (WX + 5, WZ), 15)
    assert math.hypot(p.x - m.x, p.z - m.z) >= p.body + m.body - 1e-6 and m.x > WX + 1.5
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
            p.inputs.append((sample.tick_no + 1, moves[p.id], 0.0, None, None, False, False, None, None))
        sample.tick(sample.tick_no + 1)
    ms = (time.perf_counter() - t0) / 60 * 1000
    with capsys.disabled():
        print(f"\n50 players + 7 mobs on the sample map: {ms:.2f} ms/tick")
    assert ms < 50


HAELION_DIR = SAMPLE_DIR.parent / "haelion"


def test_binary_companions_equal_the_png_decode():
    for folder in (SAMPLE_DIR, HAELION_DIR):
        t = Terrain.load(folder, TERRAIN.rules)
        meta = json.loads((folder / "meta.json").read_text())
        h_png = decode_png((folder / "height.png").read_bytes())[3]
        w_png = decode_png((folder / "water.png").read_bytes())[3]
        s_png = decode_png((folder / "slope.png").read_bytes())[3]
        assert t._height == h_png and t._water == w_png and t._slope == s_png
        n = t.w // 2
        assert t.height((n + 0.5) * t.res, (n + 0.5) * t.res) == pytest.approx(
            meta["height_min"] + h_png[n * t.w + n] / 65535 * t.h_span)


def test_png_fallback_and_hash_check(tmp_path):
    for f in SAMPLE_DIR.iterdir():
        if f.suffix in (".png", ".json", ".r16", ".r8") and f.name not in ("splat.png", "splat2.png"):
            (tmp_path / f.name).write_bytes(f.read_bytes())
    base = Terrain.load(tmp_path, TERRAIN.rules)
    raw = (tmp_path / "height.r16").read_bytes()
    (tmp_path / "height.r16").write_bytes(raw[:-2] + bytes([raw[-2] ^ 1, raw[-1]]))
    with pytest.raises(TerrainError, match="sha256"):
        Terrain.load(tmp_path, TERRAIN.rules)
    (tmp_path / "height.r16").write_bytes(raw[:-2])
    with pytest.raises(TerrainError, match="bytes"):
        Terrain.load(tmp_path, TERRAIN.rules)
    for n in ("height.r16", "water.r16", "slope.r8"):
        (tmp_path / n).unlink()
    assert Terrain.load(tmp_path, TERRAIN.rules)._height == base._height


@pytest.fixture(scope="module")
def haelion():
    return DATA.terrains["haelion"]


def test_haelion_loads_fast_and_compact(haelion):
    t0 = time.perf_counter()
    t = Terrain.load(HAELION_DIR, haelion.rules)
    assert time.perf_counter() - t0 < 1.0
    assert (t.w, t.h, t._height.itemsize, t._slope.itemsize) == (1536, 1536, 2, 1) and len(t._height) == 1536 * 1536
    assert all(o["collision"] for o in t.objects)


def test_haelion_bridge_deck_uses_a_b_width(haelion):
    for b in json.loads((HAELION_DIR / "water.json").read_text())["bridges"]:
        (ax, az), (bx, bz) = b["a"], b["b"]
        n = math.hypot(bx - ax, bz - az)
        nx, nz = -(bz - az) / n, (bx - ax) / n
        mx, mz = (ax + bx) / 2, (az + bz) / 2
        assert haelion.depth(mx, mz) == 0.0
        assert haelion.depth(mx + nx * (b["width"] / 2 - 0.2), mz + nz * (b["width"] / 2 - 0.2)) == 0.0
        assert haelion.depth(mx + nx * (b["width"] / 2 + 1.5), mz + nz * (b["width"] / 2 + 1.5)) >= 0.0


def test_deck_rectangle_follows_an_oblique_a_b_segment():
    t = type("T", (), {"depth": Terrain.depth, "_decks": [_deck({"a": [0, 0], "b": [10, 10], "width": 4})],
                       "_bilinear": lambda self, arr, x, z: 65535, "_water": None, "w_max": 3.0})()
    assert t.depth(5, 5) == 0.0 and t.depth(5.9, 4.1) == 0.0 and t.depth(0.2, 0.2) == 0.0
    assert t.depth(6.6, 3.4) == 3.0 and t.depth(11.5, 11.5) == 3.0  # 2.26 m off the axis / past the b end


def test_haelion_collision_queries_stay_local(haelion):
    reg = Region.from_data({**DATA.regions["haelion"], "obstacles": []}, haelion)
    cells = reg.colliders._solid
    assert len(haelion.objects) > 20000 and cells and max(len(v) for v in cells.values()) < 60
    t0 = time.perf_counter()
    hits = sum(len(reg.colliders.near(x, z)) for x in range(0, 1536, 8) for z in range(0, 1536, 8))
    assert hits < 120000 and time.perf_counter() - t0 < 0.5
    assert Region.from_data({**DATA.regions["haelion"], "obstacles": []}, haelion).colliders is reg.colliders  # built once


def test_haelion_spawn_is_free_and_dry():
    w = World(DATA, "haelion")
    assert not w.region.dev and w.region.terrain is DATA.terrains["haelion"]
    x, z = w.region.spawn  # the player_spawn POI of features.json
    assert (x, z) == (748.0, 1327.0) and not w.region.blocked(x, z, 0.4) and not w.region.swim_at(x, z)


def test_perf_fifty_players_spread_over_haelion(capsys):
    world = World(DATA, "haelion")
    rng = random.Random(11)
    ps = []
    while len(ps) < 50:
        x, z = rng.uniform(20, 1500), rng.uniform(20, 1500)
        if not world.region.blocked(x, z, 0.4) and not world.region.swim_at(x, z):
            ps.append(join(world, len(ps) + 1, pos=(x, z))[1])
    moves = {p.id: (rng.uniform(-1, 1), rng.uniform(-1, 1)) for p in ps}
    t0 = time.perf_counter()
    for t in range(60):
        for p in ps:
            if t % 20 == 0:
                moves[p.id] = (rng.uniform(-1, 1), rng.uniform(-1, 1))
            p.inputs.append((world.tick_no + 1, moves[p.id], 0.0, None, None, False, False, None, None))
        world.tick(world.tick_no + 1)
    ms = (time.perf_counter() - t0) / 60 * 1000
    with capsys.disabled():
        print(f"\n50 players spread over haelion: {ms:.2f} ms/tick")
    assert ms < 50
