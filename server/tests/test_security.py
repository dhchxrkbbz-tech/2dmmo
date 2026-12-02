import asyncio
import json
import logging
import time

import pytest
import pytest_asyncio
from argon2 import PasswordHasher
from websockets.asyncio.client import connect

from conftest import _serve, join, recv_until, rpc
from haelion_server.net.codec import Envelope, JsonCodec
from haelion_server.net.dispatcher import Dispatcher
from haelion_server.net.ratelimit import RateLimiter
from haelion_server.net.session import Session
from test_dispatcher import FakeWs


async def closed_with(ws, timeout=3.0):
    try:
        await asyncio.wait_for(ws.wait_closed(), timeout)
    except asyncio.TimeoutError:
        return None
    return ws.close_code


async def test_handler_exception_becomes_internal_error_not_disconnect():
    async def boom(session, env):
        raise RuntimeError("bug")

    d = Dispatcher()
    d.register("boom", boom)
    ws = FakeWs()
    await d.dispatch(Session(ws, JsonCodec()), Envelope("boom", {}, 4))
    assert '"code":"INTERNAL_ERROR"' in ws.sent[0] and '"rid":4' in ws.sent[0]


async def test_malformed_ids_get_clean_errors(ws, caplog):
    await join(ws, "badids", "Badids")

    async def rpc(ws, t, d):
        await ws.send(json.dumps({"t": t, "d": d, "rid": 7}))
        return await recv_until(ws, lambda m: m.get("rid") == 7)

    for t, d, code in [("quest_abandon", {"quest": [1]}, "QUEST_NOT_ACTIVE"), ("quest_turn_in", {"quest": {"a": 1}}, "QUEST_NOT_ACTIVE"),
                       ("friend_remove", {"char_id": 2**70}, "INVALID_INPUT"), ("friend_accept", {"char_id": 2**63}, "INVALID_INPUT"),
                       ("enter_world", {"char_id": 2**63}, "INVALID_INPUT")]:
        msg = await rpc(ws, t, d)
        assert msg["t"] == "error" and msg["d"]["code"] in (code, "ALREADY_IN_WORLD"), (t, msg)
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


async def test_per_type_rate_limit_then_disconnect(ws):
    codes = []
    for _ in range(8):
        codes.append((await rpc(ws, "hello", {"proto": 1}))["t"])
    assert codes[:5] == ["hello_ok"] * 5 and codes[5:] == ["error"] * 3
    async def flood():
        while True:
            await ws.send(json.dumps({"t": "hello", "d": {"proto": 1}}))
            await asyncio.sleep(0)

    flooder = asyncio.create_task(flood())
    try:
        async for _ in ws:
            pass
    except Exception:
        pass
    flooder.cancel()
    assert ws.close_code == 1008


async def test_rate_limit_error_code(ws):
    for _ in range(5):
        await rpc(ws, "hello", {"proto": 1})
    assert (await rpc(ws, "hello", {"proto": 1}))["d"]["code"] == "RATE_LIMITED"


async def test_unknown_types_share_the_default_bucket(ws):
    last = None
    for _ in range(45):
        last = await rpc(ws, "no_such_type")
    assert last["d"]["code"] == "RATE_LIMITED"


@pytest_asyncio.fixture
async def tight_url(tmp_path, realm):
    async for u in _serve(tmp_path, realm, max_conn_per_ip=2, ip_limit_loopback=True, max_connections=3, handshake_timeout_s=0.6):
        yield u


async def test_connection_caps_per_ip_and_global(tight_url):
    a, b = await connect(tight_url), await connect(tight_url)
    for c in (a, b):
        assert (await rpc(c, "hello", {"proto": 1}))["t"] == "hello_ok"
    third = await connect(tight_url)
    assert await closed_with(third) == 1013
    await b.close()
    await asyncio.sleep(0.2)
    again = await connect(tight_url)
    assert (await rpc(again, "hello", {"proto": 1}))["t"] == "hello_ok"
    await a.close()
    await again.close()


async def test_loopback_is_exempt_from_the_ip_cap_by_default(url):
    conns = [await connect(url) for _ in range(12)]
    for c in conns:
        assert (await rpc(c, "hello", {"proto": 1}))["t"] == "hello_ok"
    for c in conns:
        await c.close()


async def test_handshake_timeout(tight_url):
    silent = await connect(tight_url)
    greeted = await connect(tight_url)
    assert (await rpc(greeted, "hello", {"proto": 1}))["t"] == "hello_ok"
    assert await closed_with(silent, 3) == 1008
    await asyncio.sleep(0.2)
    assert greeted.close_code is None
    await greeted.close()


async def test_oversized_message_closes_with_1009(ws):
    await ws.send("x" * 2000)
    assert await closed_with(ws) == 1009


async def test_login_token_is_never_logged(ws, caplog):
    caplog.set_level(logging.DEBUG)
    msg = await rpc(ws, "register", {"user": "tokenuser", "pass": "password123"})
    token = msg["d"]["token"]
    await rpc(ws, "char_list")
    assert token not in caplog.text and "password123" not in caplog.text


async def test_argon2_work_is_bounded(url, monkeypatch):
    live = peak = 0
    real = PasswordHasher.hash

    def slow(self, pw):
        nonlocal live, peak
        live += 1
        peak = max(peak, live)
        time.sleep(0.15)
        try:
            return real(self, pw)
        finally:
            live -= 1

    monkeypatch.setattr(PasswordHasher, "hash", slow)
    conns = [await connect(url) for _ in range(12)]
    replies = await asyncio.gather(*(rpc(c, "register", {"user": f"flood{i}", "pass": "password123"}) for i, c in enumerate(conns)))
    assert all(r["t"] == "login_ok" for r in replies)
    assert peak <= 4
    for c in conns:
        await c.close()


async def test_parallel_password_guesses_stop_at_the_failure_limit(url):
    ws0 = await connect(url)
    await rpc(ws0, "register", {"user": "victim", "pass": "password123"})
    conns = [await connect(url) for _ in range(12)]
    replies = await asyncio.gather(*(rpc(c, "login", {"user": "victim", "pass": f"wrongpass{i}"}) for i, c in enumerate(conns)))
    codes = [r["d"]["code"] for r in replies]
    assert codes.count("BAD_CREDENTIALS") == 5 and codes.count("RATE_LIMITED") == 7
    for c in [ws0, *conns]:
        await c.close()


async def test_enter_world_waits_for_the_previous_sessions_final_save(ws, realm):
    await rpc(ws, "register", {"user": "quick", "pass": "password123"})
    cid = (await rpc(ws, "char_create", {"name": "Quick", "class": "warrior"}))["d"]["char"]["id"]
    saving = realm.leaving[cid] = asyncio.Event()
    await ws.send(json.dumps({"t": "enter_world", "d": {"char_id": cid}}))
    with pytest.raises(asyncio.TimeoutError):
        await recv_until(ws, lambda m: m["t"] in ("world_enter", "error"), timeout=0.4)
    saving.set()
    assert (await recv_until(ws, lambda m: m["t"] in ("world_enter", "error")))["t"] == "world_enter"
