import argparse
import asyncio
import json
import math
import random
import secrets
import time
from dataclasses import dataclass, field

from websockets.asyncio.client import connect

INPUT_DT = 0.05
CLASSES = ("warrior", "ranger", "cleric")


@dataclass
class Stats:
    connected: int = 0
    errors: int = 0
    msgs_in: int = 0
    msgs_out: int = 0
    snaps: int = 0
    snap_gap_sum: float = 0.0
    snap_gap_max: float = 0.0
    messages: list[str] = field(default_factory=list)

    def error(self, text: str) -> None:
        self.errors += 1
        if len(self.messages) < 5:
            self.messages.append(text)


class Bot:
    def __init__(self, index: int, run_id: str, stats: Stats, rng: random.Random) -> None:
        self.name = f"B{run_id}{index}"
        self.cls = CLASSES[index % len(CLASSES)]
        self.stats, self.rng = stats, rng
        self.ws = None
        self.you = 0
        self.pos = (0.0, 0.0)
        self.mobs: dict[int, tuple[float, float]] = {}
        self.last_snap = 0.0
        self.replies: asyncio.Queue = asyncio.Queue()

    async def send(self, t: str, d: dict) -> None:
        self.stats.msgs_out += 1
        await self.ws.send(json.dumps({"t": t, "d": d}))

    async def rpc(self, t: str, d: dict, want: str) -> dict:
        await self.send(t, d)
        msg = await asyncio.wait_for(self.replies.get(), 10)
        if msg["t"] != want:
            raise RuntimeError(f"{t}: {msg['d']}")
        return msg["d"]

    async def reader(self) -> None:
        async for raw in self.ws:
            self.stats.msgs_in += 1
            msg = json.loads(raw)
            if msg["t"] == "snap":
                self._snap(msg["d"])
            elif msg["t"] == "error" and self.you:
                self.stats.error(msg["d"]["code"])
            elif msg["t"] != "ev":
                self.replies.put_nowait(msg)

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
            elif "pos" in e and (e.get("kind") == "mob" or e["id"] in self.mobs):
                self.mobs[e["id"]] = tuple(e["pos"])
        for eid in d["gone"]:
            self.mobs.pop(eid, None)

    def nearest_mob(self) -> tuple[float, float] | None:
        if not self.mobs:
            return None
        return min(self.mobs.values(), key=lambda m: math.hypot(m[0] - self.pos[0], m[1] - self.pos[1]))

    async def play(self, url: str, duration: float) -> None:
        async with connect(url, max_size=None) as self.ws:
            reader = asyncio.create_task(self.reader())
            try:
                await self.rpc("register", {"user": self.name, "pass": "botpassword1"}, "login_ok")
                char = (await self.rpc("char_create", {"name": self.name, "class": self.cls}, "char_create_ok"))["char"]
                entered = await self.rpc("enter_world", {"char_id": char["id"]}, "world_enter")
                self.you, self.pos = entered["you"], tuple(entered["self"]["pos"])
                self.stats.connected += 1
                await self.loop(duration)
            finally:
                reader.cancel()

    async def loop(self, duration: float) -> None:
        """One input per 50 ms: wander (drifting toward the mobs), then fight the nearest mob in range."""
        heading = self.rng.uniform(0, math.tau)
        next_turn = next_act = 0
        seq, end = 0, time.monotonic() + duration
        next_at = time.monotonic()
        while time.monotonic() < end:
            seq += 1
            mob = self.nearest_mob()
            near = mob is not None and math.hypot(mob[0] - self.pos[0], mob[1] - self.pos[1]) < 15
            if seq >= next_turn and not near:
                next_turn = seq + self.rng.randint(20, 60)
                heading = math.pi + self.rng.uniform(-1.2, 1.2)
            if near:
                dx, dz = mob[0] - self.pos[0], mob[1] - self.pos[1]
                d = math.hypot(dx, dz)
                move = (dx / d, dz / d) if d > 2.0 else (0.0, 0.0)
            else:
                move = (math.sin(heading), math.cos(heading))
            act = target = None
            if near and seq >= next_act:
                next_act = seq + self.rng.randint(10, 30)
                act = self.rng.choice(("attack", "attack", "attack", "ab1", "ab2", "dodge"))
                target = list(mob)
            yaw = math.atan2(move[0], move[1])
            await self.send("input", {"seq": seq, "move": list(move), "yaw": yaw, "act": act, "target": target})
            next_at += INPUT_DT
            await asyncio.sleep(max(0.0, next_at - time.monotonic()))


async def run(url: str, count: int, duration: float, seed: int | None = None) -> Stats:
    stats, rng = Stats(), random.Random(seed)
    run_id = secrets.token_hex(2)

    async def one(i: int) -> None:
        try:
            await Bot(i, run_id, stats, random.Random(rng.random())).play(url, duration)
        except Exception as e:
            stats.error(f"bot {i}: {type(e).__name__}: {e}")

    await asyncio.gather(*(one(i) for i in range(count)))
    return stats


def summary(s: Stats, count: int, elapsed: float) -> str:
    gap = s.snap_gap_sum / s.snaps * 1000 if s.snaps else 0.0
    lines = [f"bots connected: {s.connected}/{count}", f"errors: {s.errors}",
             f"snapshot interval avg/max: {gap:.1f} / {s.snap_gap_max * 1000:.1f} ms",
             f"msgs/s in: {s.msgs_in / elapsed:.0f}  out: {s.msgs_out / elapsed:.0f}"]
    lines += [f"  error: {m}" for m in s.messages]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description="Headless Haelion bot clients")
    ap.add_argument("--url", default="ws://127.0.0.1:7777")
    ap.add_argument("--count", type=int, default=10)
    ap.add_argument("--duration", type=float, default=30.0)
    args = ap.parse_args()
    t0 = time.monotonic()
    stats = asyncio.run(run(args.url, args.count, args.duration))
    print(summary(stats, args.count, time.monotonic() - t0))


if __name__ == "__main__":
    main()
