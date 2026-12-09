"""W-004: facing follows movement, strafe keeps the aim, an action snaps to the target and roots (D-31, D-32)."""
import math

import pytest

from conftest import DATA, flat
from haelion_server.world.world import World
from test_world import join

ROOT_TICKS = 4  # balance combat.action_root_ms 200 at 20 Hz
SPOT = (0, 60)  # open ground


@pytest.fixture
def world():
    return flat(World(DATA))


def feed(world, p, seq, move, yaw=0.0, act=None, target=None, strafe=False):
    world.queue_input(p, seq, move, yaw, act, target, strafe)
    world.tick(world.tick_no + 1)


def test_facing_follows_movement_not_aim(world):
    _, p, _ = join(world, pos=SPOT)
    feed(world, p, 1, (1.0, 0.0), yaw=2.5)
    assert p.yaw == pytest.approx(math.pi / 2) and p.state == "move"
    feed(world, p, 2, (0.0, -1.0), yaw=2.5)
    assert p.yaw == pytest.approx(math.pi) or p.yaw == pytest.approx(-math.pi)


def test_idle_keeps_facing(world):
    _, p, _ = join(world, pos=SPOT)
    feed(world, p, 1, (1.0, 0.0))
    feed(world, p, 2, (0.0, 0.0), yaw=-1.0)
    assert p.yaw == pytest.approx(math.pi / 2) and p.state == "idle"


def test_strafe_keeps_the_aim_while_moving(world):
    _, p, _ = join(world, pos=SPOT)
    x0 = p.x
    feed(world, p, 1, (1.0, 0.0), yaw=1.0, strafe=True)
    assert p.yaw == pytest.approx(1.0) and p.x > x0


def test_action_snaps_to_target_and_slows_then_movement_resumes(world):
    s, p, _ = join(world, pos=SPOT)
    feed(world, p, 1, (0.0, 0.0), act="attack", target=(SPOT[0] + 3, SPOT[1]))
    assert p.yaw == pytest.approx(math.pi / 2) and p.state == "attack"
    z0 = p.z
    for i in range(ROOT_TICKS):
        feed(world, p, 2 + i, (0.0, 1.0))
        assert p.z > z0 and p.ack == 2 + i and p.yaw == pytest.approx(math.pi / 2) and p.state == "attack"
        z0 = p.z
    feed(world, p, 2 + ROOT_TICKS, (0.0, 1.0))
    assert p.z > z0 and p.yaw == pytest.approx(0.0) and p.state == "move"


def test_action_without_target_goes_along_the_aim(world):
    _, p, _ = join(world, pos=SPOT)
    feed(world, p, 1, (0.0, 0.0), yaw=-math.pi / 2, act="attack")
    assert p.yaw == pytest.approx(-math.pi / 2)


def test_cooldown_attack_does_not_snap_or_slow(world):
    _, p, _ = join(world, pos=SPOT)
    feed(world, p, 1, (0.0, 0.0), act="attack", target=(SPOT[0] + 3, SPOT[1]))
    p.slow_until = 0
    feed(world, p, 2, (1.0, 0.0), yaw=0.0, act="attack", target=(SPOT[0], SPOT[1] + 3))
    assert p.yaw == pytest.approx(math.pi / 2) and p.slow_until == 0


def test_mob_faces_its_walk_and_roots_on_attack(world):
    _, p, _ = join(world, pos=SPOT)
    m = next(e for e in world.mobs if e.state != "dead")
    m.x, m.z, m.ai = SPOT[0] + 6, SPOT[1], "idle"
    m.home, m.spawn = (m.x, m.z), {"pos": [m.x, m.z], "radius": 1.0}
    world.grid.update(m.id, m.x, m.z)
    m.threat[p.id] = 1.0
    world.tick(world.tick_no + 1)
    assert m.state == "move" and m.yaw == pytest.approx(-math.pi / 2, abs=0.8) and m.x < SPOT[0] + 6
    world.combat.attack(m, p)
    assert m.yaw == pytest.approx(math.atan2(p.x - m.x, p.z - m.z)) and m.root_until == world.tick_no + ROOT_TICKS + 1
    x = m.x
    m.x, m.z = p.x + 4, p.z
    world.ai._walk(m, p.x, p.z, 4.0, steer=False)
    assert m.x == p.x + 4 and x != m.x
