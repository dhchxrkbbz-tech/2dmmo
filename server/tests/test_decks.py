"""S-060: multi-level walkable surfaces (decks.json): the floor rule, walking, rails, falling, sight and the shared vectors."""
import json
import math
from array import array
from pathlib import Path

import pytest

from conftest import DATA
from haelion_server.world.decks import EPS, DeckError, DeckMap, strip_quads
from haelion_server.world.entities import Entity
from haelion_server.world.region import Region
from haelion_server.world.snapshot import _full
from haelion_server.world.terrain import Terrain
from haelion_server.world.world import World
from test_combat import FixedRng, evs, place, setup, tick
from test_playtest_1209 import RULES, ramp_terrain

VECTORS = Path(__file__).resolve().parents[2] / "shared" / "data" / "deck_vectors.json"
BAND = DATA.balance["deck"]["level_band_m"]
FALL = DATA.balance["fall"]


def poly(sid, pts, edges, **kw):
    return {"id": sid, "kind": "poly", "pts": pts, "edges": edges, **kw}


def sector(r0, r1, a0, a1, cx, cz, y):
    pt = lambda r, a: [round(cx + r * math.cos(math.radians(a)), 2), y, round(cz + r * math.sin(math.radians(a)), 2)]  # noqa: E731
    return [pt(r0, a0), pt(r1, a0), pt(r1, a1), pt(r0, a1)]


# ground at y = 0 everywhere; metres
FIX = {"version": 1, "surfaces": [
    # platform 6 m up, open edge to the south (z = 10), ramp joins on the west edge
    poly("plat", [[10, 6, 10], [20, 6, 10], [20, 6, 20], [10, 6, 20]], ["open", "rail", "rail", {"link": "ramp"}], mat="wood"),
    {"id": "ramp", "kind": "strip", "pts": [[-10, 0, 15], [10, 6, 15]], "width": 2.4, "sides": ["rail", "rail"],
     "ends": ["open", {"link": "plat"}], "mat": "wood"},
    # a bridge 3 m up that crosses under the platform
    {"id": "bridge", "kind": "strip", "pts": [[15, 3, 0], [15, 3, 40]], "width": 2.0, "sides": ["open", "open"],
     "ends": ["open", "open"], "mat": "rope"},
    # a 90 degree bend, rails both sides
    {"id": "bend", "kind": "strip", "pts": [[30, 1, 30], [40, 1, 30], [40, 1, 40]], "width": 2.0, "sides": ["rail", "rail"],
     "ends": ["open", "open"]},
    # a flat ring sector round a trunk at (50, 50), radii 3..5, 0..30 degrees (edge 0 lies on z = 50)
    poly("ring", sector(3, 5, 0, 30, 50, 50, 8), ["rail", "open", "rail", "open"], mat="bark"),
    # a tilted planar deck: y rises with z
    poly("tilt", [[60, 0, 60], [64, 0, 60], [64, 1, 70], [60, 1, 70]], ["open", "open", "open", "open"]),
    poly("tower", [[80, 30, 10], [90, 30, 10], [90, 30, 20], [80, 30, 20]], ["open", "open", "open", "open"]),
    # a sagging log
    {"id": "log", "kind": "strip", "pts": [[20, 2, 60], [25, 1.5, 60], [30, 2, 60]], "width": 1.0, "sides": ["open", "open"],
     "ends": ["open", "open"], "mat": "bark"},
    {"id": "scrap", "kind": "mesh", "tris": [[[70, 4, 30], [74, 4, 30], [70, 4, 34]], [[74, 4, 30], [74, 4, 34], [70, 4, 34]]],
     "open": [[0, 0]]},
]}

# an enterable house: platform + floor deck joined at x = 70, the door gap (z 68.3..69.7 = 1.4 m) in the west wall
HOUSE = {"version": 1, "surfaces": [
    poly("hplat", [[60, 6, 62], [70, 6, 62], [70, 6, 66], [70, 6, 72], [70, 6, 78], [60, 6, 78]],
         ["rail", "rail", {"link": "hfloor"}, "rail", "rail", "rail"]),
    poly("hfloor", [[70, 6, 66], [76, 6, 66], [76, 6, 72], [70, 6, 72]], ["rail", "rail", "rail", {"link": "hplat"}]),
]}


def wall(cx, cz, sx, sz, y0=6.0, y1=9.0):
    return {"id": "wall", "kind": "building", "pos": [cx, cz], "yaw": 0.0,
            "collision": {"shape": "box", "size": [sx, sz], "y0": y0, "y1": y1}}


HOUSE_WALLS = [wall(70, 67.15, 0.2, 2.3), wall(70, 70.85, 0.2, 2.3), wall(73, 72, 6.0, 0.2), wall(73, 66, 6.0, 0.2),
               wall(76, 69, 0.2, 6.0)]


def terrain(decks=FIX, objects=()):
    n = 100
    meta = {"resolution_m": 1.0, "width_px": n, "height_px": n, "height_min": 0.0, "height_max": 1.0, "water_depth_max": 1.0}
    t = Terrain(meta, array("H", [0] * n * n), array("H", [0] * n * n), array("B", [0] * n * n), list(objects), [], RULES)
    t.decks = DeckMap.from_dict(decks)
    return t


def region(decks=FIX, objects=()):
    return Region.from_data({"id": "decks", "bounds": {"min": [-50, -50], "max": [100, 100]}, "spawn": [5, 5], "respawn": [5, 5],
                             "obstacles": [], "mob_spawns": []}, terrain(decks, objects))


def player(reg, x, z, y=None):
    e = Entity(1, "player", "warrior", x, z, 0.0, 100, 100)
    e.deck, e.fy = reg.stand(x, z, y)
    return e


def mob_at(reg, x, z, y=None):
    e = Entity(2, "mob", "wolf", x, z, 0.0, 10, 10)
    e.deck, e.fy = reg.stand(x, z, y)
    e.home_fy = e.fy if e.deck else None
    return e


def walk(reg, e, tx, tz, steps=200, step=0.3, mob=False):
    for _ in range(steps):
        d = math.hypot(tx - e.x, tz - e.z)
        if d < 1e-6:
            break
        k = min(step, d) / d
        if reg.move3(e, e.x + (tx - e.x) * k, e.z + (tz - e.z) * k, not mob, mob, BAND):
            return True
    return False


def floor(ds, x, z, y, ground=0.0):
    f = ds.floor(x, z, y, ground)
    return None if f is None else (round(f[0], 2), f[1])


# --- the floor rule ----------------------------------------------------------------------------------------------------

def test_floor_rule_highest_surface_within_step_up():
    ds = DeckMap.from_dict(FIX)
    assert floor(ds, 15, 15, 0) == (0.0, None)  # on the ground, under the platform (6 m up)
    assert floor(ds, 15, 15, 6) == (6.0, "plat")
    assert floor(ds, 15, 15, 5.5) == (6.0, "plat")  # 6 <= 5.5 + 0.5: stepping up is allowed
    assert floor(ds, 15, 15, 5.4) == (3.0, "bridge")  # 6 > 5.4 + 0.5: the platform is out of reach, the bridge is the highest
    assert floor(ds, 15, 15, 3) == (3.0, "bridge")  # the bridge runs under the platform
    assert floor(ds, 15, 15, 2.4) == (0.0, None)  # 3 is more than 0.5 above 2.4
    assert floor(ds, 100, 100, 0) == (0.0, None)


def test_terrain_counts_as_a_surface_and_is_none_when_everything_is_too_high():
    ds = DeckMap.from_dict(FIX)
    assert ds.floor(15, 15, 0, 7.0) is None  # a hill 7 m up, standing at 0
    assert ds.floor(15, 15, 6, 6.4) == (6.4, None)  # terrain 0.4 m above the platform is reachable and higher: it wins
    assert ds.floor(15, 15, 6, 7.0) == (6.0, "plat")


def test_boundary_is_inclusive_with_a_fixed_epsilon():
    ds = DeckMap.from_dict(FIX)
    assert EPS == 0.02
    assert floor(ds, 12, 10 - 0.015, 6) == (6.0, "plat") and floor(ds, 12, 10 - 0.025, 6) == (0.0, None)  # not exactly EPS: float noise
    assert floor(ds, 12, 10, 6) == (6.0, "plat") and floor(ds, 10, 12, 6) == (6.0, "plat")  # on the edge, and on the ramp joint


def test_tilted_poly_and_strip_heights():
    ds = DeckMap.from_dict(FIX)
    assert floor(ds, 62, 65, 0.6) == (0.5, "tilt") and floor(ds, 62, 70, 1.0) == (1.0, "tilt")
    assert ds.at(0, 15)[0][0] == pytest.approx(3.0) and ds.at(10, 15)[0][0] == pytest.approx(6.0)
    assert ds.at(25, 60)[0][0] == pytest.approx(1.5) and ds.at(22.5, 60)[0][0] == pytest.approx(1.75)  # the log sags


def test_mitred_bend_leaves_no_gap_and_the_ring_sector_boundary():
    ds = DeckMap.from_dict(FIX)
    n = 0
    for i in range(41):
        for j in range(41):
            x, z = 39 + i * 0.05, 29 + j * 0.05  # the outer corner square of the bend
            assert ds.at(x, z), (x, z)
            n += 1
    assert n and not ds.at(41.1, 28.9) and not ds.at(38.9, 31.1)
    left, right = strip_quads([(30, 1, 30), (40, 1, 30), (40, 1, 40)], 2.0)
    assert left[1] == pytest.approx((39, 31)) and right[1] == pytest.approx((41, 29))  # mitre: shared corner points
    assert floor(ds, 54, 50 - 0.015, 8) == (8.0, "ring") and floor(ds, 54, 50 - 0.025, 8) == (0.0, None)
    assert floor(ds, 50 + 3.9 * math.cos(math.radians(15)), 50 + 3.9 * math.sin(math.radians(15)), 8) == (8.0, "ring")
    assert floor(ds, 50 + 5.2, 50 + 1, 8) == (0.0, None)


def test_loader_validation():
    def with_(**kw):
        return {"version": 1, "surfaces": [poly("a", [[0, 0, 0], [1, 0, 0], [1, 0, 1]], ["open", "open", "open"], **kw)]}
    DeckMap.from_dict(with_(mat="moss"))
    with pytest.raises(DeckError, match="mat"):
        DeckMap.from_dict(with_(mat="gold"))
    with pytest.raises(DeckError, match="link"):
        DeckMap.from_dict({"version": 1, "surfaces": [poly("a", [[0, 0, 0], [1, 0, 0], [1, 0, 1]], [{"link": "zz"}, "open", "open"])]})
    with pytest.raises(DeckError, match="duplicate"):
        DeckMap.from_dict({"version": 1, "surfaces": FIX["surfaces"][:1] * 2})
    with pytest.raises(DeckError, match="planar"):
        DeckMap.from_dict({"version": 1, "surfaces": [poly("a", [[0, 0, 0], [1, 0, 0], [1, 1, 1], [0, 0, 1]], ["open"] * 4)]})
    with pytest.raises(DeckError, match="3..32"):
        DeckMap.from_dict({"version": 1, "surfaces": [poly("a", [[i, 0, i % 2] for i in range(33)], ["open"] * 33)]})
    with pytest.raises(DeckError, match="edge"):
        DeckMap.from_dict({"version": 1, "surfaces": [poly("a", [[0, 0, 0], [1, 0, 0], [1, 0, 1]], ["wall", "open", "open"])]})
    assert DeckMap.from_dict(FIX).steepest_deg() == pytest.approx(math.degrees(math.atan(6 / 20)), abs=0.05)


def test_shared_vectors_match():
    v = json.loads(VECTORS.read_text(encoding="utf-8"))
    ds = DeckMap.from_dict(v["decks"])
    assert (v["eps"], v["step_up"], v["step_down"]) == (EPS, 0.5, 0.5)
    for c in v["floor"]:
        assert floor(ds, c["x"], c["z"], c["y"], c.get("ground", v["ground_y"])) == ((c["h"], c["surface"]) if c["h"] is not None else None), c
    for c in v["step"]:
        kind, h, sid = ds.step(c["y"], c["x"], c["z"], v["ground_y"])
        assert (kind, round(h, 2), sid) == (c["kind"], c["h"], c["surface"]), c
    for c in v["land"]:
        h, sid = ds.land(c["x"], c["z"], c["y"], v["ground_y"])
        assert (round(h, 2), sid) == (c["h"], c["surface"]), c
    for c in v["sight"]:
        assert ds.sight_blocked(*c["from"], *c["to"]) == c["blocked"], c
    for sid, boxes in v["rails"].items():
        got = [[round(b, 4) for b in r[1:]] for r in ds.surfaces[sid].rails]
        assert got == boxes, sid


# --- walking ----------------------------------------------------------------------------------------------------------

def test_walk_up_the_ramp_onto_the_platform_and_back():
    reg = region()
    p = player(reg, -12, 15)
    assert p.deck is None
    walk(reg, p, 14, 15, 120)
    assert p.deck == "plat" and p.fy == pytest.approx(6.0) and p.x == pytest.approx(14)
    walk(reg, p, -12, 15, 200)
    assert p.deck is None and p.x == pytest.approx(-12)


def test_ramp_rails_keep_the_walker_on_it():
    reg = region()
    p = player(reg, -5, 15)
    p.deck, p.fy = reg.stand(-5, 15, 1.5)
    assert p.deck == "ramp"
    walk(reg, p, 0, 20, 40, 0.1)  # push sideways into the rail
    assert abs(p.z - 15) <= 1.2 and p.deck == "ramp"


def test_step_up_limit_is_half_a_metre():
    reg = region({"version": 1, "surfaces": [poly("s", [[10, 0.5, 10], [20, 0.5, 10], [20, 0.5, 20], [10, 0.5, 20]], ["open"] * 4),
                                              poly("t", [[30, 0.51, 10], [40, 0.51, 10], [40, 0.51, 20], [30, 0.51, 20]], ["open"] * 4)]})
    p = player(reg, 5, 15)
    walk(reg, p, 15, 15)
    assert p.deck == "s" and p.fy == pytest.approx(0.5)
    q = player(reg, 25, 15)
    walk(reg, q, 35, 15)
    assert q.deck is None and q.x == pytest.approx(35)  # 0.51 m is out of reach: the ground walker passes beneath it


def test_under_the_platform_the_ground_walker_is_not_blocked_by_rails():
    reg = region()
    p = player(reg, 15, 5)
    walk(reg, p, 15, 30)
    assert p.deck is None and p.z == pytest.approx(30)  # passes beneath the platform and its rail boxes


def test_mob_rules_ground_mob_never_steps_on_a_deck_and_deck_mob_keeps_its_band():
    reg = region()
    m = mob_at(reg, -12, 15)
    walk(reg, m, 14, 15, 120, mob=True)
    assert m.deck is None and m.x < -1.0  # stopped before the ramp foot
    d = mob_at(reg, 14, 15, 6.0)
    assert d.deck == "plat" and d.home_fy == pytest.approx(6.0)
    walk(reg, d, -12, 15, 200, mob=True)
    assert d.deck == "ramp" and 4.0 - 1e-6 <= d.fy <= 8.0 and d.x > 3.0  # stopped where the ramp left the 2 m band
    e = mob_at(reg, 15, 12, 6.0)
    walk(reg, e, 15, 5, 40, mob=True)
    assert e.deck == "plat" and e.z >= 10.0 - 1e-6 and e.fall is None  # never walks off the open edge


def test_terrain_to_terrain_is_exactly_the_old_move():
    t = ramp_terrain()
    t.decks = DeckMap.from_dict({"version": 1, "surfaces": [poly("far", [[30, 3, 30], [35, 3, 30], [35, 3, 35], [30, 3, 35]], ["open"] * 4)]})
    reg = Region.from_data({"id": "r", "bounds": {"min": [0, 0], "max": [40, 40]}, "spawn": [5, 20], "respawn": [5, 20],
                            "obstacles": [], "mob_spawns": []}, t)
    for x, z, tx, tz in [(14.8, 20, 15.3, 20), (24.8, 20, 25.4, 20), (20, 20, 20.3, 20.3), (10, 10, 10.3, 10), (30, 20, 29.7, 20.2)]:
        e = Entity(1, "player", "warrior", x, z, 0.0, 1, 1)
        assert reg.move3(e, tx, tz) is False
        assert (e.x, e.z) == pytest.approx(reg.move(x, z, tx, tz, e.radius, True)) and e.deck is None


# --- doorway -----------------------------------------------------------------------------------------------------------

def test_a_player_passes_a_1_4_m_doorway_from_any_approach_angle():
    reg = region(HOUSE, HOUSE_WALLS)
    door = (70.0, 69.0)
    for deg in range(-70, 71, 10):
        a = math.radians(deg)
        p = player(reg, door[0] - 5 * math.cos(a), door[1] + 5 * math.sin(a), 6.0)
        assert p.deck == "hplat"
        walk(reg, p, *door, 60, 0.35)  # aims at the middle of the gap, from any side
        walk(reg, p, 74.0, 69.0, 40, 0.35)
        assert p.x == pytest.approx(74.0, abs=0.01) and p.deck == "hfloor" and p.fy == pytest.approx(6.0), deg


def test_a_6_degree_wall_range_leaves_ground_walkers_alone_and_walls_hold_on_the_deck():
    reg = region(HOUSE, HOUSE_WALLS)
    g = player(reg, 60, 66)
    walk(reg, g, 80, 66, 100)  # the ground beneath the house: the wall boxes (y 6..9) do not apply
    assert g.deck is None and g.x == pytest.approx(80)
    p = player(reg, 66, 66.5, 6.0)
    walk(reg, p, 74, 66.5, 60, 0.35)  # straight at the wall beside the door
    assert p.x < 70 - 0.1 + 1e-6


def test_the_minimum_gap_equals_the_player_diameter():
    from haelion_server.world.entities import PLAYER_RADIUS
    assert 2 * PLAYER_RADIUS < 1.4  # 0.8 m body in a 1.4 m gap: a 0.6 m margin
    reg = region(HOUSE, [wall(70, 67.4, 0.2, 2.0), wall(70, 70.6, 0.2, 2.0)])  # gap 68.4..69.6 = 1.2 m: still passable
    p = player(reg, 66, 69, 6.0)
    walk(reg, p, 74, 69, 60, 0.35)
    assert p.x == pytest.approx(74, abs=0.01)


# --- falling ----------------------------------------------------------------------------------------------------------

def feed(w, p, move=(0, 0), jump=None):
    w.queue_input(p, p.last_queued_seq + 1, move, 0.0, None, False, jump)
    tick(w)


@pytest.fixture
def fw():
    w = World(DATA, rng=FixedRng())
    w.region = region()
    w.ai.tick = lambda t: None
    return w


def on_deck(w, p, x, z, y):
    place(w, p, x, z)
    p.deck, p.fy = w.region.stand(x, z, y)
    p.refresh_sig()


def run_until_landed(w, p, move=(0, 0), limit=200):
    for _ in range(limit):
        feed(w, p, move)
        if p.fall is None and p.state != "fall":
            return
    raise AssertionError("never landed")


def test_walking_off_an_open_edge_falls_to_the_ground_with_small_damage(fw):
    s, p = setup(fw)
    on_deck(fw, p, 12, 11, 6.0)
    for _ in range(12):
        feed(fw, p, (0, -1))
        if p.fall is not None:
            break
    assert p.fall is not None and p.state == "fall" and p.deck is None and p.sig[8] is not None and _full(p.id, p)["fy"] == p.fy
    assert p.fy == pytest.approx(6.0)
    feed(fw, p, jump=1)
    assert p.jump_n == 0  # no jumping while falling
    run_until_landed(fw, p)
    assert p.deck is None and p.fy == 0.0 and p.sig[8] is None and "fy" not in _full(p.id, p)
    [ev] = evs(s, "fall")
    assert (ev["from_y"], ev["to_y"], ev["src"]) == (6.0, 0.0, p.id)
    expect = round(p.hp_max * min(FALL["cap_pct"], FALL["per_m_pct"] * (6.0 - FALL["safe_m"])))
    assert ev["dmg"] == expect > 0 and p.hp == p.hp_max - expect and p.state == "idle"


def test_fall_damage_is_capped_never_lethal_and_does_not_stack(fw):
    s, p = setup(fw)
    on_deck(fw, p, 85, 11, 30.0)
    for _ in range(12):
        feed(fw, p, (0, -1))
    run_until_landed(fw, p, (0, -1))
    [ev] = evs(s, "fall")
    assert ev["dmg"] == round(p.hp_max * FALL["cap_pct"])
    hp = p.hp
    on_deck(fw, p, 85, 11, 30.0)
    for _ in range(12):
        feed(fw, p, (0, -1))
    run_until_landed(fw, p, (0, -1))
    assert evs(s, "fall")[-1]["dmg"] == 0 and p.hp == hp  # the immunity window
    p.fall_immune_until, p.hp = 0, 1
    on_deck(fw, p, 85, 11, 30.0)
    for _ in range(12):
        feed(fw, p, (0, -1))
    run_until_landed(fw, p, (0, -1))
    assert p.hp == 1 and evs(s, "fall")[-1]["dmg"] == 0  # never lethal


def test_a_short_drop_is_free_and_the_stair_step_down_is_walked(fw):
    s, p = setup(fw)
    on_deck(fw, p, 62, 62, 0.5)  # the tilted deck: 0.5 m up
    assert p.deck == "tilt"
    walk(fw.region, p, 62, 59, 20, 0.2)
    assert p.deck is None and p.fall is None and not evs(s, "fall")  # a small drop is a walk, not a fall


def test_dist3_adds_height_only_when_a_deck_is_involved(fw):
    s, p = setup(fw)
    m = Entity(9, "mob", "wolf", 3.0, 4.0, 0.0, 1, 1)
    place(fw, p, 0.0, 0.0)
    assert fw.dist3(p, m) == pytest.approx(5.0)
    on_deck(fw, p, 0.0, 0.0, 0.0)
    p.deck, p.fy = "plat", 12.0
    assert fw.dist3(p, m) == pytest.approx(math.sqrt(25 + 144))


def test_sight_is_cut_by_floors_and_undersides_but_only_with_a_deck_involved(fw):
    s, p = setup(fw)
    m = Entity(9, "mob", "wolf", 15.0, 5.0, 0.0, 1, 1)
    on_deck(fw, p, 15, 18, 6.0)
    d = math.hypot(p.x - m.x, p.z - m.z)
    assert not fw.combat._clear_line(m, 0, 1, d, p)  # the platform is in the way
    on_deck(fw, p, 15, 4, 0.0)
    p.deck, p.fy = None, 0.0
    fw.region.decks.sight_blocked = None  # terrain to terrain must not even look at decks
    assert fw.combat._clear_line(m, 0, -1, 1.0, p)
    q = Entity(10, "mob", "wolf", 12.0, 15.0, 0.0, 1, 1)
    q.deck, q.fy = "plat", 6.0
    r = Entity(11, "mob", "wolf", 17.0, 15.0, 0.0, 1, 1)
    r.deck, r.fy = "plat", 6.0
    fw.region.decks.sight_blocked = DeckMap.sight_blocked.__get__(fw.region.decks)
    assert fw.combat._clear_line(q, 1, 0, 5.0, r)  # same floor: clear


def test_spawn_and_respawn_on_a_deck_follow_the_spawn_height(fw):
    sp = {"mob": next(iter(DATA.mobs)), "pos": [14.0, 15.0], "radius": 0.0, "count": 1, "y": 6.0}
    m = fw.spawn_mob(sp)
    assert m.deck == "plat" and m.home_fy == pytest.approx(6.0)
    sp2 = dict(sp, y=None)
    sp2.pop("y")
    g = fw.spawn_mob(sp2)
    assert g.deck is None and g.home_fy is None


def _spiral(turn_deg, r=8.0, width=2.5, rise_per_turn=12.0, step_deg=15):
    pts = [[round(r * math.cos(math.radians(a)), 3), round(rise_per_turn * a / 360, 3), round(r * math.sin(math.radians(a)), 3)]
           for a in range(0, turn_deg + 1, step_deg)]
    return {"version": 1, "surfaces": [{"id": "ramp", "kind": "strip", "pts": pts, "width": width,
                                         "sides": ["rail", "rail"], "ends": ["open", "open"]}]}


def test_a_strip_that_passes_over_itself_is_rejected():
    with pytest.raises(DeckError, match="overlaps itself"):
        DeckMap.from_dict(_spiral(420))


def test_a_spiral_split_below_one_turn_and_a_tight_bend_load():
    DeckMap.from_dict(_spiral(300))
    hairpin = [[0, 0, 0], [6, 0, 0], [8, 0, 2], [6, 0, 4], [0, 0, 4]]  # U-turn 4 m wide, width 3: sides do not touch
    DeckMap.from_dict({"version": 1, "surfaces": [{"id": "u", "kind": "strip", "pts": hairpin, "width": 3,
                                                   "sides": ["open", "open"], "ends": ["open", "open"]}]})
