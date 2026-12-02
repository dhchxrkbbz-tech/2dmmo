import math
import random
import time
from typing import Any

from ..ai.system import MobAI
from ..combat.system import Combat
from ..data import ATTRS, GameData
from .entities import PLAYER_RADIUS, Entity, Player
from .region import Region
from .snapshot import build_snapshot, save_sig
from .spatial import SpatialGrid
from . import inventory, loot
from .stats import char_state, stats_for

INPUT_RATE_FACTOR = 3


class World:
    def __init__(self, data: GameData, region_id: str = "start", tick_rate: int = 20, rng: Any = None) -> None:
        self.data = data
        self.combat = Combat(self, rng)
        self.item_rng = random.Random()  # loot rolls and enhancement outcomes
        self.ai = MobAI(self, random.Random("ai"))
        self.region = Region.from_data(data.regions[region_id])
        self.tick_rate = tick_rate
        self.aoi = float(data.balance["aoi_radius_m"])
        self.grid = SpatialGrid(self.aoi)
        self.entities: dict[int, Entity] = {}
        self.players: dict[int, Player] = {}
        self.tick_no = 0
        self._next_id = 1
        self.mobs: list[Entity] = []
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
        self._rng = random.Random(self.region.id)
        for sp in self.region.mob_spawns:
            for _ in range(int(sp["count"])):
                self.spawn_mob(sp)

    def spawn_mob(self, sp: Any) -> Entity:
        mob = self.data.mobs[sp["mob"]]
        x, z = self.spawn_pos(sp)
        m = Entity(self._new_id(), "mob", sp["mob"], x, z, self._rng.uniform(-math.pi, math.pi),
                   mob["hp"], mob["hp"], level=mob["level"], atk=mob["attack"],
                   defense=mob["defense"], spawn=sp, home=(x, z))
        self._add(m)
        self.mobs.append(m)
        return m

    def spawn_pos(self, sp: Any) -> tuple[float, float]:
        cx, cz = sp["pos"]
        x, z = cx, cz
        for _ in range(20):
            a, d = self._rng.uniform(0, math.tau), sp["radius"] * math.sqrt(self._rng.random())
            x, z = cx + math.cos(a) * d, cz + math.sin(a) * d
            if not self.region.blocked(x, z, 0.5):
                break
        return x, z

    def in_city(self, p: Player) -> bool:
        zone = self.region.city_zone
        return zone is not None and math.hypot(p.x - zone[0], p.z - zone[1]) <= zone[2]

    def has_char(self, char_id: int) -> bool:
        return any(p.char_id == char_id for p in self.players.values())

    def enter(self, session: Any, char: dict[str, Any]) -> tuple[Player, dict[str, Any]]:
        alloc = {a: char.get(f"alloc_{a}", 0) for a in ATTRS}
        bag, equip = inventory.load(self.data, char.get("items", ()))
        _, stats = stats_for(self.data, char["class"], char["level"], alloc, equip)
        hp_max = stats["hp"]
        x, z, yaw, hp = *self.region.spawn, 0.0, hp_max
        if char.get("entered"):
            sx, sz = char["pos_x"], char["pos_z"]
            hp = min(int(char["hp"]), hp_max)
            if char["region"] == self.region.id and not self.region.blocked(sx, sz, PLAYER_RADIUS):
                x, z, yaw = sx, sz, char["yaw"]
            if hp <= 0:
                (x, z), yaw, hp = self.region.respawn, 0.0, hp_max
        p = Player(self._new_id(), "player", char["class"], x, z, yaw, hp, hp_max,
                   xp=char.get("xp", 0), free_points=char.get("free_points", 0), alloc=alloc, gold=char.get("gold", 0), bag=bag, equip=equip,
                   eq=inventory.visible(self.data, equip), last_city=char.get("last_city", self.region.id), session=session, char_id=char["id"],
                   speed=float(self.data.balance["player"]["move_speed_mps"]),
                   level=char["level"], atk=stats["attack"], defense=stats["defense"], crit=stats["crit"],
                   atk_speed=stats["atk_speed"])
        self._add(p)
        self.players[p.id] = p
        session.player = p
        p.saved_sig = save_sig(p, self.region.id) if char.get("entered") else None
        return p, char_state(self.data, char, p)

    def leave(self, session: Any) -> Player | None:
        p = session.player
        if p is None:
            return None
        session.player = None
        self.players.pop(p.id, None)
        self.entities.pop(p.id, None)
        self.grid.remove(p.id)
        return p

    def queue_input(self, p: Player, seq: int, move: tuple[float, float], yaw: float,
                    act: str | None = None, target: tuple[float, float] | None = None) -> bool:
        """Queue one input; False means the client is flooding and should be dropped."""
        now = time.monotonic()
        if now - p.window_start >= 1.0:
            p.window_start, p.window_count = now, 0
        p.window_count += 1
        if p.window_count > INPUT_RATE_FACTOR * self.tick_rate:
            return False
        if seq > p.last_queued_seq:
            p.last_queued_seq = seq
            p.inputs.append((seq, move, yaw, act, target))
        return True

    def _step(self, p: Player) -> None:
        dt = 1.0 / self.tick_rate
        if not p.inputs:
            return
        seq, (mx, mz), yaw, act, target = p.inputs.popleft()
        p.ack = seq
        if self.combat.locked(p):
            return
        length = math.hypot(mx, mz)
        if length > 1.0:
            mx, mz = mx / length, mz / length
        p.yaw = math.remainder(yaw, math.tau)
        if act == "dodge":
            self.combat.act(p, act, target, (mx, mz))
        if p.dodge is None:
            if length > 0:
                p.x, p.z = self.region.resolve(p.x + mx * p.speed * dt, p.z + mz * p.speed * dt, PLAYER_RADIUS)
                self.grid.update(p.id, p.x, p.z)
            p.state = "move" if length > 0 else "idle"
            if act and act != "dodge":
                self.combat.act(p, act, target, (mx, mz))
        p.refresh_sig()

    def tick(self, tick: int) -> None:
        self.tick_no = tick
        for p in self.players.values():
            self._step(p)
        for p in self.players.values():
            loot.expire(self, p)
            if p.last_city != self.region.id and self.in_city(p):
                p.last_city = self.region.id
        self.ai.tick(tick)
        self.combat.tick(tick)
        for p in self.players.values():
            snap = build_snapshot(p, self.grid, self.entities, self.aoi, tick)
            if snap is not None:
                p.session.send_nowait("snap", snap)
        self.combat.flush()
