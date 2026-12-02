import math
import random
import time
from typing import Any

from ..data import GameData
from .entities import PLAYER_RADIUS, Entity, Player
from .region import Region
from .snapshot import build_snapshot
from .spatial import SpatialGrid
from .stats import attributes, char_state, derived

INPUT_RATE_FACTOR = 3


class World:
    def __init__(self, data: GameData, region_id: str = "start", tick_rate: int = 20) -> None:
        self.data = data
        self.region = Region.from_data(data.regions[region_id])
        self.tick_rate = tick_rate
        self.aoi = float(data.balance["aoi_radius_m"])
        self.grid = SpatialGrid(self.aoi)
        self.entities: dict[int, Entity] = {}
        self.players: dict[int, Player] = {}
        self.tick_no = 0
        self._next_id = 1
        self._spawn_mobs()

    def _new_id(self) -> int:
        eid = self._next_id
        self._next_id += 1
        return eid

    def _add(self, e: Entity) -> None:
        e.refresh_sig()
        self.entities[e.id] = e
        self.grid.update(e.id, e.x, e.z)

    def _spawn_mobs(self) -> None:
        rng = random.Random(self.region.id)
        for sp in self.region.mob_spawns:
            mob = self.data.mobs[sp["mob"]]
            cx, cz = sp["pos"]
            for _ in range(int(sp["count"])):
                x, z = cx, cz
                for _ in range(20):
                    a, d = rng.uniform(0, math.tau), sp["radius"] * math.sqrt(rng.random())
                    x, z = cx + math.cos(a) * d, cz + math.sin(a) * d
                    if not self.region.blocked(x, z, 0.5):
                        break
                self._add(Entity(self._new_id(), "mob", sp["mob"], x, z, rng.uniform(-math.pi, math.pi),
                                 mob["hp"], mob["hp"]))

    def has_char(self, char_id: int) -> bool:
        return any(p.char_id == char_id for p in self.players.values())

    def enter(self, session: Any, char: dict[str, Any]) -> tuple[Player, dict[str, Any]]:
        attrs = attributes(self.data, char["class"], char["level"])
        hp_max = derived(self.data, char["class"], attrs)["hp"]
        x, z = self.region.spawn
        p = Player(self._new_id(), "player", char["class"], x, z, 0.0, hp_max, hp_max,
                   session=session, char_id=char["id"],
                   speed=float(self.data.balance["player"]["move_speed_mps"]))
        self._add(p)
        self.players[p.id] = p
        session.player = p
        return p, char_state(self.data, char, p)

    def leave(self, session: Any) -> None:
        p = session.player
        if p is None:
            return
        session.player = None
        self.players.pop(p.id, None)
        self.entities.pop(p.id, None)
        self.grid.remove(p.id)

    def queue_input(self, p: Player, seq: int, move: tuple[float, float], yaw: float) -> bool:
        """Queue one input; False means the client is flooding and should be dropped."""
        now = time.monotonic()
        if now - p.window_start >= 1.0:
            p.window_start, p.window_count = now, 0
        p.window_count += 1
        if p.window_count > INPUT_RATE_FACTOR * self.tick_rate:
            return False
        if seq > p.last_queued_seq:
            p.last_queued_seq = seq
            p.inputs.append((seq, move, yaw))
        return True

    def _step(self, p: Player) -> None:
        dt = 1.0 / self.tick_rate
        if not p.inputs:
            return
        seq, (mx, mz), yaw = p.inputs.popleft()
        p.ack = seq
        length = math.hypot(mx, mz)
        if length > 1.0:
            mx, mz = mx / length, mz / length
        p.yaw = math.remainder(yaw, math.tau)
        if length > 0:
            p.x, p.z = self.region.resolve(p.x + mx * p.speed * dt, p.z + mz * p.speed * dt, PLAYER_RADIUS)
            self.grid.update(p.id, p.x, p.z)
        p.state = "move" if length > 0 else "idle"
        p.refresh_sig()

    def tick(self, tick: int) -> None:
        self.tick_no = tick
        for p in self.players.values():
            self._step(p)
        for p in self.players.values():
            snap = build_snapshot(p, self.grid, self.entities, self.aoi, tick)
            if snap is not None:
                p.session.send_nowait("snap", snap)
