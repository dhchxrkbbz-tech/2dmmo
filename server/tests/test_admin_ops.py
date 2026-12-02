import asyncio
import io
import json
import logging
import time

import pytest
import pytest_asyncio
from websockets.asyncio.client import connect

from conftest import join, recv_until, rpc
from haelion_server import admin
from haelion_server.config import Config
from haelion_server.db import Database
from haelion_server.db import repository as repo
from haelion_server.game_loop import GameLoop
from haelion_server.logging_setup import JsonFormatter, setup_logging
from haelion_server.net import errors
from haelion_server.net.admin_server import start_admin_server
from haelion_server.net.server import start_server
from haelion_server.world.realm import Realm
from conftest import DATA

TOKEN = "test-admin-token-123"


class Ops:
    def __init__(self, url, admin_url, config, db, realm, db_path):
        self.url, self.admin_url, self.config, self.db, self.realm, self.db_path = url, admin_url, config, db, realm, db_path

    async def call(self, cmd, **args):
        return await asyncio.to_thread(admin.admin_call, self.config, cmd, args, self.admin_url)


@pytest_asyncio.fixture
async def ops(tmp_path):
    db_path = str(tmp_path / "ops.db")
    db, realm = Database(db_path), Realm(DATA)
    cfg = Config(host="127.0.0.1", port=0, admin_port=0, admin_token=TOKEN, dev_cheats=False)
    loop = GameLoop(20)
    server = await start_server(cfg, db, realm, loop_stats=loop.stats)
    admin_server = await start_admin_server(cfg, db, realm)
    loop.add_system(realm.tick)
    task = asyncio.create_task(loop.run())
    url = f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}"
    admin_url = f"ws://127.0.0.1:{admin_server.sockets[0].getsockname()[1]}"
    yield Ops(url, admin_url, cfg, db, realm, db_path)
    loop.stop()
    await task
    for s in (admin_server, server):
        s.close()
        await s.wait_closed()
    db.close()


async def login(url, user, password="password123"):
    ws = await connect(url)
    return ws, await rpc(ws, "login", {"user": user, "pass": password})


async def test_who_lists_online_players(ops):
    async with connect(ops.url) as a, connect(ops.url) as b:
        await join(a, "whoa", "Whoalpha")
        await join(b, "whob", "Whobeta")
        rows = await ops.call("who")
    assert [r["name"] for r in rows] == ["Whoalpha", "Whobeta"]
    assert rows[0]["ip"] == "127.0.0.1" and rows[0]["level"] >= 1 and "account" in rows[0]


async def test_kick_closes_the_connection_and_the_player_can_return(ops):
    async with connect(ops.url) as a:
        await join(a, "kicka", "Kickalpha")
        assert await ops.call("kick", name="kickalpha") == {"kicked": "Kickalpha"}
        await asyncio.wait_for(a.wait_closed(), 3)
        assert a.close_code == 4001
    ws, msg = await login(ops.url, "kicka")
    assert msg["t"] == "login_ok"
    await ws.close()
    with pytest.raises(admin.AdminError, match="no such player online"):
        await ops.call("kick", name="Nobody")


async def test_ban_blocks_login_persists_and_unban_restores(ops):
    async with connect(ops.url) as a:
        await join(a, "bana", "Banalpha")
        out = await ops.call("ban", target="Banalpha", hours=2, reason="spam")
        await asyncio.wait_for(a.wait_closed(), 3)
    assert out["kicked"] == 1 and out["username"] == "bana" and out["until"] > time.time() + 7000
    ws, msg = await login(ops.url, "bana")
    assert msg["t"] == "error" and msg["d"]["code"] == errors.BANNED == "BANNED"
    await ws.close()
    ws, msg = await login(ops.url, "bana", "wrong-password")
    assert msg["d"]["code"] == "BAD_CREDENTIALS"
    await ws.close()
    reopened = Database(ops.db_path)
    try:
        assert (await reopened.run(repo.active_ban, out["account"]))["reason"] == "spam"
    finally:
        reopened.close()
    assert (await ops.call("unban", target="bana"))["unbanned"] is True
    ws, msg = await login(ops.url, "bana")
    assert msg["t"] == "login_ok"
    await ws.close()
    assert (await ops.call("unban", target="bana"))["unbanned"] is False


async def test_permanent_ban_by_account_name_and_expired_ban(ops):
    async with connect(ops.url) as a:
        await join(a, "permb", "Permb")
    assert (await ops.call("ban", target="permb"))["until"] is None
    ws, msg = await login(ops.url, "permb")
    assert msg["d"]["code"] == "BANNED"
    await ws.close()
    acct = await ops.db.run(repo.find_account, "permb")
    await ops.db.run(repo.ban_account, acct["id"], int(time.time()) - 5, "")
    ws, msg = await login(ops.url, "permb")
    assert msg["t"] == "login_ok"
    await ws.close()
    assert await ops.db.run(repo.active_ban, acct["id"]) is None


async def test_mute_blocks_chat_only_for_the_target_until_unmute_or_expiry(ops):
    async with connect(ops.url) as a, connect(ops.url) as b:
        await join(a, "mutea", "Mutealpha")
        await join(b, "muteb", "Mutebeta")
        assert (await ops.call("mute", name="Mutealpha", minutes=5))["minutes"] == 5
        note = await recv_until(a, lambda m: m["t"] == "chat" and m["d"]["ch"] == "system")
        assert "muted" in note["d"]["text"]
        say = {"ch": "global", "text": "hello"}
        await a.send(json.dumps({"t": "chat", "d": say, "rid": 1}))
        refused = await recv_until(a, lambda m: m.get("rid") == 1)
        assert refused["d"]["code"] == errors.MUTED == "MUTED"
        await b.send(json.dumps({"t": "chat", "d": say}))
        got = await recv_until(a, lambda m: m["t"] == "chat" and m["d"].get("from") == "Mutebeta")
        assert got["d"]["text"] == "hello"
        assert (await ops.call("unmute", name="mutealpha"))["unmuted"] is True
        await a.send(json.dumps({"t": "chat", "d": say}))
        assert (await recv_until(b, lambda m: m["t"] == "chat" and m["d"].get("from") == "Mutealpha"))["d"]["text"] == "hello"
        await ops.call("mute", name="Mutealpha", minutes=1)
        ops.realm.mutes[next(iter(ops.realm.mutes))] = time.time() - 1
        await a.send(json.dumps({"t": "chat", "d": say}))
        assert (await recv_until(b, lambda m: m["t"] == "chat" and m["d"].get("from") == "Mutealpha"))["d"]["text"] == "hello"


async def test_announce_reaches_everyone_as_system_chat(ops):
    async with connect(ops.url) as a, connect(ops.url) as b:
        await join(a, "anna", "Annalpha")
        await join(b, "annb", "Annbeta")
        assert (await ops.call("announce", text="Restart in 5 minutes"))["recipients"] == 2
        for c in (a, b):
            m = await recv_until(c, lambda m: m["t"] == "chat" and "Restart" in m["d"]["text"])
            assert m["d"]["ch"] == "system"


async def test_bad_arguments_unknown_command_and_token(ops):
    for cmd, args in [("ban", {"target": "ghost"}), ("ban", {"target": "x", "hours": -1}), ("mute", {"name": "x"}),
                      ("mute", {"name": "x", "minutes": float("nan")}), ("announce", {"text": ""}), ("kick", {"name": 5}),
                      ("nonsense", {})]:
        with pytest.raises(admin.AdminError):
            await ops.call(cmd, **args)
    bad = Config(**{**ops.config.__dict__, "admin_token": "wrong"})
    with pytest.raises(admin.AdminError, match="bad token"):
        await asyncio.to_thread(admin.admin_call, bad, "who", {}, ops.admin_url)
    async with connect(ops.admin_url) as ws:
        await ws.send("not json")
        with pytest.raises(Exception):
            await asyncio.wait_for(ws.recv(), 3)


async def test_admin_channel_is_off_without_token_and_loopback_only(ops):
    off = Config(admin_token="", admin_port=0)
    assert await start_admin_server(off, ops.db, ops.realm) is None
    with pytest.raises(ValueError):
        await start_admin_server(Config(admin_token="x", admin_host="0.0.0.0", admin_port=0), ops.db, ops.realm)
    with pytest.raises(admin.AdminError, match="not set"):
        admin.admin_call(off, "who", {})


async def test_cli_subcommands_and_health(ops, monkeypatch, capsys):
    monkeypatch.setenv("HAELION_ADMIN_TOKEN", TOKEN)
    base = ["--url", ops.admin_url]
    async with connect(ops.url) as a:
        await join(a, "clia", "Clialpha")
        for argv, expect in [(["who"], "Clialpha"), (["announce", "hi all"], '"recipients": 1'),
                             (["mute", "Clialpha", "--minutes", "1"], '"minutes": 1.0'), (["unmute", "Clialpha"], "true"),
                             (["ban", "Clialpha", "--hours", "1"], '"kicked": 1'), (["unban", "Clialpha"], "true")]:
            assert await asyncio.to_thread(admin.main, base + argv) == 0
            assert expect in capsys.readouterr().out
    assert await asyncio.to_thread(admin.main, ["--url", ops.url, "health"]) == 0
    assert await asyncio.to_thread(admin.main, ["--url", "ws://127.0.0.1:1", "health"]) == 1
    assert await asyncio.to_thread(admin.main, base + ["kick", "Ghost"]) == 1
    assert "no such player online" in capsys.readouterr().err


async def test_admin_actions_are_logged_without_the_token(ops, caplog):
    caplog.set_level(logging.INFO)
    async with connect(ops.url) as a:
        await join(a, "loga", "Logalpha")
        await ops.call("ban", target="Logalpha", hours=1)
        await ops.call("unban", target="Logalpha")
        with pytest.raises(admin.AdminError):
            await ops.call("kick", name="Ghost")
    events = {r.event: r for r in caplog.records if hasattr(r, "event")}
    assert {"admin_ban", "admin_unban", "admin_kick"} <= set(events)
    assert events["admin_ban"].ok is True and events["admin_kick"].ok is False
    assert TOKEN not in caplog.text


async def test_structured_json_logs_carry_context_and_no_secrets(ops):
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.addHandler(handler)
    old = root.level
    root.setLevel(logging.INFO)
    try:
        async with connect(ops.url) as a:
            await join(a, "jsona", "Jsonalpha")
        for _ in range(60):
            if '"disconnect"' in stream.getvalue():
                break
            await asyncio.sleep(0.05)
    finally:
        root.removeHandler(handler)
        root.setLevel(old)
    lines = [json.loads(line) for line in stream.getvalue().splitlines()]
    by_event = {r["event"]: r for r in lines if "event" in r}
    assert {"login_ok", "enter_world", "disconnect"} <= set(by_event)
    assert by_event["enter_world"]["char"] == "Jsonalpha" and by_event["enter_world"]["ip"] == "127.0.0.1"
    assert isinstance(by_event["login_ok"]["account"], int)
    assert all({"ts", "level", "logger", "msg"} <= set(r) for r in lines)
    assert "password123" not in stream.getvalue()


def test_setup_logging_selects_format(capsys):
    setup_logging("json")
    logging.getLogger("t").info("hi", extra={"event": "x", "ip": "1.2.3.4"})
    out = json.loads(capsys.readouterr().err.strip().splitlines()[-1])
    assert out["event"] == "x" and out["ip"] == "1.2.3.4" and out["msg"] == "hi"
    setup_logging("text")
    logging.getLogger("t").info("hi", extra={"event": "x"})
    assert "hi [event=x]" in capsys.readouterr().err
    setup_logging("text")
