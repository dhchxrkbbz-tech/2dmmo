"""Hard-kill crash test: a real server process is killed at random points while a scripted client buys, sells,
crafts, enhances, picks up, salvages, trades and turns in a quest. After every restart the persisted state must be
exactly the state after the last acknowledged operation or after the one in flight (all-or-nothing)."""
import asyncio
import json
import os
import random
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "shared" / "data"
NPCS = json.loads((DATA / "npcs.json").read_text(encoding="utf-8"))
STOCK = [s["base"] for s in NPCS["merchant_brenna"]["stock"]]
CITY = "haelion_city"
ACCOUNTS = ("crasha", "crashb")


def unlimited_data(tmp: Path) -> Path:
    """A copy of the game data without message rate limits: the scripted client is far faster than a player."""
    dst = tmp / "data"
    if not dst.exists():
        shutil.copytree(DATA, dst)
        bal = json.loads((dst / "balance.json").read_text(encoding="utf-8"))
        bal["net"] = {"rate_limits": {}}
        (dst / "balance.json").write_text(json.dumps(bal), encoding="utf-8")
    return dst


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Server:
    def __init__(self, db: Path) -> None:
        self.db, self.port = db, free_port()
        self.proc: subprocess.Popen | None = None

    async def start(self) -> None:
        env = {**os.environ, "HAELION_PORT": str(self.port), "HAELION_HOST": "127.0.0.1", "HAELION_DB_PATH": str(self.db),
               "HAELION_DATA_DIR": str(unlimited_data(self.db.parent)), "HAELION_DEV_CHEATS": "1"}
        self.proc = subprocess.Popen([sys.executable, "-m", "haelion_server"], env=env, cwd=ROOT / "server",
                                     stdout=subprocess.DEVNULL, stderr=open(self.db.with_suffix(".log"), "ab"))
        for _ in range(200):
            assert self.proc.poll() is None, "server exited during startup"
            try:
                async with connect(self.url):
                    return
            except OSError:
                await asyncio.sleep(0.1)
        raise AssertionError("server did not come up")

    @property
    def url(self) -> str:
        return f"ws://127.0.0.1:{self.port}"

    def kill(self) -> None:
        self.proc.kill()
        self.proc.wait()


class Client:
    def __init__(self, ws) -> None:
        self.ws, self.errors = ws, []
        self.npcs: dict[str, int] = {}
        self._rid = 0
        self._waiting: dict[int, asyncio.Future] = {}
        self.trade_over = asyncio.Event()
        self.trade_request: asyncio.Future = asyncio.get_running_loop().create_future()
        self.reader = asyncio.create_task(self._read())

    async def _read(self) -> None:
        try:
            async for raw in self.ws:
                m = json.loads(raw)
                t, d = m["t"], m["d"]
                if t == "snap":
                    for e in d["ents"]:
                        if e.get("kind") == "npc":
                            self.npcs[e["proto"]] = e["id"]
                elif t == "error":
                    self.errors.append(m)
                elif t == "trade_request" and not self.trade_request.done():
                    self.trade_request.set_result(d["from_id"])
                elif t == "trade" and d.get("id") is None:
                    self.trade_over.set()
                if (fut := self._waiting.pop(m.get("rid"), None)) is not None:
                    fut.set_result(m)
        except (ConnectionClosed, OSError):
            pass
        finally:
            for fut in self._waiting.values():
                if not fut.done():
                    fut.set_exception(ConnectionError("closed"))

    async def send(self, t: str, d: dict | None = None, wait: bool = False):
        self._rid += 1
        rid = self._rid
        if wait:
            fut = self._waiting[rid] = asyncio.get_running_loop().create_future()
        await self.ws.send(json.dumps({"t": t, "d": d or {}, "rid": rid}))
        return await asyncio.wait_for(fut, 10) if wait else None

    async def sync(self) -> None:
        """Handlers of one connection run in order: the reply to this ping means every earlier message finished."""
        await self.send("char_list", wait=True)

    async def cmd(self, t: str, d: dict | None = None):
        await self.send(t, d)
        await self.sync()

    async def until(self, pred, timeout: float = 10.0) -> None:
        async def poll():
            while not pred():
                await asyncio.sleep(0.02)
        await asyncio.wait_for(poll(), timeout)


def state(db: Path, chars: list[int]) -> tuple:
    conn = sqlite3.connect(db, timeout=10)
    try:
        out = []
        for cid in chars:
            out.append((
                conn.execute("SELECT gold FROM characters WHERE id=?", (cid,)).fetchone()[0],
                tuple(sorted(conn.execute("SELECT base, rarity, enhance, qty, equip_slot IS NOT NULL FROM items WHERE char_id=?", (cid,)))),
                tuple(sorted(conn.execute("SELECT quest, status FROM quests WHERE char_id=?", (cid,)))),
            ))
        return tuple(out)
    finally:
        conn.close()


def check_invariants(db: Path) -> None:
    conn = sqlite3.connect(db, timeout=10)
    try:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute("SELECT COUNT(*) FROM characters WHERE gold < 0").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM items WHERE qty < 1").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM items i LEFT JOIN characters c ON c.id = i.char_id WHERE c.id IS NULL").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM (SELECT uid FROM items GROUP BY uid HAVING COUNT(*) > 1)").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM (SELECT char_id, bag_idx FROM items WHERE bag_idx IS NOT NULL "
                            "GROUP BY char_id, bag_idx HAVING COUNT(*) > 1)").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM quests q LEFT JOIN characters c ON c.id = q.char_id WHERE c.id IS NULL").fetchone()[0] == 0
    finally:
        conn.close()


class Session:
    """Two logged-in characters on one server process, with the scripted operations."""

    def __init__(self, server: Server, chars: list[int]) -> None:
        self.server, self.chars = server, chars
        self.c: list[Client] = []

    async def login(self, first: bool) -> list[int]:
        for i, user in enumerate(ACCOUNTS):
            c = Client(await connect(self.server.url))
            await c.send("register" if first else "login", {"user": user, "pass": "password123"}, wait=True)
            if first:
                reply = await c.send("char_create", {"name": f"Crash{'AB'[i]}", "class": "warrior"}, wait=True)
                cid = reply["d"]["char"]["id"]
                self.chars.append(cid)
            await c.send("enter_world", {"char_id": self.chars[i]})
            await c.sync()
            self.c.append(c)
        return self.chars

    def uid(self, who: int, base: str) -> int:
        conn = sqlite3.connect(self.server.db, timeout=10)
        try:
            return conn.execute("SELECT uid FROM items WHERE char_id=? AND base=? AND equip_slot IS NULL ORDER BY uid LIMIT 1",
                                (self.chars[who], base)).fetchone()[0]
        finally:
            conn.close()

    async def goto(self, who: int, npc: str) -> None:
        d = NPCS[npc]
        await self.c[who].cmd("dev_goto", {"region": d["region"], "x": d["pos"][0], "z": d["pos"][1]})
        await self.c[who].until(lambda: npc in self.c[who].npcs)

    async def loot(self, who: int, **what) -> None:
        c = self.c[who]
        reply = await c.send("dev_loot", what, wait=True)
        await c.cmd("pickup", {"id": reply["d"]["id"]})

    async def buy(self, who: int, base: str, qty: int = 1) -> None:
        await self.goto(who, "merchant_brenna")
        await self.c[who].cmd("buy", {"npc": self.c[who].npcs["merchant_brenna"], "index": STOCK.index(base), "qty": qty})

    async def sell(self, who: int, base: str) -> None:
        await self.goto(who, "merchant_brenna")
        await self.c[who].cmd("sell", {"uid": self.uid(who, base)})

    async def enhance(self, who: int, base: str) -> None:
        await self.goto(who, "blacksmith_doran")
        await self.c[who].cmd("enhance", {"uid": self.uid(who, base)})

    async def craft(self, who: int, recipe: str) -> None:
        await self.goto(who, "blacksmith_doran")
        await self.c[who].cmd("craft", {"recipe": recipe})

    async def salvage(self, who: int, base: str) -> None:
        await self.c[who].cmd("salvage", {"uid": self.uid(who, base)})

    async def quest_accept(self, who: int) -> None:
        await self.goto(who, "elder_maren")
        await self.c[who].cmd("quest_accept", {"quest": "main_road_warning"})

    async def quest_turn_in(self, who: int) -> None:
        await self.goto(who, "scout_tavian")
        c = self.c[who]
        await c.cmd("npc_interact", {"id": c.npcs["scout_tavian"]})
        await c.cmd("quest_turn_in", {"quest": "main_road_warning"})

    async def trade(self, give: dict, take: dict) -> None:
        """give/take: {"gold": n, "items": [(who-owned base, qty)]}; character 0 gives `give`, character 1 gives `take`."""
        a, b = self.c
        for who in (0, 1):
            await self.c[who].cmd("dev_goto", {"region": CITY, "x": 0.0 + who, "z": 20.0})
        a.trade_over.clear()
        b.trade_over.clear()
        b.trade_request = asyncio.get_running_loop().create_future()
        await a.cmd("trade_request", {"char_id": self.chars[1]})
        await asyncio.wait_for(b.trade_request, 10)
        await b.cmd("trade_accept", {"from_id": self.chars[0]})
        for who, offer in ((0, give), (1, take)):
            items = [{"uid": self.uid(who, base), "qty": qty} for base, qty in offer.get("items", ())]
            await self.c[who].cmd("trade_offer", {"items": items, "gold": offer.get("gold", 0)})
        for c in (a, b):
            await c.cmd("trade_lock")
        for c in (a, b):
            await c.cmd("trade_confirm")
        await asyncio.wait_for(a.trade_over.wait(), 10)

    def script(self) -> list:
        s = self
        return [lambda: s.quest_accept(0), lambda: s.quest_turn_in(0)] + 5 * [
            lambda: s.loot(0, gold=500),
            lambda: s.loot(1, gold=300),
            lambda: s.buy(0, "sword_t1"),
            lambda: s.buy(0, "enhance_shard", 4),
            lambda: s.buy(0, "chest_t1_b"),
            lambda: s.enhance(0, "chest_t1_b"),
            lambda: s.sell(0, "sword_t1"),
            lambda: s.loot(0, base="bone_dust", qty=10),
            lambda: s.craft(0, "bone_to_dust"),
            lambda: s.loot(1, base="helmet_t1_a", rarity="rare"),
            lambda: s.trade({"gold": 50, "items": [("arcane_dust", 1)]}, {"items": [("helmet_t1_a", 1)]}),
            lambda: s.buy(1, "boots_t1_b"),
            lambda: s.trade({"items": [("chest_t1_b", 1)]}, {"gold": 100}),
            lambda: s.salvage(0, "helmet_t1_a"),
            lambda: s.loot(0, base="enhance_shard", qty=3),
            lambda: s.sell(1, "boots_t1_b"),
            lambda: s.loot(1, gold=40),
        ]


async def golden(tmp: Path) -> tuple[list[tuple], float]:
    """Run the script once without any crash; the state after every operation is the reference."""
    server = Server(tmp / "golden.db")
    await server.start()
    chars: list[int] = []
    sess = Session(server, chars)
    try:
        await sess.login(first=True)
        ops = sess.script()
        states = [state(server.db, chars)]
        started = time.monotonic()
        for op in ops:
            await op()
            states.append(state(server.db, chars))
        assert all(not c.errors for c in sess.c), [c.errors for c in sess.c]
        assert len(set(states)) == len(states), "every scripted operation must change the persisted state"
        return states, time.monotonic() - started
    finally:
        server.kill()


async def crash_run(tmp: Path, iterations: int, seed: int) -> int:
    states, duration = await golden(tmp)
    rng = random.Random(seed)
    server = Server(tmp / "crash.db")
    chars: list[int] = []
    await server.start()
    sess = Session(server, chars)
    await sess.login(first=True)
    server.kill()
    assert state(server.db, chars) == states[0]
    done, kills = 0, 0
    for it in range(iterations + 1):
        final = it == iterations
        server = Server(tmp / "crash.db")
        await server.start()
        sess = Session(server, chars)
        await sess.login(first=False)
        acked = 0
        killer = None
        if not final:
            remaining = duration * (len(states) - 1 - done) / (len(states) - 1)
            async def kill_later(delay=rng.uniform(0.01, remaining * 0.25)):
                await asyncio.sleep(delay)
                server.kill()
            killer = asyncio.create_task(kill_later())
        ops = sess.script()
        try:
            for op in ops[done:]:
                await op()
                acked += 1
        except Exception:
            if final or server.proc.poll() is None:
                raise
        if killer is not None:
            killer.cancel()
        if server.proc.poll() is None:
            server.kill()
        else:
            kills += 1
        for c in sess.c:
            c.reader.cancel()
        check_invariants(server.db)
        now = state(server.db, chars)
        ok = [i for i in (done + acked, done + acked + 1) if i < len(states) and states[i] == now]
        assert ok, f"iteration {it}: persisted state matches neither op {done + acked} nor {done + acked + 1}"
        done = ok[-1]
        if done == len(states) - 1:
            break
    assert done == len(states) - 1
    return kills


@pytest.mark.parametrize("iterations, seed", [(7, 1)])
async def test_hard_kill_keeps_state_consistent(tmp_path, iterations, seed):
    kills = await crash_run(tmp_path, iterations, seed)
    assert kills >= 3


@pytest.mark.slow
@pytest.mark.parametrize("seed", range(10, 16))
async def test_hard_kill_long(tmp_path, seed):
    await crash_run(tmp_path, 40, seed)
