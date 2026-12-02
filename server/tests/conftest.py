import asyncio
import dataclasses
import json
from pathlib import Path

import pytest
import pytest_asyncio
from websockets.asyncio.client import connect

from haelion_server.config import Config
from haelion_server.data import load_game_data
from haelion_server.db import Database
from haelion_server.game_loop import GameLoop
from haelion_server.net.server import start_server
from haelion_server.world import npcs
from haelion_server.world.realm import Realm
from haelion_server.world.world import World

DATA = load_game_data(Path(__file__).resolve().parents[2] / "shared" / "data")


@pytest.fixture
def world():
    return World(DATA)


@pytest.fixture
def city():
    return World(DATA, "haelion_city")


@pytest.fixture
def realm():
    return Realm(DATA)


def as_city(world):
    """Turn a standalone greenvale World into a selling/enhancing spot: a test NPC with every service stands on its spawn."""
    world.region = dataclasses.replace(world.region, city_zone=(*world.region.spawn, 15.0))
    npcs.spawn(world, "test_npc", {"name": "Test", "pos": world.region.spawn, "yaw": 0.0, "model": "npc_merchant",
                                   "roles": ["vendor", "enhancer", "trainer"], "stock": []})
    return world


def move_to(realm, p, rid, x, z):
    """Put a player into another region at (x, z); returns the destination World."""
    dst = realm.worlds[rid]
    realm._relocate(p, dst, x, z, 0.0)
    return dst


@pytest_asyncio.fixture
async def url(tmp_path, realm):
    db = Database(str(tmp_path / "t.db"))
    server = await start_server(Config(host="127.0.0.1", port=0, max_message_bytes=1024), db, realm)
    loop = GameLoop(20)
    loop.add_system(realm.tick)
    task = asyncio.create_task(loop.run())
    port = server.sockets[0].getsockname()[1]
    yield f"ws://127.0.0.1:{port}"
    loop.stop()
    await task
    server.close()
    await server.wait_closed()
    db.close()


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
