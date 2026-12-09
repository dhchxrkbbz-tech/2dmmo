
import pytest

from conftest import DATA
from haelion_server.db import repository as repo
from haelion_server.persist import Persistence
from haelion_server.world.progression import grant_xp, xp_factor
from haelion_server.world.stats import attributes
from haelion_server.world.world import World
from test_combat import FixedRng, HIT, mob, setup, tick
from test_persist import db, make_char  # noqa: F401 (db is a fixture)
from test_world import FakeSession, char


@pytest.fixture
def cw():
    w = World(DATA, rng=FixedRng())
    w.ai.tick = lambda t: None
    return w


def kill(w, s, m, *attackers):
    m.hp, m.defense = 1, 0
    for a in attackers:
        w.combat._apply(a, m, HIT)
    tick(w)


XP = DATA.mobs["skeleton_warrior"]["xp_reward"]


def events(s, kind):
    return [e for t, d in s.sent if t == "ev" for e in d["list"] if e["k"] == kind]


def test_kill_awards_xp_and_events(cw):
    s, p = setup(cw)
    kill(cw, s, mob(cw, 1.0, 0.0), p)
    assert p.xp == XP and p.level == 1
    assert events(s, "xp") == [{"k": "xp", "amt": XP, "xp": XP, "xp_next": DATA.xp_to_next(1)}]


def test_all_damagers_get_full_xp_and_non_damagers_none(cw):
    s1, p1 = setup(cw, cid=1)
    s2, p2 = setup(cw, cid=2)
    s3, p3 = setup(cw, cid=3)
    kill(cw, s1, mob(cw, 1.0, 0.0), p1, p2)
    assert (p1.xp, p2.xp, p3.xp) == (XP, XP, 0)


def test_no_xp_for_player_death(cw):
    s1, p1 = setup(cw, cid=1)
    s2, p2 = setup(cw, cid=2)
    p2.hp = 1
    cw.combat._apply(p1, p2, HIT)
    tick(cw)
    assert p1.xp == 0 and not events(s1, "xp")


@pytest.mark.parametrize("plvl,expect", [(1, 1.0), (5, 1.0), (6, 0.9), (10, 0.5), (15, 0.1), (60, 0.1)])
def test_level_difference_scaling(cw, plvl, expect):
    assert xp_factor(cw, plvl, 3) == pytest.approx(expect)


def test_scaled_xp_applied(cw):
    s, p = setup(cw)
    p.level = 10
    kill(cw, s, mob(cw, 1.0, 0.0), p)
    assert p.xp == XP // 2


def test_multi_level_up_heals_and_emits(cw):
    s, p = setup(cw)
    p.hp = 5
    need = DATA.xp_to_next(1) + DATA.xp_to_next(2)
    grant_xp(cw, cw.combat, p, need + 7)
    tick(cw)
    assert (p.level, p.xp, p.free_points) == (3, 7, 4)
    assert p.hp == p.hp_max
    assert events(s, "level") == [{"k": "level", "id": p.id, "level": 3}]
    st = events(s, "stats")[-1]
    assert st["attributes"] == attributes(DATA, "warrior", 3) and st["free_points"] == 4
    assert st["hp_max"] == p.hp_max == st["derived"]["hp"]
    assert st["derived"]["hp"] > 150


def test_level_cap_discards_excess(cw):
    s, p = setup(cw)
    p.level = 59
    grant_xp(cw, cw.combat, p, 10 ** 9)
    assert (p.level, p.xp, p.free_points) == (60, 0, 2)
    grant_xp(cw, cw.combat, p, 500)
    assert (p.level, p.xp) == (60, 0)
    tick(cw)
    assert events(s, "xp")[-1]["xp_next"] == 0


@pytest.mark.parametrize("cls", ["warrior", "ranger", "cleric"])
def test_growth_deterministic_sums_exact_and_monotonic(cls):
    prev = attributes(DATA, cls, 1)
    base = sum(prev.values())
    for lvl in range(2, 61):
        cur = attributes(DATA, cls, lvl)
        assert sum(cur.values()) - sum(prev.values()) == 3
        assert all(cur[a] >= prev[a] for a in cur)
        prev = cur
    assert sum(prev.values()) == base + 59 * 3
    assert attributes(DATA, cls, 37) == attributes(DATA, cls, 37)


def test_char_state_has_progression_fields(cw):
    p, state = cw.enter(FakeSession(), {**char(1), "level": 4, "xp": 30, "free_points": 6, "alloc_str": 2})
    assert (state["xp"], state["xp_next"], state["free_points"]) == (30, DATA.xp_to_next(4), 6)
    assert state["attributes"] == attributes(DATA, "warrior", 4, {"str": 2, "dex": 0, "int": 0, "vit": 0})


async def test_persistence_round_trip(db):
    w = World(DATA)
    per = Persistence(db, w)
    c = await make_char(db, 1)
    s = FakeSession()
    p, _ = w.enter(s, c)
    p.level, p.xp, p.free_points, p.alloc = 5, 42, 3, {"str": 4, "dex": 0, "int": 1, "vit": 2}
    await per.save([w.leave(s)])
    saved = await db.run(repo.get_character, c["id"])
    p2, st = w.enter(FakeSession(), saved)
    assert (p2.level, p2.xp, p2.free_points, p2.alloc) == (5, 42, 3, {"str": 4, "dex": 0, "int": 1, "vit": 2})
    assert st["attributes"] == attributes(DATA, "warrior", 5, p2.alloc)
    assert p2.hp_max == st["hp_max"] == st["derived"]["hp"]

