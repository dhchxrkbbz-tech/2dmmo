import argparse
import asyncio
import itertools
import json
import math
import random
import secrets
import time
from collections import Counter, deque
from dataclasses import dataclass, field

from websockets.asyncio.client import connect

INPUT_DT = 0.05
CLASSES = ("warrior", "ranger", "mage")
CITY = "haelion"
HUNT_SPOT, HUNT_RADIUS = (700.0, 1030.0), 30.0  # the Greenvale mob camps north of the city
DUNGEON = "sunken_bastion"
DUNGEON_LEVEL = 15
COMBAT_LOCK_S = 5.0
SCENARIOS = ("wander", "mixed", "social", "dungeon", "arena", "soak", "brawl")
COHORT_SIZE = {"social": 3, "dungeon": 3, "arena": 2, "wander": 1, "brawl": 10 ** 6}
BRAWL_REGION, BRAWL_SPOT, BRAWL_LEVEL, BRAWL_MOBS = CITY, (700.0, 900.0), 20, 30
BRAWL_PACK = ("forest_wolf", "cultist_acolyte", "bandit_cutthroat", "grave_knight")
MIXED_ROLES = ("social", "wander", "arena", "dungeon")
LINES = ("hello", "anyone up for a dungeon?", "selling gear", "lol", "need a healer", "brb", "nice one", "gg",
         "where is the blacksmith?", "heading to the wastes", "thanks!", "LFG sunken bastion")


@dataclass
class Stats:
    connected: int = 0
    reconnects: int = 0
    msgs_in: int = 0
    msgs_out: int = 0
    bytes_in: int = 0
    bytes_out: int = 0
    snaps: int = 0
    snap_gap_sum: float = 0.0
    snap_gap_max: float = 0.0
    by_code: Counter = field(default_factory=Counter)
    features: Counter = field(default_factory=Counter)
    type_bytes: Counter = field(default_factory=Counter)
    type_count: Counter = field(default_factory=Counter)
    server: dict = field(default_factory=dict)
    messages: list[str] = field(default_factory=list)
    _seen: set = field(default_factory=set)

    @property
    def errors(self) -> int:
        return sum(self.by_code.values())

    def error(self, code: str, text: str = "") -> None:
        self.by_code[code] += 1
        if text and text not in self.messages and len(self.messages) < 8:
            self.messages.append(text)

    def once(self, feature: str, key: str) -> None:
        """Count a feature once per `key` (several bots see the same party, trade, match or instance)."""
        if (feature, key) not in self._seen:
            self._seen.add((feature, key))
            self.features[feature] += 1


class Cohort:
    """Bots that act together (a party, a trading pair, a dungeon group). Lives in one process, so it shares state directly."""

    def __init__(self, role: str) -> None:
        self.role = role
        self.bots: list["Bot"] = []
        self._barriers: dict[str, asyncio.Barrier] = {}
        self.cleared = asyncio.Event()

    async def sync(self, name: str, timeout: float = 15.0) -> None:
        b = self._barriers.setdefault(name, asyncio.Barrier(len(self.bots)))
        try:
            await asyncio.wait_for(b.wait(), timeout)
        except (asyncio.TimeoutError, asyncio.BrokenBarrierError):
            await b.reset()


class Bot:
    def __init__(self, index: int, run_id: str, stats: Stats, rng: random.Random, role: str = "wander",
                 cohort: Cohort | None = None) -> None:
        self.index, self.name = index, f"B{run_id}{index}"
        self.cls = CLASSES[index % len(CLASSES)]
        self.stats, self.rng, self.role = stats, rng, role
        self.dungeon_level = DUNGEON_LEVEL
        self.friended = False
        self.cohort = cohort or Cohort(role)
        self.cohort.bots.append(self)
        self.char_id = 0
        self.ws = None
        self.pending: dict[str, deque] = {}
        self.waiters: list[tuple[tuple[str, ...], asyncio.Future]] = []
        self.tasks: set[asyncio.Task] = set()
        self._reset()

    def _reset(self) -> None:
        self.you, self.pos, self.level, self.gold = 0, (0.0, 0.0), 1, 0
        self.region, self.instance = CITY, None
        self.ents: dict[int, dict] = {}
        self.party: dict | None = None
        self.arena_team: int | None = None
        self.last_snap = 0.0
        self.mode = "idle"
        self.pending.clear()
        self.trade_done, self.arena_in, self.arena_over, self.arena_out = (asyncio.Event() for _ in range(4))
        self.cleared_here = asyncio.Event()
        self.last_trade = 0
        self.dead = False
        self.confirming: set[int] = set()
        self.offered: set[int] = set()
        self.lock_due: set[int] = set()

    def spawn(self, coro) -> None:
        t = asyncio.create_task(coro)
        self.tasks.add(t)
        t.add_done_callback(self.tasks.discard)

    async def send(self, t: str, d: dict) -> None:
        raw = json.dumps({"t": t, "d": d})
        self.stats.msgs_out += 1
        self.stats.bytes_out += len(raw)
        await self.ws.send(raw)

    async def say(self, t: str, d: dict) -> None:
        """Fire a message from a reactive handler; a closing connection is not an error."""
        try:
            await self.send(t, d)
        except Exception:
            pass

    async def expect(self, *types: str, timeout: float = 10.0) -> dict | None:
        for t in types:
            if self.pending.get(t):
                return self.pending[t].popleft()
        fut = asyncio.get_running_loop().create_future()
        self.waiters.append((types, fut))
        try:
            return await asyncio.wait_for(fut, timeout)
        except asyncio.TimeoutError:
            return None
        finally:
            self.waiters = [w for w in self.waiters if w[1] is not fut]

    async def rpc(self, t: str, d: dict, want: str) -> dict:
        await self.send(t, d)
        msg = await self.expect(want, "error")
        if msg is None or msg["t"] != want:
            raise RuntimeError(f"{t}: {msg['d'] if msg else 'timeout'}")
        return msg["d"]

    async def reader(self) -> None:
        async for raw in self.ws:
            self.stats.msgs_in += 1
            self.stats.bytes_in += len(raw)
            msg = json.loads(raw)
            t = msg["t"]
            self.stats.type_bytes[t] += len(raw)
            self.stats.type_count[t] += 1
            if t == "snap":
                self._snap(msg["d"])
            elif t == "ev":
                for e in msg["d"]["list"]:
                    self._event(e)
            elif t == "error" and self.you:
                self.stats.error(msg["d"]["code"], f"{msg['d']['code']}: {msg['d'].get('msg', '')}")
            else:
                self._message(t, msg["d"])
                self._deliver(t, msg)

    def _deliver(self, t: str, msg: dict) -> None:
        for w in self.waiters:
            if t in w[0] and not w[1].done():
                w[1].set_result(msg)
                return
        self.pending.setdefault(t, deque(maxlen=20)).append(msg)

    def _snap(self, d: dict) -> None:
        now = time.monotonic()
        if self.last_snap:
            gap = now - self.last_snap
            self.stats.snaps += 1
            self.stats.snap_gap_sum += gap
            self.stats.snap_gap_max = max(self.stats.snap_gap_max, gap)
        self.last_snap = now
        for e in d["ents"]:
            if e["id"] == self.you:
                if "pos" in e:
                    self.pos = tuple(e["pos"])
                if "state" in e:
                    self.dead = e["state"] == "dead"
                continue
            r = self.ents.setdefault(e["id"], {})
            for src, dst in (("kind", "kind"), ("pos", "pos"), ("team", "team")):
                if src in e:
                    r[dst] = tuple(e[src]) if src == "pos" else e[src]
            if "state" in e:
                r["dead"] = e["state"] == "dead"
        for eid in d["gone"]:
            self.ents.pop(eid, None)

    def _message(self, t: str, d: dict) -> None:
        if t == "party":
            self.party = None if d["id"] is None else d
            if d["id"] is not None and len(d["members"]) == 3:
                self.stats.once("parties_formed", str(d["id"]))
        elif t == "party_invite" and self.role in ("social", "dungeon"):
            self.spawn(self.say("party_accept", {"party": d["party"]}))
        elif t == "trade_request":
            self.spawn(self.say("trade_accept", {"from_id": d["from_id"]}))
        elif t == "trade":
            self._trade(d)
        elif t == "arena_found":
            self.spawn(self._accept_match(d["match"]))
        elif t == "arena_cancelled":
            self.arena_out.set()
        elif t == "region_change":
            self.you = d["you"]  # entity ids change on every region change
            self.region, self.instance, self.ents = d["region"], d.get("instance"), {}
            self.pos = tuple(d["self"]["pos"])
            arena = d.get("arena")
            self.arena_team = arena["team"] if arena else None
            if arena:
                self.arena_over.clear()
                self.arena_in.set()
            else:
                self.arena_out.set()
            if self.instance and not arena:
                self.stats.once("instances_entered", self.instance)

    def _event(self, e: dict) -> None:
        k = e.get("k")
        if k == "dungeon" and e.get("status") == "cleared":
            self.stats.once("instances_cleared", self.instance or "")
            self.cohort.cleared.set()
            self.cleared_here.set()
        elif k == "arena" and e.get("state") == "ended":
            self.stats.once("arena_matches_ended", self.instance or "")
            self.arena_over.set()
        elif k == "friend":
            if e.get("status") == "pending_in":
                self.spawn(self.say("friend_accept", {"char_id": e["char_id"]}))
            elif e.get("status") == "accepted":
                self.stats.once("friends_added", "-".join(map(str, sorted((e["char_id"], self.char_id)))))

    def _trade(self, d: dict) -> None:
        if d["id"] is None:
            self.offered.clear()
            if d["reason"] == "completed":
                self.stats.once("trades_completed", str(self.last_trade))
            else:
                self.stats.features[f"trades_ended_{d['reason']}"] += 1
            self.trade_done.set()
            return
        self.last_trade = d["id"]
        if d["id"] not in self.offered:
            self.offered.add(d["id"])
            self.spawn(self.say("trade_offer", {"items": [], "gold": min(self.gold, self.rng.randint(1, 20))}))
        if not d["mine"]["locked"] and d["id"] not in self.lock_due:
            self.lock_due.add(d["id"])
            self.spawn(self._lock_later(d["id"]))
        if d["mine"]["locked"] and d["theirs"]["locked"] and not d["mine"]["confirmed"] and d["id"] not in self.confirming:
            self.confirming.add(d["id"])
            self.spawn(self.say("trade_confirm", {}))

    async def _lock_later(self, trade_id: int) -> None:
        await asyncio.sleep(0.5)
        await self.say("trade_lock", {})

    async def _accept_match(self, match: int) -> None:
        await asyncio.sleep(self.rng.uniform(0.2, 2.0))
        await self.say("arena_accept", {"match": match})

    def foes(self) -> list[tuple[float, float, int]]:
        out = []
        for e in self.ents.values():
            if e.get("dead") or "pos" not in e:
                continue
            if self.arena_team is not None:
                if e.get("kind") == "player" and e.get("team") != self.arena_team:
                    out.append((*e["pos"], e["id"]))
            elif e.get("kind") == "mob":
                out.append((*e["pos"], e["id"]))
        return out

    async def inputs(self) -> None:
        """One input per 50 ms. idle: stand still; wander/hunt/fight: drift (hunt first leaves the city), then fight the nearest foe in range."""
        heading = self.rng.uniform(0, math.tau)
        next_turn = next_act = seq = 0
        next_at = time.monotonic()
        while True:
            seq += 1
            move, act, select = (0.0, 0.0), None, ...
            foes = self.foes() if self.mode != "idle" else []
            foe = min(foes, key=lambda m: math.hypot(m[0] - self.pos[0], m[1] - self.pos[1]), default=None)
            near = foe is not None and math.hypot(foe[0] - self.pos[0], foe[1] - self.pos[1]) < 15
            if self.mode == "idle":
                pass
            elif near:
                dx, dz = foe[0] - self.pos[0], foe[1] - self.pos[1]
                d = math.hypot(dx, dz)
                move = (dx / d, dz / d) if d > 2.0 else (0.0, 0.0)
                select = foe[2]
                if seq >= next_act:
                    next_act = seq + self.rng.randint(10, 30)
                    act = self.rng.choice(("ab1", "ab2", "ab3", "ab4", "ab5", None, None))
            elif self.mode == "brawl":
                dx, dz = BRAWL_SPOT[0] - self.pos[0], BRAWL_SPOT[1] - self.pos[1]
                d = math.hypot(dx, dz)
                move = (dx / d, dz / d) if d > 4.0 else (0.0, 0.0)
            elif self.mode == "hunt" and self.region == CITY and (
                    d := math.hypot(HUNT_SPOT[0] - self.pos[0], HUNT_SPOT[1] - self.pos[1])) > HUNT_RADIUS:
                move = ((HUNT_SPOT[0] - self.pos[0]) / d, (HUNT_SPOT[1] - self.pos[1]) / d)
            elif self.mode == "fight" and self.instance and self.arena_team is None:
                move = (0.0, 1.0)
            else:
                if seq >= next_turn:
                    next_turn = seq + self.rng.randint(20, 60)
                    heading = math.pi + self.rng.uniform(-1.2, 1.2)
                move = (math.sin(heading), math.cos(heading))
            try:
                msg = {"seq": seq, "move": list(move), "yaw": math.atan2(move[0], move[1]), "act": act}
                if select is not ...:
                    msg["select"] = select
                await self.send("input", msg)
            except Exception:
                return
            next_at += INPUT_DT
            await asyncio.sleep(max(0.0, next_at - time.monotonic()))

    async def play(self, url: str, end: float, session_s: tuple[float, float] | None = None) -> None:
        await asyncio.sleep(self.index * 0.03)
        first = True
        while time.monotonic() < end - 1:
            until = end if session_s is None else min(end, time.monotonic() + self.rng.uniform(*session_s))
            await self.session(url, until, first)
            first = False

    async def session(self, url: str, until: float, first: bool) -> None:
        async with connect(url, max_size=None) as self.ws:
            self._reset()
            reader = asyncio.create_task(self.reader())
            try:
                await self.rpc("hello", {"proto": 2}, "hello_ok")
                if first:
                    await self.rpc("register", {"user": self.name, "pass": "botpassword1"}, "login_ok")
                    char = (await self.rpc("char_create", {"name": self.name, "class": self.cls}, "char_create_ok"))["char"]
                    self.char_id = char["id"]
                else:
                    await self.rpc("login", {"user": self.name, "pass": "botpassword1"}, "login_ok")
                entered = await self.enter()
                self.you, self.pos = entered["you"], tuple(entered["self"]["pos"])
                self.level, self.gold = entered["self"].get("level", 1), entered["self"].get("gold", 0)
                self.region, self.instance = entered["region"], entered.get("instance")
                if first:
                    self.stats.connected += 1
                else:
                    self.stats.reconnects += 1
                inputs = asyncio.create_task(self.inputs())
                try:
                    await asyncio.wait_for(self.routine(), max(0.1, until - time.monotonic()))
                except asyncio.TimeoutError:
                    pass
                finally:
                    inputs.cancel()
            finally:
                reader.cancel()
                for t in list(self.tasks):
                    t.cancel()

    async def enter(self) -> dict:
        for _ in range(20):
            try:
                return await self.rpc("enter_world", {"char_id": self.char_id}, "world_enter")
            except RuntimeError as e:
                if "ALREADY_IN_WORLD" not in str(e):
                    raise
                await asyncio.sleep(0.5)
        raise RuntimeError("enter_world: still in world")

    async def routine(self) -> None:
        await getattr(self, f"do_{self.role}")()

    async def pause(self, lo: float, hi: float) -> None:
        await asyncio.sleep(self.rng.uniform(lo, hi))

    async def do_wander(self) -> None:
        self.mode = "hunt"
        await asyncio.sleep(3600)

    async def do_brawl(self) -> None:
        """Everybody stands on one spot of greenvale and fights a pack of mobs; the first bot keeps the pack at full strength."""
        host = self.cohort.bots[0] is self
        await self.send("dev_set_level", {"level": BRAWL_LEVEL})
        self.mode = "brawl"
        next_chat = time.monotonic() + self.rng.uniform(2, 8)
        while True:
            if self.region != BRAWL_REGION or math.hypot(self.pos[0] - BRAWL_SPOT[0], self.pos[1] - BRAWL_SPOT[1]) > 25:
                if not self.dead and self.instance is None:
                    await self.send("dev_goto", {"region": BRAWL_REGION, "x": BRAWL_SPOT[0], "z": BRAWL_SPOT[1]})
            elif host:
                alive = sum(1 for e in self.ents.values() if e.get("kind") == "mob" and not e.get("dead"))
                if alive < BRAWL_MOBS:
                    await self.send("dev_spawn", {"mob": self.rng.choice(BRAWL_PACK), "count": min(10, BRAWL_MOBS - alive)})
                    self.stats.features["packs_spawned"] += 1
            if time.monotonic() >= next_chat and not self.dead:
                next_chat = time.monotonic() + self.rng.uniform(4, 10)
                await self.send("chat", {"ch": "say", "text": self.rng.choice(LINES)})
                self.stats.features["chat_sent"] += 1
            await asyncio.sleep(1.0)

    async def do_social(self) -> None:
        mates = [b for b in self.cohort.bots if b is not self]
        await self.cohort.sync("ready")
        first = self.cohort.bots[0] is self
        if first and self.party is None:
            for m in mates:
                await self.send("party_invite", {"name": m.name})
                await self.pause(0.3, 1.0)
        if mates and not first and not self.friended:
            self.friended = True
            self.spawn(self.friend_once(self.cohort.bots[0]))
        nxt = {"say": 0.0, "party": 0.0, "global": 0.0, "trade": 0.0, "leave": 0.0}
        gaps = {"say": (6, 18), "party": (10, 30), "global": (20, 60), "trade": (12, 30), "leave": (60, 120)}
        for k in nxt:
            nxt[k] = time.monotonic() + self.rng.uniform(*gaps[k])
        while True:
            now = time.monotonic()
            due = [k for k, t in nxt.items() if t <= now]
            for k in due:
                nxt[k] = now + self.rng.uniform(*gaps[k])
                if k in ("say", "global") or (k == "party" and self.party):
                    await self.send("chat", {"ch": k, "text": self.rng.choice(LINES)})
                    self.stats.features["chat_sent"] += 1
                elif k == "trade" and first and mates:
                    await self.trade_with(mates[0])
                elif k == "leave" and not first and self.party and len(mates) >= 2 and self.rng.random() < 0.5:
                    await self.send("party_leave", {})
                    await self.pause(1, 3)
                    await self.cohort.bots[0].send("party_invite", {"name": self.name})
            await asyncio.sleep(0.5)

    async def friend_once(self, other: "Bot") -> None:
        await self.pause(2, 20)
        await self.send("friend_add", {"name": other.name})

    async def trade_with(self, other: "Bot") -> None:
        self.trade_done.clear()
        await self.send("trade_request", {"char_id": other.char_id})
        try:
            await asyncio.wait_for(self.trade_done.wait(), 15)
        except asyncio.TimeoutError:
            await self.send("trade_cancel", {})

    async def do_arena(self) -> None:
        while True:
            self.mode = "idle"
            self.arena_in.clear()
            self.arena_out.clear()
            await self.send("arena_queue", {"mode": "1v1" if self.rng.random() < 0.7 else "3v3"})
            try:
                await asyncio.wait_for(self.arena_in.wait(), 45)
            except asyncio.TimeoutError:
                await self.send("arena_leave_queue", {})
                await self.pause(1, 3)
                continue
            self.mode = "fight"
            try:
                await asyncio.wait_for(self.arena_over.wait(), 240)
                self.arena_out.clear()
                await asyncio.wait_for(self.arena_out.wait(), 20)
            except asyncio.TimeoutError:
                pass
            self.mode = "idle"
            await self.pause(2, 5)

    async def do_dungeon(self) -> None:
        if self.level < self.dungeon_level:
            await self.send("dev_set_level", {"level": self.dungeon_level})
        await self.cohort.sync("leveled")
        lead = self.cohort.bots[0]
        if self is lead and self.party is None:
            for m in self.cohort.bots[1:]:
                await self.send("party_invite", {"name": m.name})
                await self.pause(0.3, 1.0)
        await self.cohort.sync("partied")
        while True:
            if self.instance is None:
                await self.send("dev_warp", {"id": DUNGEON})
                await self.pause(0.5, 1.5)
                await self.send("dungeon_enter", {"id": DUNGEON})
            self.cohort.cleared.clear()
            self.mode = "fight"
            try:
                await asyncio.wait_for(self.cohort.cleared.wait(), 240)
                await self.pause(2, 4)
            except asyncio.TimeoutError:
                pass
            for _ in range(20):
                if not self.dead:
                    break
                await asyncio.sleep(0.5)
            if self.instance is not None:
                await self.send("dungeon_leave", {})
            self.mode = "idle"
            await self.cohort.sync("left", 10)
            await asyncio.sleep(COMBAT_LOCK_S + 1)


def plan(count: int, scenario: str) -> list[str]:
    """Role of each bot index: `mixed`/`soak` cycle cohorts of every kind; the rest use one role."""
    if scenario == "wander":
        return ["wander"] * count
    if scenario in ("social", "dungeon", "arena", "brawl"):
        return [scenario] * count
    roles: list[str] = []
    for r in itertools.cycle(MIXED_ROLES):
        if len(roles) >= count:
            break
        roles += [r] * min(COHORT_SIZE[r], count - len(roles))
    return roles


async def run(url: str, count: int, duration: float, seed: int | None = None, scenario: str = "wander",
              dungeon_level: int = DUNGEON_LEVEL) -> Stats:
    stats, rng = Stats(), random.Random(seed)
    run_id = secrets.token_hex(2)
    roles = plan(count, scenario)
    size = {**COHORT_SIZE, "arena": COHORT_SIZE["arena"] if scenario in ("mixed", "soak") else 1}
    cohorts: list[Cohort] = []
    bots = []
    for i, role in enumerate(roles):
        if not cohorts or cohorts[-1].role != role or len(cohorts[-1].bots) >= size[role]:
            cohorts.append(Cohort(role))
        bots.append(Bot(i, run_id, stats, random.Random(rng.random()), role, cohorts[-1]))
        bots[-1].dungeon_level = dungeon_level
    for c in cohorts:
        if c.role == "dungeon" and len(c.bots) < 3:
            for b in c.bots:
                b.role = "wander"
    end = time.monotonic() + duration
    soak = (25.0, 50.0) if scenario == "soak" else None

    async def one(b: Bot) -> None:
        try:
            await b.play(url, end, soak)
        except Exception as e:
            stats.error("EXC", f"bot {b.index} ({b.role}): {type(e).__name__}: {e}")

    mon = asyncio.create_task(server_stats(url, stats, end))
    await asyncio.gather(*(one(b) for b in bots))
    await mon
    return stats


async def server_stats(url: str, stats: Stats, end: float) -> None:
    """Server tick cost over the run, via dev_stats (needs HAELION_DEV_CHEATS=1 on the server)."""
    try:
        async with connect(url, max_size=None) as ws:
            await ws.send(json.dumps({"t": "hello", "d": {"proto": 2}}))
            await ws.recv()
            await ws.send(json.dumps({"t": "dev_stats", "d": {"reset": True}}))
            first = json.loads(await ws.recv())
            if first["t"] != "dev_stats":
                return
            await asyncio.sleep(max(0.0, end - time.monotonic()))
            await ws.send(json.dumps({"t": "dev_stats", "d": {}}))
            stats.server = json.loads(await ws.recv())["d"]
    except Exception:
        pass


def summary(s: Stats, count: int, elapsed: float) -> str:
    gap = s.snap_gap_sum / s.snaps * 1000 if s.snaps else 0.0
    n = max(count, 1)
    lines = [f"bots connected: {s.connected}/{count} (reconnects {s.reconnects})",
             f"errors: {s.errors} {dict(s.by_code)}",
             f"snapshot interval avg/max: {gap:.1f} / {s.snap_gap_max * 1000:.1f} ms",
             f"msgs/s in: {s.msgs_in / elapsed:.0f}  out: {s.msgs_out / elapsed:.0f}",
             f"bytes/s in: {s.bytes_in / elapsed:.0f}  out: {s.bytes_out / elapsed:.0f}"
             f"  (per client in {s.bytes_in / elapsed / n / 1024:.2f} KB/s, out {s.bytes_out / elapsed / n / 1024:.2f} KB/s)"]
    if s.server:
        lines.append(f"server tick avg/p95/max: {s.server['cost_avg_ms']:.2f} / {s.server.get('cost_p95_ms', 0.0):.2f} / "
                     f"{s.server['cost_max_ms']:.2f} ms over {s.server['ticks']} ticks")
    else:
        lines.append("server tick avg/max: n/a (server needs HAELION_DEV_CHEATS=1)")
    lines.append(f"features: {dict(s.features)}")
    top = ", ".join(f"{t} {b / elapsed / n / 1024:.2f} KB/s ({s.type_count[t] / elapsed / n:.1f}/s)"
                    for t, b in s.type_bytes.most_common(6))
    lines.append(f"incoming bytes per client by type: {top}")
    lines += [f"  error: {m}" for m in s.messages]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description="Headless Haelion bot clients")
    ap.add_argument("--url", default="ws://127.0.0.1:7777")
    ap.add_argument("--count", type=int, default=10)
    ap.add_argument("--duration", type=float, default=30.0)
    ap.add_argument("--scenario", choices=SCENARIOS, default="wander")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--dungeon-level", type=int, default=DUNGEON_LEVEL, help="level the dungeon bots cheat themselves to")
    args = ap.parse_args()
    t0 = time.monotonic()
    stats = asyncio.run(run(args.url, args.count, args.duration, args.seed, args.scenario, args.dungeon_level))
    print(summary(stats, args.count, time.monotonic() - t0))


if __name__ == "__main__":
    main()
