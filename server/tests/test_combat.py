import asyncio
import dataclasses
import json
import math

import pytest
from websockets.asyncio.client import connect

from conftest import DATA, flat, join as ws_join, move_to, recv_until
from haelion_server.combat.damage import roll_damage
from haelion_server.world.world import World
from test_world import FakeSession, char

CFG = DATA.balance["damage"]
HIT = {"shape": "target", "skill_pct": 1.0, "effects": []}
HP = DATA.mobs["skeleton_warrior"]["hp"]
WINDUP = 5  # ticks: balance.combat.windup_melee_s 0.25 s


class FixedRng:
    def __init__(self, roll=0.99, variance=1.0):
        self.roll, self.variance = roll, variance

    def random(self):
        return self.roll

    def uniform(self, a, b):
        return self.variance


class SeqRng:
    """`random()` returns the given values in order (then 0.99: no miss, no crit); variance is 1."""

    def __init__(self, *rolls):
        self.rolls = list(rolls)

    def random(self):
        return self.rolls.pop(0) if self.rolls else 0.99

    def uniform(self, a, b):
        return 1.0


@pytest.fixture
def cw():
    w = flat(World(DATA, rng=FixedRng()))
    w.ai.tick = lambda t: None
    return w


def place(world, e, x, z):
    e.x, e.z = x, z
    world.grid.update(e.id, x, z)
    e.refresh_sig()


def setup(world, cls="warrior", cid=1):
    s = FakeSession()
    p, _ = world.enter(s, char(cid, cls))
    place(world, p, 0.0, 0.0)
    return s, p


def mob(world, x, z, i=0):
    m = [e for e in world.entities.values() if e.kind == "mob"][i]
    place(world, m, x, z)
    m.home, m.spawn = (x, z), {"pos": [x, z], "radius": 1.0}
    return m


def tick(world, n=1):
    for _ in range(n):
        world.tick(world.tick_no + 1)


def do(world, p, act=None, target=None, move=(0, 0), **kw):
    """One input then one tick. `target` is an entity to select (sticky); the camera yaw faces the selection."""
    sel = world.entities.get(target.id if target is not None else p.sel)
    yaw = kw.pop("yaw", math.atan2(sel.x - p.x, sel.z - p.z) if sel is not None else 0.0)
    if target is not None:
        kw["select"] = target.id
    world.queue_input(p, p.last_queued_seq + 1, move, yaw, act, **kw)
    tick(world)


def evs(s, kind):
    return [e for t, d in s.sent if t == "ev" for e in d["list"] if e["k"] == kind]


def add_circle(world, x, z, r):
    world.region = dataclasses.replace(world.region, circles=world.region.circles + ((x, z, r),))


def test_damage_formula_crit_and_floor():
    assert roll_damage(25, 1.0, 8, 1, 0.05, CFG, FixedRng(0.99, 1.0)) == (14, False)
    assert roll_damage(25, 1.0, 8, 1, 0.05, CFG, FixedRng(0.0, 1.0)) == (21, True)
    assert roll_damage(25, 2.0, 8, 1, 0.05, CFG, FixedRng(0.99, 1.1)) == (31, False)
    assert roll_damage(1, 0.1, 1000, 1, 0.0, CFG, FixedRng()) == (1, False)


def test_selecting_a_foe_starts_the_auto_attack_cast_then_hit(cw):
    s, p = setup(cw)
    m = mob(cw, 1.5, 0)
    do(cw, p, target=m)
    assert m.hp == HP and p.state == "attack"
    assert evs(s, "cast") == [{"k": "cast", "src": p.id, "ab": "attack", "dst": m.id, "windup_ms": 250}]
    tick(cw, WINDUP - 1)
    assert m.hp == HP and not evs(s, "dmg")
    tick(cw)
    assert m.hp == HP - 14
    assert evs(s, "dmg") == [{"k": "dmg", "src": p.id, "dst": m.id, "amt": 14, "crit": False, "ab": "attack"}]


def test_crit_uses_derived_crit_chance_and_a_crit_never_misses_nothing(cw):
    cw.combat.rng = SeqRng(0.99, 0.0)  # no miss, then crit
    s, p = setup(cw)
    m = mob(cw, 1.5, 0)
    do(cw, p, target=m)
    tick(cw, WINDUP)
    assert evs(s, "dmg")[0]["crit"] is True and evs(s, "dmg")[0]["amt"] == 21


def test_attack_interval(cw):
    s, p = setup(cw)
    m = mob(cw, 1.5, 0)
    gap = max(1, round(cw.combat.ticks(0.8) / p.atk_speed))
    do(cw, p, target=m)
    tick(cw, gap * 2 + WINDUP)
    assert len(evs(s, "cast")) == 3 and len(evs(s, "dmg")) == 3 and m.hp == HP - 14 * 3


def test_auto_attack_is_toggled_by_auto_and_selection(cw):
    s, p = setup(cw)
    m = mob(cw, 1.5, 0)
    do(cw, p, target=m, auto=False)
    tick(cw, 30)
    assert m.hp == HP and p.sel == m.id and not evs(s, "cast")
    do(cw, p, auto=True)
    tick(cw, WINDUP)
    assert m.hp < HP
    do(cw, p, move=(0, 0), select=None)
    n = len(evs(s, "cast"))
    tick(cw, 40)
    assert len(evs(s, "cast")) == n and p.sel == 0


def test_out_of_reach_pauses_then_resumes(cw):
    s, p = setup(cw)
    m = mob(cw, 4.0, 0)
    do(cw, p, target=m)
    assert p.pause == "range" and not evs(s, "cast")
    place(cw, m, 1.5, 0)
    tick(cw)
    assert p.pause is None and evs(s, "cast")


def test_cooldown_enforced_and_reported_with_a_deny(cw):
    s, p = setup(cw)
    m = mob(cw, 1.5, 0)
    do(cw, p, "ab1", m, auto=False)
    cd = evs(s, "cd")
    assert cd == [{"k": "cd", "ab": "shield_bash", "ready_tick": cw.tick_no + 160}]
    tick(cw, 6)
    n = len(evs(s, "cast"))
    do(cw, p, "ab1")
    assert len(evs(s, "cast")) == n and evs(s, "deny") == [{"k": "deny", "ab": "shield_bash", "why": "cd"}]
    tick(cw, cd[0]["ready_tick"] - cw.tick_no - 1)
    do(cw, p, "ab1")
    assert len(evs(s, "cast")) == n + 1


def test_unknown_slot_ignored(cw):
    s, p = setup(cw)
    m = mob(cw, 1.5, 0)
    do(cw, p, "ab6", m, auto=False)
    assert not evs(s, "cast") and not evs(s, "deny")


def test_cast_roots_then_resolves_and_stuns(cw):
    s, p = setup(cw)
    m = mob(cw, 1.5, 0)
    do(cw, p, "ab1", m, auto=False)
    assert p.state == "cast" and m.hp == HP
    for _ in range(3):
        do(cw, p, None, None, (0, 1))
    assert (p.x, p.z) == (0.0, 0.0) and m.hp == HP
    do(cw, p, None, None, (0, 1))
    assert m.hp == HP - round(25 * 1.2 * 10 / 18) and cw.tick_no < m.stun_until
    do(cw, p, None, None, (0, 1))
    assert p.z > 0


def test_cleave_hits_the_targets_neighbours_not_distant_mobs(cw):
    s, p = setup(cw)
    centre, near, far = mob(cw, 2.0, 0), mob(cw, 2.0, 2.0, 1), mob(cw, 2.0, 6.0, 2)
    do(cw, p, "ab2", centre, auto=False)
    tick(cw, 6)
    assert centre.hp < HP and near.hp < HP and far.hp == HP


def test_heal_circle_with_no_friendly_selected_heals_the_caster_only(cw):
    s, p = setup(cw, "mage")
    p.hp = 10
    m = mob(cw, 1.0, 0)
    do(cw, p, "ab2", m, auto=False)
    tick(cw, 12)
    assert p.hp == 10 + round(p.hp_max * 0.25) and m.hp == HP
    assert evs(s, "heal")[0]["amt"] == round(p.hp_max * 0.25)


def test_circle_knockback_displaces_with_collision(cw):
    s, r = setup(cw, "ranger")
    m = mob(cw, 10, 0)
    add_circle(cw, 11.0, 0, 0.3)
    do(cw, r, "ab2", m, auto=False)
    tick(cw, 14)
    assert m.hp < HP and 10 < m.x < 10.6


def test_stun_blocks_move_and_actions(cw):
    s, p = setup(cw)
    m = mob(cw, 1.5, 0)
    cw.combat._apply(mob(cw, 20, 20, 1), p, {"skill_pct": 0.1, "effects": [{"type": "stun", "duration_s": 1.5}]})
    for _ in range(29):
        do(cw, p, "ab1", m, (0, 1))
    assert m.hp == HP and (p.x, p.z) == (0.0, 0.0) and p.sel == m.id
    do(cw, p, "ab1", None, (0, 1))
    assert p.z > 0
    tick(cw, 10)
    assert m.hp < HP


def test_player_death_and_respawn_timing(cw):
    s, p = setup(cw)
    killer = mob(cw, 20, 20)
    p.hp = 1
    p.sel = killer.id
    cw.combat._apply(killer, p, HIT)
    died = cw.tick_no
    assert p.state == "dead" and p.hp == 0 and p.sel == 0
    for _ in range(50):
        do(cw, p, "ab1", None, (1, 0))
    assert p.x == 0.0 and p.state == "dead" and evs(s, "death") == [{"k": "death", "id": p.id}]
    tick(cw, died + 99 - cw.tick_no)
    assert p.state == "dead"
    tick(cw)
    assert p.state == "idle" and p.hp == p.hp_max and (p.x, p.z) == cw.region.respawn
    assert evs(s, "respawn") == [{"k": "respawn", "id": p.id, "pos": list(cw.region.respawn)}]
    do(cw, p, None, None, (1, 0))
    assert p.x > 0


def test_mob_death_despawn_and_respawn(cw):
    s, p = setup(cw)
    m = mob(cw, 1.5, 0)
    m.hp = 1
    do(cw, p, target=m)
    tick(cw, WINDUP)
    died = cw.tick_no
    assert m.state == "dead" and any(e["id"] == m.id for e in evs(s, "death")) and p.sel == 0
    tick(cw, 39)
    assert m.id in cw.grid._where
    tick(cw)
    assert m.id not in cw.grid._where
    assert any(m.id in d["gone"] for t, d in s.sent if t == "snap")
    tick(cw, died + 600 - cw.tick_no - 1)
    assert m.state == "dead"
    place(cw, p, *m.spawn["pos"])
    tick(cw)
    assert m.state == "idle" and m.hp == HP and m.id in cw.grid._where
    assert any(e["id"] == m.id for e in evs(s, "respawn"))


def test_events_only_within_aoi(cw):
    s, p = setup(cw)
    far = FakeSession()
    q, _ = cw.enter(far, char(2))
    place(cw, q, 50, 50)
    m = mob(cw, 1.5, 0)
    do(cw, p, target=m)
    tick(cw, WINDUP)
    assert evs(s, "dmg") and not evs(far, "dmg")


async def test_ws_invalid_input_rejected(ws):
    await ws_join(ws, "alice", "Hero")
    for bad in ({"act": "nuke"}, {"act": 5}, {"act": "attack"}, {"act": "dodge"}, {"act": "ab9"}, {"select": "x"},
                {"select": True}, {"select": -1}, {"select": 1.5}, {"auto": 1}):
        await ws.send(json.dumps({"t": "input", "d": {"seq": 1, "move": [0, 0], "yaw": 0, **bad}}))
        assert (await recv_until(ws, lambda m: m["t"] == "error"))["d"]["code"] == "INVALID_INPUT", bad


async def test_ws_player_kills_skeleton(url, realm):
    async with connect(url) as ws:
        await ws_join(ws, "alice", "Hero")
        p = realm.all_players()[0]
        world = move_to(realm, p, "haelion", 0.0, 0.0)
        you = p.id
        m = next(e for e in world.entities.values() if e.kind == "mob")
        m.hp = 20
        place(world, p, m.x - 1.0, m.z)

        async def attack():
            seq = 1
            while True:
                await ws.send(json.dumps({"t": "input", "d": {"seq": seq, "move": [0, 0], "yaw": math.pi / 2,
                                                              "select": m.id}}))
                seq += 1
                await asyncio.sleep(0.05)

        sender = asyncio.create_task(attack())
        seen = []
        try:
            await recv_until(ws, lambda msg: msg["t"] == "ev" and not seen.extend(msg["d"]["list"])
                             and any(e["k"] == "death" for e in seen), timeout=5.0)
        finally:
            sender.cancel()
        assert any(e["k"] == "dmg" and e["src"] == you and e["dst"] == m.id for e in seen)
        assert {"k": "death", "id": m.id} in seen and m.state == "dead"
