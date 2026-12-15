import asyncio
import dataclasses
import json
import random
from pathlib import Path
from types import MappingProxyType

import pytest
import pytest_asyncio
from websockets.asyncio.client import connect

from haelion_server.combat.system import Combat
from haelion_server.config import Config
from haelion_server.data import load_game_data
from haelion_server.db import Database
from haelion_server.game_loop import GameLoop
from haelion_server.net.server import start_server
from haelion_server.world import npcs
from haelion_server.world.realm import Realm
from haelion_server.world.region import Region
from haelion_server.world.world import World

ROOT = Path(__file__).resolve().parents[2]
DATA = load_game_data(ROOT / "shared" / "data")
FEATURES = json.loads((ROOT / "shared" / "world" / "haelion" / "features.json").read_text(encoding="utf-8"))
POIS = {p["id"]: p for p in FEATURES["pois"]}
# the same data with a haelion start: mechanics tests that use the haelion map (zones, weather, travel, arena) pin it here
HAELION = dataclasses.replace(DATA, balance=MappingProxyType(
    {**DATA.balance, "world": MappingProxyType({**DATA.balance["world"], "start_region": "haelion"})}))


@pytest.fixture(autouse=True)
def no_hp_regen(request, monkeypatch):
    """Exact-hp assertions stay exact: the regeneration (S-065) only runs in test_hp_regen.py."""
    if request.module.__name__ != "test_hp_regen":
        monkeypatch.setattr(World, "_regen_hp", lambda self, p: None)


@pytest.fixture(autouse=True)
def seeded_combat_rng(monkeypatch):
    """Dodge and crit rolls are random in production; seeding them keeps a 3% miss from flaking a test."""
    init = Combat.__init__

    def seeded(self, world, rng=None):
        init(self, world, rng or random.Random(7))

    monkeypatch.setattr(Combat, "__init__", seeded)


def poi(pid):
    """Position (x, z) of a point of interest of the haelion map (shared/world/haelion/features.json)."""
    return tuple(POIS[pid]["pos"])


def near(pid, dx=0.0, dz=0.0):
    """A spot next to a POI."""
    x, z = poi(pid)
    return x + dx, z + dz


# an empty 400 m square without terrain, zones or mobs: tests of combat, AI and movement mechanics that need no map
FLAT = {"id": "flat", "bounds": {"min": [-200, -200], "max": [200, 200]}, "spawn": [0, 0], "respawn": [0, 0],
        "obstacles": [], "mob_spawns": []}


def flat(world):
    """Swap the map of `world` for FLAT (its mobs stay; tests place them)."""
    world.region = Region.from_data(FLAT)
    return world


# a quiet spot in Greenvale: no mob group within 100 m, level band 3-6 or lower
WILD = (700.0, 1180.0)


@pytest.fixture
def world():
    return World(DATA)


@pytest.fixture
def city():
    return World(DATA, "haelion")


@pytest.fixture
def realm():
    return Realm(DATA)


def as_city(world):
    """A test NPC with every service stands on the world's spawn (the city), for selling and enhancing."""
    npcs.spawn(world, "test_npc", {"name": "Test", "pos": world.region.spawn, "yaw": 0.0, "model": "npc_merchant",
                                   "roles": ["vendor", "enhancer", "trainer"], "stock": []})
    return world


def move_to(realm, p, rid, x, z):
    """Put a player into another region at (x, z); returns the destination World."""
    dst = realm.worlds[rid]
    realm._relocate(p, dst, x, z, 0.0)
    return dst


async def _serve(tmp_path, realm, **cfg):
    db = Database(str(tmp_path / "t.db"))
    loop = GameLoop(20)
    server = await start_server(Config(host="127.0.0.1", port=0, max_message_bytes=1024, **cfg), db, realm,
                                loop_stats=loop.stats)
    loop.add_system(realm.tick)
    task = asyncio.create_task(loop.run())
    yield f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}"
    loop.stop()
    await task
    server.close()
    await server.wait_closed()
    db.close()


@pytest_asyncio.fixture
async def url(tmp_path, realm):
    async for u in _serve(tmp_path, realm):
        yield u


@pytest_asyncio.fixture
async def cheat_url(tmp_path, realm):
    async for u in _serve(tmp_path, realm, dev_cheats=True):
        yield u


@pytest_asyncio.fixture
async def haelion_cheat_url(tmp_path):
    async for u in _serve(tmp_path, Realm(HAELION), dev_cheats=True):
        yield u


@pytest_asyncio.fixture
async def ws(url):
    async with connect(url) as conn:
        yield conn


async def rpc(ws, t, d=None, rid=None):
    msg = {"t": t, "d": d or {}}
    if rid is not None:
        msg["rid"] = rid
    await ws.send(json.dumps(msg))
    return json.loads(await ws.recv())


async def recv_until(ws, pred, timeout=3.0):
    async def loop():
        while True:
            msg = json.loads(await ws.recv())
            if pred(msg):
                return msg

    return await asyncio.wait_for(loop(), timeout)


async def join(ws, user, name, char_class="warrior"):
    """Register, create a character and enter the world; returns the world_enter message."""
    await rpc(ws, "register", {"user": user, "pass": "password123"})
    created = await rpc(ws, "char_create", {"name": name, "class": char_class})
    await ws.send(json.dumps({"t": "enter_world", "d": {"char_id": created["d"]["char"]["id"]}}))
    return await recv_until(ws, lambda m: m["t"] in ("world_enter", "error"))
