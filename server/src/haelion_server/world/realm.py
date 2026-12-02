import itertools
import math
from typing import Any

from ..data import GameData
from .entities import Player
from .region import Waypoint
from .stats import char_state
from .world import CITY, World

COMBAT_LOCK_S = 5.0


class TravelError(Exception):
    def __init__(self, code: str, msg: str) -> None:
        super().__init__(msg)
        self.code, self.msg = code, msg


class Realm:
    """All regions: one World simulation each, ticked together; routes players between them."""

    def __init__(self, data: GameData, tick_rate: int = 20, rng: Any = None) -> None:
        ids = itertools.count(1)
        self.data = data
        self.tick_rate = tick_rate
        self.tick_no = 0
        self.worlds = {rid: World(data, rid, tick_rate, rng, realm=self, ids=ids) for rid in data.regions}
        self.waypoints: dict[str, tuple[str, Waypoint]] = {
            wp.id: (rid, wp) for rid, w in self.worlds.items() for wp in w.region.waypoints}

    def of(self, p: Player) -> World:
        return self.worlds[p.region]

    def all_players(self) -> list[Player]:
        return [p for w in self.worlds.values() for p in w.players.values()]

    def has_char(self, char_id: int) -> bool:
        return any(w.has_char(char_id) for w in self.worlds.values())

    def enter(self, session: Any, char: dict[str, Any]) -> tuple[Player, dict[str, Any]]:
        """Unknown or missing regions fall back to the capital; a dead character wakes up in its last city."""
        rid = CITY
        if char.get("entered") and char["region"] in self.worlds:
            rid = char["region"]
            if char["hp"] <= 0:
                last = char.get("last_city")
                rid = last if last in self.worlds and self.worlds[last].region.city else CITY
        return self.worlds[rid].enter(session, char)

    def leave(self, session: Any) -> Player | None:
        p = session.player
        return self.of(p).leave(session) if p is not None else None

    def tick(self, tick: int) -> None:
        self.tick_no = tick
        for w in self.worlds.values():
            w.tick(tick)
        for w in self.worlds.values():
            pending, w.transfers = w.transfers, []
            for p, rid, exit_id in pending:
                self.transfer(p, rid, exit_id)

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

    def _relocate(self, p: Player, dst: World, x: float, z: float, yaw: float) -> None:
        src = self.of(p)
        src.release(p)
        src.combat.projectiles = [pr for pr in src.combat.projectiles if pr.owner is not p]
        src.combat.dead.pop(p.id, None)
        dst.adopt(p, x, z, yaw)
        char = {"id": p.char_id, "name": p.name, "class": p.proto, "level": p.level}
        p.session.send_nowait("region_change", {"region": p.region, "you": p.id, "self": char_state(self.data, char, p)})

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
