import pytest
from websockets.asyncio.client import connect

import json

from conftest import join, recv_until
from haelion_server.config import Config



async def ask(ws, t, d, want=None):
    await ws.send(json.dumps({"t": t, "d": d}))
    return await recv_until(ws, lambda m: m["t"] == "error" or m["t"] == want)


CHEATS = ("dev_set_level", "dev_warp", "dev_stats")


def test_cheats_off_by_default(monkeypatch):
    monkeypatch.delenv("HAELION_DEV_CHEATS", raising=False)
    assert Config().dev_cheats is False and Config.from_env().dev_cheats is False
    monkeypatch.setenv("HAELION_DEV_CHEATS", "1")
    assert Config.from_env().dev_cheats is True
    monkeypatch.setenv("HAELION_DEV_CHEATS", "true")
    assert Config.from_env().dev_cheats is False


@pytest.mark.parametrize("t", CHEATS)
async def test_cheat_messages_unknown_when_off(url, t):
    async with connect(url) as ws:
        await join(ws, "devoff", "DevOff")
        reply = await ask(ws, t, {"level": 15, "id": "sunken_bastion"})
        assert reply["t"] == "error" and reply["d"]["code"] == "UNKNOWN_TYPE"


async def test_dev_set_level_and_stats(cheat_url):
    async with connect(cheat_url) as ws:
        await join(ws, "devon", "DevOn")
        await ws.send('{"t":"dev_set_level","d":{"level":15,"gold":50}}')
        ev = await recv_until(ws, lambda m: m["t"] == "ev" and any(e["k"] == "stats" for e in m["d"]["list"]))
        assert ev
        bad = await ask(ws, "dev_set_level", {"level": 999})
        assert bad["d"]["code"] == "INVALID_INPUT"
        stats = await ask(ws, "dev_stats", {"reset": True}, "dev_stats")
        assert stats["t"] == "dev_stats" and stats["d"]["players"] == 1 and "cost_max_ms" in stats["d"]
        warp = await ask(ws, "dev_warp", {"id": "sunken_bastion"}, "region_change")
        assert warp["t"] == "region_change" and warp["d"]["region"] == "greenvale"
        entered = await ask(ws, "dungeon_enter", {"id": "crypt_of_whispers"})
        assert entered["d"]["code"] == "NOT_AT_ENTRANCE"


async def test_dev_set_level_needs_world(cheat_url):
    async with connect(cheat_url) as ws:
        reply = await ask(ws, "dev_set_level", {"level": 15})
        assert reply["d"]["code"] == "NOT_IN_WORLD"
