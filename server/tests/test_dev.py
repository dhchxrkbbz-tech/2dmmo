import pytest
from websockets.asyncio.client import connect

import json

from conftest import WILD, join, recv_until
from haelion_server.config import Config



async def ask(ws, t, d, want=None):
    await ws.send(json.dumps({"t": t, "d": d}))
    return await recv_until(ws, lambda m: m["t"] == "error" or m["t"] == want)


CHEATS = ("dev_set_level", "dev_warp", "dev_stats", "dev_boss_hp", "dev_time", "dev_weather")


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
        assert warp["t"] == "region_change" and warp["d"]["region"] == "haelion"
        entered = await ask(ws, "dungeon_enter", {"id": "crypt_of_whispers"})
        assert entered["d"]["code"] == "NOT_AT_ENTRANCE"


async def test_dev_spawn_puts_a_pack_around_the_player(cheat_url):
    async with connect(cheat_url) as ws:
        await join(ws, "devspawn", "DevSpawn")
        await ask(ws, "dev_goto", {"region": "haelion", "x": WILD[0], "z": WILD[1]}, "region_change")  # the origin is in the island's sea
        reply = await ask(ws, "dev_spawn", {"mob": "forest_wolf", "count": 5, "radius": 4}, "dev_spawn")
        assert reply["d"] == {"count": 5}
        for bad in ({"mob": "whisper_lich"}, {"mob": "nope"}, {"mob": "forest_wolf", "count": 41},
                    {"mob": "forest_wolf", "radius": 99}, {"mob": 5}):
            assert (await ask(ws, "dev_spawn", bad))["d"]["code"] == "INVALID_INPUT", bad
        seen = set()
        while len(seen) < 5:
            snap = await recv_until(ws, lambda m: m["t"] == "snap")
            seen |= {e["id"] for e in snap["d"]["ents"] if e.get("proto") == "forest_wolf"}


async def test_dev_set_level_tells_the_client(cheat_url):
    async with connect(cheat_url) as ws:
        await join(ws, "devev", "DevEv")
        await ws.send('{"t":"dev_set_level","d":{"level":12,"gold":5000}}')
        kinds: dict = {}
        while not {"xp", "level", "gold", "stats"} <= kinds.keys():
            m = await recv_until(ws, lambda m: m["t"] == "ev")
            kinds.update({e["k"]: e for e in m["d"]["list"]})
        assert kinds["gold"]["gold"] == 5000 and kinds["level"]["level"] == 12 and kinds["xp"]["xp"] == 0


async def test_dev_boss_hp_triggers_a_phase(cheat_url):
    async with connect(cheat_url) as ws:
        await join(ws, "devboss", "DevBoss")
        assert (await ask(ws, "dev_boss_hp", {"pct": 50}))["d"]["code"] == "INVALID_INPUT"
        await ask(ws, "dev_set_level", {"level": 12}, "ev")
        await ask(ws, "dev_warp", {"id": "crypt_of_whispers"}, "region_change")
        await ask(ws, "dungeon_enter", {"id": "crypt_of_whispers"}, "region_change")
        reply = await ask(ws, "dev_boss_hp", {"pct": 50}, "dev_boss_hp")
        assert reply["t"] == "dev_boss_hp" and reply["d"]["hp"] == round(reply["d"]["hp_max"] / 2)
        assert (await ask(ws, "dev_boss_hp", {"pct": 0}))["d"]["code"] == "INVALID_INPUT"


async def test_dev_time_and_weather_broadcast(haelion_cheat_url):
    async with connect(haelion_cheat_url) as ws:
        await join(ws, "devenv", "DevEnv")
        await ws.send('{"t":"dev_time","d":{"t":0.5}}')
        wt = await recv_until(ws, lambda m: m["t"] == "world_time" and abs(m["d"]["t"] - 0.5) < 0.001)
        assert wt["d"]["day_s"] > 0
        assert (await ask(ws, "dev_time", {"t": 1.5}))["d"]["code"] == "INVALID_INPUT"
        await ws.send(json.dumps({"t": "dev_weather", "d": {"kind": "storm", "intensity": 0.8,
                                                             "wind": {"dir": [1, 0], "strength": 0.9}, "fade_s": 5}}))
        w = await recv_until(ws, lambda m: m["t"] == "weather" and m["d"]["kind"] == "storm")
        assert w["d"]["intensity"] == 0.8 and w["d"]["wind"]["strength"] == 0.9 and w["d"]["fade_s"] == 5
        assert w["d"]["wind"]["dir"] == [1.0, 0.0]
        for bad in ({"kind": "tornado"}, {"kind": "rain", "intensity": 2}, {"kind": "rain", "wind": {"dir": [1]}}):
            assert (await ask(ws, "dev_weather", bad))["d"]["code"] == "INVALID_INPUT", bad


async def test_dev_set_level_needs_world(cheat_url):
    async with connect(cheat_url) as ws:
        reply = await ask(ws, "dev_set_level", {"level": 15})
        assert reply["d"]["code"] == "NOT_IN_WORLD"
