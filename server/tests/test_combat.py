import asyncio
import dataclasses
import json
import math

import pytest
from websockets.asyncio.client import connect

from conftest import DATA, flat, join as ws_join, move_to, recv_until, rpc
from haelion_server.combat.damage import roll_damage
from haelion_server.world.world import World
from test_world import FakeSession, char

CFG = DATA.balance["damage"]
HIT = {"skill_pct": 1.0, "effects": []}
HP = DATA.mobs["skeleton_warrior"]["hp"]


class FixedRng:
    def __init__(self, roll=0.99, variance=1.0):
        self.roll, self.variance = roll, variance

    def random(self):
        return self.roll

    def uniform(self, a, b):
        return self.variance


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


def do(world, p, act=None, target=None, move=(0, 0)):
    world.queue_input(p, p.last_queued_seq + 1, move, 0.0, act, target)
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


def test_basic_attack_hits_and_emits_events(cw):
    s, p = setup(cw)
    m = mob(cw, 1.5, 0)
    do(cw, p, "attack", [2, 0])
    assert m.hp == HP - 14 and p.state == "attack"
    assert evs(s, "dmg") == [{"k": "dmg", "src": p.id, "dst": m.id, "amt": 14, "crit": False}]
    assert evs(s, "cast")[0]["ab"] == "attack" and evs(s, "cast")[0]["target"] == [2.0, 0.0]


def test_crit_uses_derived_crit_chance(cw):
    cw.combat.rng = FixedRng(roll=0.0)
    s, p = setup(cw)
    mob(cw, 1.5, 0)
    do(cw, p, "attack", [2, 0])
    assert evs(s, "dmg")[0]["crit"] is True and evs(s, "dmg")[0]["amt"] == 21


def test_attack_interval(cw):
    s, p = setup(cw)
    m = mob(cw, 1.5, 0)
    do(cw, p, "attack", [2, 0])
    for _ in range(15):
        do(cw, p, "attack", [2, 0])
    assert m.hp == HP - 14
    do(cw, p, "attack", [2, 0])
    assert m.hp == HP - 28


def test_range_clamp_melee_and_circle(cw):
    s, p = setup(cw)
    near, far = mob(cw, 1.5, 0), mob(cw, 3.2, 0, 1)
    do(cw, p, "attack", [50, 0])
    assert near.hp < HP and far.hp == HP
    assert evs(s, "cast")[0]["target"] == [2.5, 0.0]

    s2, r = setup(cw, "ranger", 2)
    inside, outside = mob(cw, 15, 0, 2), mob(cw, 20.0, 0, 3)
    do(cw, r, "ab2", [30, 0])
    assert evs(s2, "cast")[0]["target"] == [15.0, 0.0]
    tick(cw, 12)
    assert inside.hp < HP and outside.hp == HP


def test_no_target_uses_facing(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 1.5)
    do(cw, p, "attack", None)
    assert m.hp < HP


def test_cooldown_enforced_and_reported(cw):
    s, p = setup(cw)
    mob(cw, 1.5, 0)
    do(cw, p, "ab1", [2, 0])
    cd = evs(s, "cd")
    assert cd == [{"k": "cd", "ab": "shield_bash", "ready_tick": cw.tick_no + 160}]
    tick(cw, 6)
    n = len(evs(s, "cast"))
    do(cw, p, "ab1", [2, 0])
    assert len(evs(s, "cast")) == n
    tick(cw, cd[0]["ready_tick"] - cw.tick_no - 1)
    do(cw, p, "ab1", [2, 0])
    assert len(evs(s, "cast")) == n + 1


def test_unknown_slot_ignored(cw):
    s, p = setup(cw)
    do(cw, p, "ab5", [2, 0])
    assert not evs(s, "cast")


def test_cast_roots_then_resolves_and_stuns(cw):
    s, p = setup(cw)
    m = mob(cw, 1.5, 0)
    do(cw, p, "ab1", [2, 0])
    assert p.state == "cast" and m.hp == HP
    for _ in range(3):
        do(cw, p, None, None, (0, 1))
    assert (p.x, p.z) == (0.0, 0.0) and m.hp == HP
    do(cw, p, None, None, (0, 1))
    assert m.hp == HP - round(25 * 1.2 * 10 / 18) and cw.tick_no < m.stun_until
    do(cw, p, None, None, (0, 1))
    assert p.z > 0


def test_melee_arc_angle(cw):
    s, p = setup(cw)
    front, side, behind = mob(cw, 2.0, 1.0), mob(cw, 0.0, 2.4, 1), mob(cw, -1.0, 0.0, 2)
    do(cw, p, "ab2", [2, 0])
    tick(cw, 6)
    assert front.hp < HP and side.hp == HP and behind.hp == HP


def test_heal_circle_heals_players_only(cw):
    s, p = setup(cw, "cleric")
    p.hp = 10
    m = mob(cw, 1.0, 0)
    do(cw, p, "ab2", [0.5, 0])
    tick(cw, 12)
    assert p.hp == 10 + round(p.hp_max * 0.25) and m.hp == HP
    assert evs(s, "heal")[0]["amt"] == round(p.hp_max * 0.25)


def test_self_shape_heals_caster(cw):
    s, p = setup(cw)
    p.hp = 1
    cw.combat._resolve(p, {"shape": "self", "heal_pct": 0.5, "effects": []}, (0, 0, 0, 1))
    assert p.hp == 1 + round(p.hp_max * 0.5)


def test_circle_knockback_displaces_with_collision(cw):
    s, r = setup(cw, "ranger")
    m = mob(cw, 10, 0)
    add_circle(cw, 11.0, 0, 0.3)
    do(cw, r, "ab2", [10, 0])
    tick(cw, 12)
    assert m.hp < HP and 10 < m.x < 10.6


def test_projectile_hits_first_enemy_only(cw):
    s, r = setup(cw, "ranger")
    first, second = mob(cw, 10, 0), mob(cw, 12, 0, 1)
    do(cw, r, "attack", [10, 0])
    assert first.hp == HP and len(cw.combat.projectiles) == 1
    tick(cw, 15)
    assert first.hp < HP and second.hp == HP and not cw.combat.projectiles


def test_projectile_range_and_miss(cw):
    s, r = setup(cw, "ranger")
    m = mob(cw, 25, 0)
    do(cw, r, "attack", [25, 0])
    tick(cw, 30)
    assert m.hp == HP and not cw.combat.projectiles


def test_projectile_blocked_by_obstacle(cw):
    s, r = setup(cw, "ranger")
    m = mob(cw, 10, 0)
    add_circle(cw, 5, 0, 1.0)
    do(cw, r, "attack", [10, 0])
    tick(cw, 15)
    assert m.hp == HP and not cw.combat.projectiles


def test_dodge_moves_with_iframes_and_state(cw):
    s, p = setup(cw)
    attacker = mob(cw, 20, 20)
    do(cw, p, "dodge", None, (1, 0))
    assert p.state == "dodge"
    cw.combat._apply(attacker, p, HIT)
    assert p.hp == p.hp_max
    tick(cw, 4)
    cw.combat._apply(attacker, p, HIT)
    assert p.hp == p.hp_max
    tick(cw, 3)
    assert p.state == "idle" and p.x == pytest.approx(4.0)
    cw.combat._apply(attacker, p, HIT)
    assert p.hp < p.hp_max
    assert evs(s, "cd")[0]["ab"] == "dodge" and evs(s, "cd")[0]["charges"] == 1


def test_dodge_faces_when_no_move_and_collides(cw):
    s, p = setup(cw)
    add_circle(cw, 0, 3.0, 0.5)
    do(cw, p, "dodge")
    tick(cw, 8)
    assert 0 < p.z < 2.2 and abs(p.x) < 1e-6


def test_dodge_charges_and_recharge(cw):
    s, p = setup(cw)
    start = cw.tick_no + 1
    for _ in range(2):
        do(cw, p, "dodge", None, (1, 0))
        assert p.state == "dodge"
        tick(cw, 8)
    do(cw, p, "dodge", None, (1, 0))
    assert p.state != "dodge"
    tick(cw, start + 80 - cw.tick_no - 1)
    do(cw, p, "dodge", None, (1, 0))
    assert p.state == "dodge"


def test_dodge_not_allowed_while_casting_or_stunned(cw):
    s, p = setup(cw)
    mob(cw, 1.5, 0)
    do(cw, p, "ab1", [2, 0])
    do(cw, p, "dodge", None, (1, 0))
    assert p.state == "cast" and p.dodge is None
    tick(cw, 4)
    cw.combat._apply(mob(cw, 20, 20, 1), p, {"skill_pct": 0.1, "effects": [{"type": "stun", "duration_s": 1.5}]})
    do(cw, p, "dodge", None, (1, 0))
    assert p.dodge is None


def test_stun_blocks_move_and_actions(cw):
    s, p = setup(cw)
    m = mob(cw, 1.5, 0)
    cw.combat._apply(mob(cw, 20, 20, 1), p, {"skill_pct": 0.1, "effects": [{"type": "stun", "duration_s": 1.5}]})
    for _ in range(29):
        do(cw, p, "attack", [2, 0], (0, 1))
    assert m.hp == HP and (p.x, p.z) == (0.0, 0.0)
    do(cw, p, "attack", [2, 0], (0, 1))
    assert m.hp < HP and p.z > 0


def test_player_death_and_respawn_timing(cw):
    s, p = setup(cw)
    killer = mob(cw, 20, 20)
    p.hp = 1
    cw.combat._apply(killer, p, HIT)
    died = cw.tick_no
    assert p.state == "dead" and p.hp == 0
    for _ in range(50):
        do(cw, p, "attack", [2, 0], (1, 0))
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
    do(cw, p, "attack", [2, 0])
    died = cw.tick_no
    assert m.state == "dead" and any(e["id"] == m.id for e in evs(s, "death"))
    tick(cw, 39)
    assert m.id in cw.grid._where
    tick(cw)
    assert m.id not in cw.grid._where
    assert any(m.id in d["gone"] for t, d in s.sent if t == "snap")
    do(cw, p, "attack", [2, 0])
    assert m.state == "dead"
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
    mob(cw, 1.5, 0)
    do(cw, p, "attack", [2, 0])
    assert evs(s, "dmg") and not evs(far, "dmg")


async def test_ws_invalid_act_rejected(ws):
    await ws_join(ws, "alice", "Hero")
    for bad in ({"act": "nuke"}, {"act": 5}, {"target": [1]}, {"target": "x"}):
        await ws.send(json.dumps({"t": "input", "d": {"seq": 1, "move": [0, 0], "yaw": 0, **bad}}))
        assert (await recv_until(ws, lambda m: m["t"] == "error"))["d"]["code"] == "INVALID_INPUT"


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
                await ws.send(json.dumps({"t": "input", "d": {"seq": seq, "move": [0, 0], "yaw": 0,
                                                              "act": "attack", "target": [m.x, m.z]}}))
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
