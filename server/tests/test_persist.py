import asyncio
import json
import os
import signal
import socket
import sqlite3
import subprocess
import sys

import pytest
import pytest_asyncio
from websockets.asyncio.client import connect

from conftest import DATA, join as ws_join, recv_until, rpc
from haelion_server.db import Database
from haelion_server.db import repository as repo
from haelion_server.persist import Persistence
from haelion_server.world.world import World
from test_world import FakeSession, char

PERSIST_DB = "persist.db"


@pytest_asyncio.fixture
async def db(tmp_path):
    d = Database(str(tmp_path / PERSIST_DB))
    yield d
    d.close()


async def make_char(db, n, cls="warrior"):
    acc = await db.run(repo.create_account, f"user{n}", "x")
    return await db.run(repo.create_character, acc, f"Hero{n}", cls, 4)


async def row(db, cid):
    return await db.run(repo.get_character, cid)


async def test_fresh_character_spawns_at_spawn_with_full_hp(db):
    w = World(DATA)
    p, st = w.enter(FakeSession(), await make_char(db, 1))
    assert (p.x, p.z) == tuple(w.region.spawn) and p.hp == p.hp_max == st["hp_max"]


async def test_save_on_leave_and_restore(db):
    w, per = World(DATA), None
    per = Persistence(db, w)
    c = await make_char(db, 1)
    s = FakeSession()
    p, _ = w.enter(s, c)
    p.x, p.z, p.yaw, p.hp = 12.5, -3.25, 1.2, 77
    await per.save([w.leave(s)])
    saved = await row(db, c["id"])
    assert (saved["pos_x"], saved["pos_z"], saved["hp"], saved["entered"]) == (12.5, -3.25, 77, 1)
    p2, st = w.enter(FakeSession(), saved)
    assert (p2.x, p2.z, p2.hp) == (12.5, -3.25, 77) and st["pos"] == [12.5, -3.25] and st["hp"] == 77


async def test_save_on_ws_disconnect_and_restore(url):
    async with connect(url) as a:
        await ws_join(a, "alice", "Hero")
        for i in range(6):
            await a.send(json.dumps({"t": "input", "d": {"seq": i + 1, "move": [1, 0], "yaw": 0}}))
            await asyncio.sleep(0.05)
        await asyncio.sleep(0.2)
    async with connect(url) as b:
        await rpc(b, "login", {"user": "alice", "pass": "password123"})
        cid = (await rpc(b, "char_list"))["d"]["chars"][0]["id"]
        for _ in range(40):
            await b.send(json.dumps({"t": "enter_world", "d": {"char_id": cid}}))
            msg = await recv_until(b, lambda m: m["t"] in ("world_enter", "error"))
            if msg["t"] == "world_enter":
                break
            await asyncio.sleep(0.05)
        assert msg["t"] == "world_enter" and msg["d"]["self"]["pos"][0] > 0.5


async def test_periodic_batch_only_dirty(db, monkeypatch):
    w = World(DATA)
    per = Persistence(db, w, interval_s=1.0)
    chars = [await make_char(db, i) for i in range(3)]
    ps = [w.enter(FakeSession(), c)[0] for c in chars]
    calls = []
    real = db.run

    async def spy(fn, *a, **k):
        calls.append((fn, a))
        return await real(fn, *a, **k)

    monkeypatch.setattr(db, "run", spy)
    per.tick(19)
    assert not per._tasks
    per.tick(20)
    await asyncio.gather(*per._tasks)
    assert len(calls) == 1 and calls[0][0] is repo.save_characters and len(calls[0][1][0]) == 3
    per.tick(40)
    await asyncio.gather(*per._tasks)
    assert len(calls) == 1
    ps[1].x += 1
    per.tick(60)
    await asyncio.gather(*per._tasks)
    assert len(calls) == 2 and [r["char_id"] for r in calls[1][1][0]] == [chars[1]["id"]]
    assert (await row(db, chars[1]["id"]))["pos_x"] == ps[1].x


async def test_shutdown_flush_saves_everyone(db):
    w = World(DATA)
    per = Persistence(db, w)
    chars = [await make_char(db, i) for i in range(2)]
    for i, c in enumerate(chars):
        p, _ = w.enter(FakeSession(), c)
        p.x, p.hp = 5.0 + i, 10 + i
    await per.flush_all()
    for i, c in enumerate(chars):
        r = await row(db, c["id"])
        assert (r["pos_x"], r["hp"]) == (5.0 + i, 10 + i)


def entered(w, **kw):
    c = {**char(1), "entered": 1, "region": "greenvale", "pos_x": 10.0, "pos_z": 10.0, "yaw": 0.5, "hp": 40,
         "xp": 0, "last_city": "haelion_city", **kw}
    return w.enter(FakeSession(), c)[0]


def test_valid_saved_state_restored():
    p = entered(World(DATA))
    assert (p.x, p.z, p.yaw, p.hp) == (10.0, 10.0, 0.5, 40)


@pytest.mark.parametrize("bad", [{"pos_x": -20.0, "pos_z": 40.0}, {"pos_x": 100.0}, {"region": "elsewhere"}])
def test_invalid_saved_position_falls_back_to_spawn(bad):
    w = World(DATA)
    p = entered(w, **bad)
    assert (p.x, p.z) == tuple(w.region.spawn) and p.hp == 40


def test_dead_saved_character_respawns_full_hp():
    w = World(DATA)
    p = entered(w, hp=0)
    assert (p.x, p.z) == tuple(w.region.respawn) and p.hp == p.hp_max


def test_saved_hp_clamped_to_max():
    assert (p := entered(World(DATA), hp=10 ** 6)).hp == p.hp_max


def test_city_zone_updates_last_city():
    w = World(DATA, "haelion_city")
    p = entered(w, region="haelion_city", pos_x=0.0, pos_z=10.0)
    p.last_city = "elsewhere"
    w.tick(1)
    assert p.last_city == "haelion_city"


def test_unknown_or_non_city_last_city_falls_back_to_capital():
    for bad in ("elsewhere", "start", "greenvale"):
        assert entered(World(DATA), last_city=bad).last_city == "haelion_city"


async def test_real_server_signal_shutdown_flushes(tmp_path):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    db_path = tmp_path / "real.db"
    env = {**os.environ, "HAELION_HOST": "127.0.0.1", "HAELION_PORT": str(port), "HAELION_DB_PATH": str(db_path),
           "HAELION_DATA_DIR": str(DATA_DIR)}
    win = sys.platform == "win32"
    proc = subprocess.Popen([sys.executable, "-m", "haelion_server"], env=env, cwd=tmp_path,
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if win else 0,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ws = None
        for _ in range(100):
            try:
                ws = await connect(f"ws://127.0.0.1:{port}")
                break
            except OSError:
                await asyncio.sleep(0.1)
        assert ws is not None
        await ws_join(ws, "alice", "Hero")
        for i in range(10):
            await ws.send(json.dumps({"t": "input", "d": {"seq": i + 1, "move": [1, 0], "yaw": 0}}))
            await asyncio.sleep(0.05)
        proc.send_signal(signal.CTRL_BREAK_EVENT if win else signal.SIGINT)
        assert await asyncio.to_thread(proc.wait, 20) == 0
        await ws.close()
    finally:
        if proc.poll() is None:
            proc.kill()
    conn = sqlite3.connect(db_path)
    entered_flag, x = conn.execute("SELECT entered, pos_x FROM characters").fetchone()
    conn.close()
    assert entered_flag == 1 and x > 0.3


DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "shared", "data")
