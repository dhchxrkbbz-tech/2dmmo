import itertools
import math
import time
from dataclasses import dataclass
from typing import Any

from ..data import GameData
from .entities import Player
from .party import Parties
from .region import Waypoint
from .stats import char_state
from .trade import Trades
from .world import CITY, World

COMBAT_LOCK_S = 5.0


class TravelError(Exception):
    def __init__(self, code: str, msg: str) -> None:
        super().__init__(msg)
        self.code, self.msg = code, msg


@dataclass
class Instance:
    id: str
    dungeon_id: str
    owner: int  # char id
    world: World
    empty_since: float | None = None


class Realm:
    """All regions: one World simulation each, ticked together; routes players between them."""

    def __init__(self, data: GameData, tick_rate: int = 20, rng: Any = None) -> None:
        self._ids = itertools.count(1)
        self._rng = rng
        self._serial = itertools.count(1)
        self.data = data
        self.tick_rate = tick_rate
        self.tick_no = 0
        self.clock = time.monotonic
        self.worlds = {rid: World(data, rid, tick_rate, rng, realm=self, ids=self._ids)
                       for rid, r in data.regions.items() if not r.get("instance")}
        self.instances: dict[str, Instance] = {}
        self.owned: dict[int, Instance] = {}  # char id -> the instance it owns (at most one)
        self._dungeon_of = {d["region"]: did for did, d in data.dungeons.items()}
        self.parties = Parties(self)
        self.trades = Trades(self)
        self.waypoints: dict[str, tuple[str, Waypoint]] = {
            wp.id: (rid, wp) for rid, w in self.worlds.items() for wp in w.region.waypoints}

    def of(self, p: Player) -> World:
        return self.instances[p.instance].world if p.instance else self.worlds[p.region]

    def _all_worlds(self) -> list[World]:
        return [*self.worlds.values(), *(i.world for i in self.instances.values())]

    def all_players(self) -> list[Player]:
        return [p for w in self._all_worlds() for p in w.players.values()]

    def has_char(self, char_id: int) -> bool:
        return any(w.has_char(char_id) for w in self._all_worlds())

    def enter(self, session: Any, char: dict[str, Any]) -> tuple[Player, dict[str, Any]]:
        player, state = self._enter(session, char)
        self.parties.on_enter(player)
        return player, state

    def _enter(self, session: Any, char: dict[str, Any]) -> tuple[Player, dict[str, Any]]:
        """Unknown or missing regions fall back to the capital; a dead character wakes up in its last city.
        A character saved inside a dungeon rejoins its instance if it still exists, else stands at the portal."""
        rid = CITY
        if char.get("entered"):
            region = char["region"]
            did = self._dungeon_of.get(region)
            if did is not None:
                inst = self.owned.get(char["id"])
                if inst is not None and inst.dungeon_id == did:
                    return inst.world.enter(session, char)
                ent = self.data.dungeons[did]["entrance"]
                region = ent["region"]
                char = {**char, "region": region, "pos_x": ent["arrive"][0], "pos_z": ent["arrive"][1], "yaw": 0.0}
            if region in self.worlds:
                rid = region
                if char["hp"] <= 0:
                    last = char.get("last_city")
                    rid = last if last in self.worlds and self.worlds[last].region.city else CITY
        return self.worlds[rid].enter(session, char)

    def leave(self, session: Any) -> Player | None:
        p = session.player
        if p is None:
            return None
        left = self.of(p).leave(session)
        self.parties.on_leave(p)
        self.trades.cancel_for(p, "disconnect")
        return left

    def tick(self, tick: int) -> None:
        self.tick_no = tick
        worlds = [*self.worlds.values(), *(i.world for i in self.instances.values() if i.world.players)]
        for w in worlds:
            w.tick(tick)
        for w in worlds:
            pending, w.transfers = w.transfers, []
            for p, rid, exit_id in pending:
                if rid:
                    self.transfer(p, rid, exit_id)
                else:
                    try:
                        self.dungeon_leave(p)
                    except TravelError:
                        pass
        self._reap_instances()
        self.parties.tick()
        self.trades.tick()

    def _reap_instances(self) -> None:
        now = self.clock()
        for inst in list(self.instances.values()):
            if inst.world.players:
                inst.empty_since = None
            elif inst.empty_since is None:
                inst.empty_since = now
            elif now - inst.empty_since >= self.data.dungeons[inst.dungeon_id]["empty_timeout_s"]:
                self._destroy(inst)

    def _destroy(self, inst: Instance) -> None:
        self.instances.pop(inst.id, None)
        if self.owned.get(inst.owner) is inst:
            del self.owned[inst.owner]

    def dungeon_enter(self, p: Player, did: Any) -> None:
        """Move `p` into its own instance of dungeon `did` (a fresh one, or its still-running uncleared one)."""
        d = self.data.dungeons.get(did) if isinstance(did, str) else None
        if d is None:
            raise TravelError("INVALID_INPUT", "unknown dungeon")
        if p.state == "dead" or p.instance is not None:
            raise TravelError("INVALID_INPUT", "dead characters and characters inside a dungeon cannot enter one")
        ent = d["entrance"]
        if p.region != ent["region"] or math.hypot(p.x - ent["pos"][0], p.z - ent["pos"][1]) > ent["radius"]:
            raise TravelError("NOT_AT_ENTRANCE", "stand at the dungeon entrance")
        if p.level < d["min_level"]:
            raise TravelError("LEVEL_TOO_LOW", f"requires level {d['min_level']}")
        w = self.of(p)
        if w.tick_no - p.combat_tick < round(COMBAT_LOCK_S * self.tick_rate):
            raise TravelError("IN_COMBAT", "cannot enter a dungeon while in combat")
        inst = self.owned.get(p.char_id)
        if inst is not None and (inst.dungeon_id != did or inst.world.cleared):
            del self.owned[p.char_id]  # an occupied one lives on until it is empty and reaped
            if not inst.world.players:
                self._destroy(inst)
            inst = None
        if inst is None:
            iid = f"{did}#{next(self._serial)}"
            world = World(self.data, d["region"], self.tick_rate, self._rng, realm=self, ids=self._ids, instance_id=iid)
            inst = self.instances[iid] = self.owned[p.char_id] = Instance(iid, did, p.char_id, world)
        if len(inst.world.players) >= d["max_players"]:
            raise TravelError("INVALID_INPUT", "the dungeon is full")
        inst.empty_since = None
        (x, z) = inst.world.region.spawn
        self._relocate(p, inst.world, x, z, 0.0)

    def dungeon_leave(self, p: Player) -> None:
        """Back to the portal in the entrance region; a cleared, now empty instance is destroyed on the spot."""
        if p.instance is None or p.state == "dead":
            raise TravelError("INVALID_INPUT", "not in a dungeon, or dead")
        inst = self.instances[p.instance]
        ent = self.data.dungeons[inst.dungeon_id]["entrance"]
        (x, z), (px, pz) = ent["arrive"], ent["pos"]
        self._relocate(p, self.worlds[ent["region"]], x, z, math.atan2(x - px, z - pz))
        if inst.world.cleared and not inst.world.players:
            self._destroy(inst)

    def transfer(self, p: Player, rid: str, exit_id: str | None) -> None:
        """Move a player to another region: arrive at the target exit (facing away), or respawn when exit_id is None."""
        dst = self.worlds[rid]
        if self.of(p).players.get(p.id) is not p:
            return
        if exit_id is None:
            (x, z), yaw, p.hp = dst.region.respawn, 0.0, p.hp_max
        else:
            ex = dst.region.exit(exit_id)
            (x, z), yaw = ex.arrive, math.atan2(ex.arrive[0] - ex.x, ex.arrive[1] - ex.z)
        self._relocate(p, dst, x, z, yaw)
        if exit_id is None:
            dst.combat._emit(x, z, {"k": "respawn", "id": p.id, "pos": [round(x, 2), round(z, 2)]})

    def in_combat(self, p: Player) -> bool:
        return self.of(p).tick_no - p.combat_tick < round(COMBAT_LOCK_S * self.tick_rate)

    def _relocate(self, p: Player, dst: World, x: float, z: float, yaw: float) -> None:
        self.trades.cancel_for(p, "region")
        src = self.of(p)
        src.release(p)
        src.combat.projectiles = [pr for pr in src.combat.projectiles if pr.owner is not p]
        src.combat.dead.pop(p.id, None)
        dst.adopt(p, x, z, yaw)
        char = {"id": p.char_id, "name": p.name, "class": p.proto, "level": p.level}
        msg = {"region": p.region, "you": p.id, "self": char_state(self.data, char, p)}
        if p.instance:
            msg["instance"] = p.instance
        p.session.send_nowait("region_change", msg)

    def teleport(self, p: Player, wp_id: Any) -> None:
        if not isinstance(wp_id, str) or wp_id not in self.waypoints:
            raise TravelError("INVALID_INPUT", "unknown waypoint")
        w = self.of(p)
        if p.state == "dead":
            raise TravelError("INVALID_INPUT", "dead characters cannot teleport")
        if not w.region.city and not any(
                wp.id in p.waypoints and math.hypot(p.x - wp.x, p.z - wp.z) <= wp.radius for wp in w.region.waypoints):
            raise TravelError("NOT_AT_WAYPOINT", "stand at a discovered waypoint or in a city")
        if wp_id not in p.waypoints:
            raise TravelError("NOT_DISCOVERED", "waypoint not discovered yet")
        if w.tick_no - p.combat_tick < round(COMBAT_LOCK_S * self.tick_rate):
            raise TravelError("IN_COMBAT", "cannot teleport while in combat")
        rid, wp = self.waypoints[wp_id]
        if rid == p.region:
            w.teleport_to(p, wp.x, wp.z)
        else:
            self._relocate(p, self.worlds[rid], wp.x, wp.z, p.yaw)
