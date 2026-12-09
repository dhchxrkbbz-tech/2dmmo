"""Playtest 2026-12-09 server fixes: sprint + stamina, uniform action root, per-class dodge, walkability (steep slope
raster, world edge)."""
import dataclasses
import math
from array import array

import pytest

from conftest import DATA, flat
from haelion_server.world.region import Region
from haelion_server.world.snapshot import build_snapshot
from haelion_server.world.terrain import Terrain, TerrainError, TerrainRules, WalkArea, _walk_bounds
from haelion_server.world.world import World
from test_combat import FixedRng, do, evs, place, setup, tick
from test_world import FakeSession, char, join

STEP = 5.0 / 20
ST = DATA.balance["stamina"]
DODGE = DATA.balance["dodge"]


@pytest.fixture
def cw():
    w = flat(World(DATA, rng=FixedRng()))
    w.ai.tick = lambda t: None
    return w


def walk(world, p, move, n, sprint=False, act=None):
    for _ in range(n):
        world.queue_input(p, p.last_queued_seq + 1, move, 0.0, act, None, False, sprint)
        tick(world)


# --- sprint and stamina ---------------------------------------------------------------------------------------------

def test_sprint_is_faster_and_drains_stamina(cw):
    _, p = setup(cw)
    walk(cw, p, (1, 0), 10)
    assert p.x == pytest.approx(10 * STEP) and p.stamina == ST["max"]
    place(cw, p, 0, 0)
    walk(cw, p, (1, 0), 10, sprint=True)
    assert p.x == pytest.approx(10 * STEP * DATA.balance["player"]["sprint_mult"])
    assert p.stamina == pytest.approx(ST["max"] - ST["sprint_drain_per_s"] * 0.5)


def test_sprint_standing_still_costs_nothing(cw):
    _, p = setup(cw)
    walk(cw, p, (0, 0), 10, sprint=True)
    assert p.stamina == ST["max"]


def test_exhaustion_stops_sprint_until_regen_reaches_the_resume_threshold(cw):
    _, p = setup(cw)
    p.stamina = 1.0
    walk(cw, p, (1, 0), 2, sprint=True)
    assert p.exhausted and p.stamina == 0
    x0 = p.x
    walk(cw, p, (1, 0), 4, sprint=True)
    assert p.x - x0 == pytest.approx(4 * STEP) and p.stamina == 0  # walks; held sprint neither drains nor regens yet
    delay = round(ST["regen_delay_s"] * 20)
    walk(cw, p, (0, 0), delay)
    assert p.stamina > 0 and p.exhausted
    need = math.ceil(ST["sprint_resume"] / (ST["regen_per_s"] / 20)) + 1
    walk(cw, p, (0, 0), need)
    assert not p.exhausted and p.stamina >= ST["sprint_resume"]
    x0 = p.x
    walk(cw, p, (1, 0), 1, sprint=True)
    assert p.x - x0 == pytest.approx(STEP * DATA.balance["player"]["sprint_mult"])


def test_regen_waits_after_spending(cw):
    _, p = setup(cw)
    walk(cw, p, (1, 0), 5, sprint=True)
    low = p.stamina
    walk(cw, p, (0, 0), round(ST["regen_delay_s"] * 20) - 1)
    assert p.stamina == low
    walk(cw, p, (0, 0), 2)
    assert p.stamina > low


def test_no_sprint_while_swimming():
    sample = World(DATA, "sample")
    _, p, _ = join(sample, pos=(60.0, 100.0))
    walk(sample, p, (1, 0), 1, sprint=True)
    assert p.state == "swim" and p.stamina == ST["max"]
    assert p.x - 60.0 == pytest.approx(STEP * DATA.balance["terrain"]["swim_mult"], rel=0.05)


def test_stamina_in_char_state_and_in_the_snapshot_only_when_changed(cw):
    s = FakeSession()
    p, state = cw.enter(s, char(1))
    assert state["stamina"] == state["stamina_max"] == ST["max"]
    place(cw, p, 0, 0)
    snaps = lambda: [d for t, d in s.sent if t == "snap"]
    tick(cw)
    assert snaps()[-1]["stamina"] == ST["max"] and snaps()[-1]["stamina_max"] == ST["max"]
    n = len(snaps())
    walk(cw, p, (0, 0), 3)
    assert all("stamina" not in d for d in snaps()[n:])
    walk(cw, p, (1, 0), 2, sprint=True)
    assert snaps()[-1]["stamina"] == round(p.stamina) < ST["max"]


def test_snapshot_goes_out_for_a_stamina_change_alone(cw):
    _, p = setup(cw)
    tick(cw)
    cache: dict = {}
    build_snapshot(p, cw.grid, cw.entities, cw.aoi, cw.tick_no, cache)
    assert build_snapshot(p, cw.grid, cw.entities, cw.aoi, cw.tick_no, {}) is None
    p.stamina -= 5
    snap = build_snapshot(p, cw.grid, cw.entities, cw.aoi, cw.tick_no, {})
    assert snap is not None and snap["stamina"] == ST["max"] - 5 and snap["ents"] == []


def test_dodge_costs_stamina_and_is_refused_without_it(cw):
    _, p = setup(cw)
    do(cw, p, "dodge", None, (1, 0))
    assert p.state == "dodge" and p.stamina == ST["max"] - DODGE["stamina_cost"]
    tick(cw, 10)
    p.stamina = DODGE["stamina_cost"] - 1
    do(cw, p, "dodge", None, (1, 0))
    assert p.dodge is None and p.state != "dodge"


def test_respawn_refills_stamina(cw):
    _, p = setup(cw)
    p.stamina, p.exhausted = 0.0, True
    cw.combat._die(p)
    tick(cw, 5 * 20 + 2)
    assert p.state == "idle" and p.stamina == p.stamina_max and not p.exhausted


# --- uniform action slow (S-054, replaces the PT-A2 root) -----------------------------------------------------------

@pytest.mark.parametrize("cls,act", [("warrior", "attack"), ("ranger", "attack"), ("cleric", "attack"),
                                     ("ranger", "ab1"), ("cleric", "ab1")])
def test_every_class_and_action_slows_movement_briefly(cw, cls, act):
    _, p = setup(cw, cls)
    do(cw, p, act, (5.0, 0.0))
    assert cw.action_root == round(DATA.balance["combat"]["action_root_ms"] / 50) > 0
    assert p.slow_until == cw.tick_no + cw.action_root + 1 and p.root_until == 0
    if p.cast is not None:
        return  # a cast-time ability still stops the player for the cast (`locked`)
    z0 = p.z
    walk(cw, p, (0, 1), 1)
    assert p.z - z0 == pytest.approx(STEP * DATA.balance["combat"]["attack_move_mult"])


def test_no_sprint_and_no_sprint_drain_while_attacking(cw):
    _, p = setup(cw)
    do(cw, p, "attack", (5.0, 0.0))
    z0, st = p.z, p.stamina
    walk(cw, p, (0, 1), 1, sprint=True)
    assert p.z - z0 == pytest.approx(STEP * DATA.balance["combat"]["attack_move_mult"]) and p.stamina == st


def test_full_speed_returns_after_the_window(cw):
    _, p = setup(cw)
    do(cw, p, "attack", (5.0, 0.0))
    tick(cw, cw.action_root + 1)
    z0 = p.z
    walk(cw, p, (0, 1), 1)
    assert p.z - z0 == pytest.approx(STEP)


def test_ability_move_mult_overrides_the_default(cw):
    _, p = setup(cw)
    spec = dict(DATA.classes["warrior"]["basic_attack"], move_mult=0.2)
    cw.combat._start(p, "attack", spec, (0.0, 5.0))
    z0 = p.z
    walk(cw, p, (0, 1), 1)
    assert p.z - z0 == pytest.approx(STEP * 0.2)


# --- per-class dodge --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("cls,style", [("warrior", "leap"), ("ranger", "roll"), ("cleric", "blink")])
def test_dodge_style_per_class_is_broadcast(cw, cls, style):
    s, p = setup(cw, cls)
    do(cw, p, "dodge", None, (1, 0))
    ev = evs(s, "dodge")[0]
    assert ev["src"] == p.id and ev["style"] == style and DATA.classes[cls]["dodge_style"] == style
    assert ("to" in ev) == (style == "blink")


def test_leap_and_roll_travel_the_dodge_distance(cw):
    _, p = setup(cw, "ranger")
    do(cw, p, "dodge", None, (1, 0))
    tick(cw, 8)
    assert p.x == pytest.approx(DODGE["distance_m"]) and p.state == "idle"


def test_blink_is_instant_and_longer(cw):
    s, p = setup(cw, "cleric")
    do(cw, p, "dodge", None, (1, 0))
    assert p.x == pytest.approx(DODGE["blink_distance_m"]) and p.state == "dodge"
    assert evs(s, "dodge")[0]["to"] == [round(p.x, 2), 0.0]
    tick(cw, 8)
    assert p.x == pytest.approx(DODGE["blink_distance_m"]) and p.state == "idle"


def test_blink_never_passes_a_wall(cw):
    _, p = setup(cw, "cleric")
    cw.region = dataclasses.replace(cw.region, boxes=cw.region.boxes + ((2.9, -5.0, 3.1, 5.0),))  # 0.2 m thin wall
    do(cw, p, "dodge", None, (1, 0))
    assert 0 < p.x <= 2.9 - p.radius + 1e-6


def test_blink_stops_at_the_world_edge(cw):
    _, p = setup(cw, "cleric")
    place(cw, p, 197.0, 0.0)
    do(cw, p, "dodge", None, (1, 0))
    assert p.x <= cw.region.max_x - p.radius


def test_blink_stops_before_steep_ground():
    t = ramp_terrain()
    reg = Region.from_data({"id": "ramp", "bounds": {"min": [0, 0], "max": [40, 40]}, "spawn": [5, 20],
                            "respawn": [5, 20], "obstacles": [], "mob_spawns": []}, t)
    w = World(DATA, rng=FixedRng())
    w.region = reg
    w.ai.tick = lambda tk: None
    _, p = setup(w, "cleric")
    place(w, p, 12.0, 20.0)
    do(w, p, "dodge", None, (1, 0))
    assert 12.0 < p.x < 15.0 and t.slope_deg(p.x, p.z) <= 40


def test_actions_are_dropped_during_the_dodge(cw):
    s, p = setup(cw)
    do(cw, p, "dodge", None, (1, 0))
    for _ in range(3):
        do(cw, p, "attack", (5.0, 0.0))
        do(cw, p, "ab1", (5.0, 0.0))
    assert p.next_attack == 0 and not p.cd and not evs(s, "cast") and not [d for t, d in s.sent if t == "error"]
    tick(cw, 8)
    do(cw, p, "attack", (9.0, 0.0))
    assert evs(s, "cast")


# --- walkability: steep slope raster --------------------------------------------------------------------------------

RULES = TerrainRules(40, 0.1, 0.9, 1.2, 0.6, 0.7, 0.0)


def ramp_terrain(walk_bounds=None, rules=RULES):
    """40 x 40 m, 1 m cells: flat west of x=15, a 60 degree face over x 15..25, a plateau east of it."""
    n = 40
    rise = math.tan(math.radians(60))
    hs = [min(max(i + 0.5 - 15, 0), 10) * rise for i in range(n)]
    span = 10 * rise
    height = array("H", [round(hs[i] / span * 65535) for _ in range(n) for i in range(n)])
    slope = array("B", [120 if 15 <= i < 25 else 0 for _ in range(n) for i in range(n)])
    meta = {"resolution_m": 1.0, "width_px": n, "height_px": n, "height_min": 0.0, "height_max": span,
            "water_depth_max": 1.0}
    return Terrain(meta, height, array("H", [0] * n * n), slope, [], [], rules, walk_bounds=walk_bounds)


def test_steep_ground_is_blocked_uphill_and_downhill():
    t = ramp_terrain()
    assert not t.can_step(14.9, 20, 15.1, 20, False)  # up onto the face
    assert not t.can_step(25.1, 20, 24.9, 20, False)  # down onto the face from the plateau
    assert t.can_step(10, 20, 10.25, 20, False) and t.can_step(30, 20, 30, 20.25, False)


def test_walking_along_the_face_is_blocked():
    t = ramp_terrain()
    assert not t.can_step(20, 20, 20, 20.25, False) and not t.can_step(20, 20, 20.25, 20, False)


def test_standing_on_steep_ground_can_always_escape():
    t = ramp_terrain()
    assert t.can_step(20, 20, 19.75, 20, False)  # downhill
    assert t.can_step(15.1, 20, 14.9, 20, False)  # onto walkable ground
    reg = Region.from_data({"id": "ramp", "bounds": {"min": [0, 0], "max": [40, 40]}, "spawn": [5, 20],
                            "respawn": [5, 20], "obstacles": [], "mob_spawns": []}, t)
    x, z = 22.0, 20.0
    for _ in range(40):
        x, z = reg.move(x, z, x - 0.25, z, 0.4)
    assert x < 15 and t.slope_deg(x, z) <= 40


def test_region_walk_stops_at_the_foot_of_the_face():
    t = ramp_terrain()
    reg = Region.from_data({"id": "ramp", "bounds": {"min": [0, 0], "max": [40, 40]}, "spawn": [5, 20],
                            "respawn": [5, 20], "obstacles": [], "mob_spawns": []}, t)
    x, z = 10.0, 20.0
    for _ in range(40):
        x, z = reg.move(x, z, x + 0.25, z, 0.4)
    assert 14 < x < 15
    x, z = 30.0, 20.0
    for _ in range(40):
        x, z = reg.move(x, z, x - 0.25, z, 0.4)
    assert 25 <= x < 26


# --- walkability: world edge ----------------------------------------------------------------------------------------

def ramp_region(walk_bounds=None, margin=0.0):
    t = ramp_terrain(walk_bounds, dataclasses.replace(RULES, edge_margin=margin))
    return Region.from_data({"id": "ramp", "bounds": {"min": [0, 0], "max": [40, 40]}, "spawn": [5, 20],
                             "respawn": [5, 20], "obstacles": [], "mob_spawns": []}, t)


def test_walk_bounds_polygon_blocks_and_slides():
    reg = ramp_region([[2, 2], [12, 2], [12, 38], [2, 38]])
    assert reg.resolve(20, 20, 0.4) == pytest.approx((12 - 0.4, 20), abs=1e-3)
    x, z = 11.0, 10.0
    for _ in range(20):
        x, z = reg.move(x, z, x + 0.25, z + 0.25, 0.4)
    assert x <= 12 - 0.4 + 1e-3 and z > 14  # slid along the edge
    assert reg.blocked(1.0, 20, 0.4) and not reg.blocked(5.0, 20, 0.4)


def test_walk_bounds_concave_polygon_and_circle():
    l_shape = WalkArea(poly=[(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)])
    assert l_shape.contains(2, 8) and l_shape.contains(8, 2) and not l_shape.contains(8, 8)
    x, z = l_shape.clamp(8, 8, 0.4)
    assert l_shape.clamp(x, z, 0.4) == (x, z) and l_shape.contains(x, z)
    cw_order = WalkArea(poly=[(0, 0), (0, 10), (10, 10), (10, 0)])
    assert cw_order.clamp(12, 5, 0.5) == pytest.approx((9.5, 5), abs=1e-3)
    reg = ramp_region({"circle": [20, 20, 10]})
    assert math.hypot(*(a - 20 for a in reg.resolve(35, 20, 0.4))) == pytest.approx(9.6)


def test_walk_bounds_must_be_well_formed():
    for bad in ([[0, 0], [1, 1]], {"circle": [0, 0]}, {"circle": [0, 0, -1]}, [[0, 0], [1, "x"], [2, 2]], "ring"):
        with pytest.raises(TerrainError):
            _walk_bounds(bad)


def test_without_walk_bounds_the_region_rect_is_inset_by_the_margin():
    reg = ramp_region(margin=5.0)
    assert reg.resolve(1.0, 39.0, 0.4) == pytest.approx((5.4, 34.6))
    w = World(DATA, "sample")
    m = DATA.balance["terrain"]["edge_margin_m"]
    assert w.region.terrain.walk_bounds is None
    assert w.region.resolve(1.0, 1.0, 0.4) == pytest.approx((w.region.min_x + m + 0.4, w.region.min_z + m + 0.4))
    for rid in ("haelion", "sample"):  # the spawn, respawn and waypoints of every map are inside its walkable area
        w = World(DATA, rid)
        for x, z in (w.region.spawn, w.region.respawn, *((wp.x, wp.z) for wp in w.region.waypoints)):
            assert w.region.walk.contains(x, z), (rid, x, z)


def test_a_saved_position_outside_the_edge_is_relocated():
    w = World(DATA)
    c = char(1) | {"entered": True, "region": "haelion", "pos_x": 54.0, "pos_z": 8.0, "yaw": 0.0, "hp": 100}
    p, _ = w.enter(FakeSession(), c)
    assert (p.x, p.z) == w.region.spawn


def test_walk_area_fast_path_equals_the_exact_polygon_clamp():
    import random
    from haelion_server.world.terrain import WalkArea
    poly = [tuple(p) for p in DATA.terrains["haelion"].walk_bounds.poly]
    fast, rng = WalkArea(poly=poly), random.Random(11)
    xs, zs = [p[0] for p in poly], [p[1] for p in poly]
    pts = [(rng.uniform(min(xs) - 40, max(xs) + 40), rng.uniform(min(zs) - 40, max(zs) + 40)) for _ in range(4000)]
    for (ax, az), (bx, bz) in zip(poly, poly[1:] + poly[:1]):  # on and around every edge
        t = rng.random()
        pts += [(ax + (bx - ax) * t + dx, az + (bz - az) * t + dz) for dx in (-9, -1, 0, 1, 9) for dz in (-9, 0, 9)]
    for x, z in pts:
        for r in (0.0, 0.4, 3.0):
            exact = x, z
            for _ in range(4):
                exact_next = fast._poly_push(*exact, r)
                if not exact_next[2]:
                    break
                exact = exact_next[:2]
            assert fast.clamp(x, z, r) == exact, (x, z, r)
