"""Table-driven protocol fuzzer: every registered C->S type (enumerated from the dispatcher registry, so new handlers
are covered automatically) gets hostile payloads; the server must not raise, the connection must stay usable, and
every reply must be an `error` frame with a known code or a valid frame type."""
import dataclasses
import json
import logging

import pytest

from conftest import DATA, join, recv_until
from haelion_server import protocol_dump
from haelion_server.config import Config
from haelion_server.net import errors
from haelion_server.net.ratelimit import RateLimiter
from haelion_server.net.server import build_dispatcher
from haelion_server.world.realm import Realm
from websockets.asyncio.client import connect

DEEP: object = "leaf"
for _ in range(40):
    DEEP = {"a": DEEP}

BAD = [
    None, True, False, -1, 0, 1, 2**31, 2**63, -(2**63) - 1, 10**40, 1e308, -0.0, 0.5, float("nan"), float("inf"),
    "", "x" * 300, "\u0000", "\n\r\t", "‮\U0001f600\ud83d", "../../etc/passwd", "'; DROP TABLE accounts;--",
    [], [None], [[]], list(range(100)), {}, {"uid": None}, [{"uid": []}], [{"uid": [1], "n": {"x": 1}}], DEEP,
]
GENERIC_FIELDS = ["uid", "id", "x", "z", "target", "gold", "items", "qty"]


def fields_by_type():
    config = dataclasses.replace(Config.from_env(), dev_cheats=True)
    registry = build_dispatcher(config, None, Realm(DATA))
    inv = protocol_dump.client_to_server(registry.handlers())
    return {t: v["fields"] for t, v in inv.items()}


FIELDS = fields_by_type()


def payloads(fields):
    out = [{}, {"unexpected": 1, "__proto__": {"x": 1}}, {"d": {"d": 1}}]
    names = fields or GENERIC_FIELDS[:2]
    for v in BAD:
        out.append({f: v for f in names})
        out += [{f: v} for f in fields]
        out.append({**{f: 1 for f in names}, "extra": v})
    return [d for d in out if len(json.dumps(d)) < 900]  # the test server caps frames at 1024 bytes


def test_registry_is_enumerated():
    assert {"hello", "login", "chat", "input", "trade_offer", "dev_warp"} <= set(FIELDS)
    assert len(FIELDS) >= 50


@pytest.mark.parametrize("t", sorted(FIELDS))
async def test_fuzz_type(t, cheat_url, caplog, monkeypatch):
    monkeypatch.setattr(RateLimiter, "allow", lambda self, _t: True)
    caplog.set_level(logging.ERROR)
    valid_frames = set(protocol_dump.build()["s2c"])
    async with connect(cheat_url, max_size=None) as ws:
        await join(ws, "fuzz" + t[:12], "Fuzzer")
        sent = 0
        for d in payloads(FIELDS[t]):
            sent += 1
            await ws.send(json.dumps({"t": t, "d": d, "rid": 1000 + sent}))
        await ws.send(json.dumps({"t": "char_list", "d": {}, "rid": 1}))
        seen = []
        while True:
            msg = await recv_until(ws, lambda m: True, timeout=60)
            seen.append(msg)
            if msg.get("rid") == 1:
                break
        assert msg["t"] in ("char_list_ok", "error"), msg
        for m in seen:
            if m["t"] == "error":
                assert m["d"]["code"] in errors.ALL, m
            else:
                assert m["t"] in valid_frames, m
    bad = {r.getMessage() + " :: " + (r.exc_text or "").strip().splitlines()[-1] for r in caplog.records
           if r.levelno >= logging.ERROR}
    assert not bad, sorted(bad)


@pytest.mark.parametrize("raw", [
    "{}", "[]", "null", "1", '"hello"', "not json", '{"t":1}', '{"t":""}', '{"t":"hello","d":[]}', '{"t":"hello","d":null}',
    '{"t":"hello","d":"x"}', '{"t":["hello"]}', '{"t":"hello","rid":{"a":[1]},"d":{"proto":1}}',
    '{"t":"hello","rid":[1,2],"d":{"proto":1}}', '{"t":"hello","d":{"proto":1}} trailing', "[" * 500, '{"t":"\u0000"}',
])
async def test_malformed_envelopes_keep_the_connection(ws, raw):
    await ws.send(raw)
    await ws.send(json.dumps({"t": "hello", "d": {"proto": 1}, "rid": 5}))
    seen = await recv_until(ws, lambda m: m.get("rid") == 5 or m["t"] == "hello_ok")
    assert seen["t"] == "hello_ok"


def test_every_emitted_error_code_is_in_the_central_list():
    assert protocol_dump.source_error_codes() <= errors.ALL
    assert {"BANNED", "MUTED", "BAD_MESSAGE", "UNKNOWN_TYPE"} <= errors.ALL
    assert all(c == c.upper() and " " not in c for c in errors.ALL)


def test_inventory_file_is_current():
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / "protocol_inventory.json"
    assert json.loads(path.read_text(encoding="utf-8")) == json.loads(json.dumps(protocol_dump.build(), default=dict)), (
        "run: python -m haelion_server.protocol_dump server/protocol_inventory.json")
