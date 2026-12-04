import itertools
import math
import time
from dataclasses import dataclass
from typing import Any

from ..data import GameData
from .arena import Arena
from .entities import Player
from .environment import Environment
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
    party: int | None = None  # group dungeons: the party that owns the instance
    arena: Any = None  # arena matches: the Duel (dungeon_id is empty then)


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
        self.utc = time.time  # wall clock for quest days and raid lockouts
        self.worlds = {rid: World(data, rid, tick_rate, rng, realm=self, ids=self._ids)
                       for rid, r in data.regions.items() if not r.get("instance")}
        self.instances: dict[str, Instance] = {}
        self.owned: dict[int, Instance] = {}  # char id -> the solo instance it owns (at most one)
        self.by_party: dict[tuple[int, str], Instance] = {}  # (party id, dungeon) -> the party's group instance
        self.expel: dict[int, float] = {}  # char id -> when a non-member inside a group instance is put out
        self.mutes: dict[int, float] = {}  # account id -> utc time the admin mute ends (in memory, cleared on restart)
        self.leaving: dict[int, Any] = {}  # char id -> asyncio.Event set once its final save after a disconnect is done
        self._dungeon_of = {d["region"]: did for did, d in data.dungeons.items()}
        self.parties = Parties(self)
        self.trades = Trades(self)
        self.urgent_saves: dict[int, Any] = {}  # entity id -> player Persistence saves on the next tick, not at the 30 s batch
        self.arena = Arena(self)
        self.env = Environment(self)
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
                inst = self._own_instance(char["id"], did)
                if inst is not None and len(inst.world.players) < self.data.dungeons[did]["max_players"]:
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

    def _own_instance(self, char_id: int, did: str) -> Instance | None:
        """The running instance of `did` that this character belongs to: its own (solo) or its party's (group)."""
        if self.data.dungeons[did]["max_players"] == 1:
            inst = self.owned.get(char_id)
            return inst if inst is not None and inst.dungeon_id == did else None
        party = self.parties.of_char.get(char_id)
        return self.by_party.get((party.id, did)) if party is not None else None

    def leave(self, session: Any) -> Player | None:
        p = session.player
        if p is None:
            return None
        self.expel.pop(p.char_id, None)
        world = self.of(p)
        left = world.leave(session)
        self.arena.on_leave(p, world)
        self.parties.on_leave(p)
        self.trades.cancel_for(p, "disconnect")
        return left

    def tick(self, tick: int) -> None:
        self.tick_no = tick
        self.arena.tick()
        self.env.tick()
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
        self._expel_non_members()
        self.parties.tick()
        self.trades.tick()

    def _reap_instances(self) -> None:
        now = self.clock()
        for inst in list(self.instances.values()):
            if inst.arena is not None:
                continue
            if inst.world.players:
                inst.empty_since = None
            elif inst.empty_since is None:
                inst.empty_since = now
            elif now - inst.empty_since >= self.data.dungeons[inst.dungeon_id]["empty_timeout_s"]:
                self._destroy(inst)

    def _expel_non_members(self) -> None:
        """A player inside a party instance without being in that party is put out after `dungeon_expel_s`."""
        now, secs = self.clock(), self.data.balance["party"]["dungeon_expel_s"]
        for inst in self.instances.values():
            if inst.party is None:
                continue
            for p in list(inst.world.players.values()):
                party = self.parties.of(p)
                due = self.expel.get(p.char_id)
                if party is not None and party.id == inst.party:
                    self.expel.pop(p.char_id, None)
                elif due is None:
                    self.expel[p.char_id] = now + secs
                    inst.world.combat._emit_own(p, {"k": "dungeon", "id": inst.dungeon_id, "status": "expelled",
                                                    "in_s": secs})
                elif now >= due:
                    try:
                        self.dungeon_leave(p)
                    except TravelError:
                        pass  # dead: tried again next tick, once alive

    def _destroy(self, inst: Instance) -> None:
        self.instances.pop(inst.id, None)
        if self.owned.get(inst.owner) is inst:
            del self.owned[inst.owner]
        if inst.party is not None and self.by_party.get((inst.party, inst.dungeon_id)) is inst:
            del self.by_party[(inst.party, inst.dungeon_id)]

    def dungeon_enter(self, p: Player, did: Any) -> None:
        """Move `p` into its own instance of dungeon `did` (a fresh one, or its still-running uncleared one); group
        dungeons use the party's instance instead and need a party (NOT_IN_PARTY)."""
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
        party = None
        if d["max_players"] > 1:
            party = self.parties.of(p)
            if party is None:
                raise TravelError("NOT_IN_PARTY", "this dungeon needs a party")
            if d.get("raid") and not party.raid:
                raise TravelError("NOT_IN_RAID", "this dungeon needs a raid group")
            inst = self.by_party.get((party.id, did))
        else:
            inst = self.owned.get(p.char_id)
        if inst is not None and (inst.dungeon_id != did or inst.world.cleared):
            if party is None:
                del self.owned[p.char_id]
            else:
                del self.by_party[(party.id, did)]
            if not inst.world.players:  # an occupied one lives on until it is empty and reaped
                self._destroy(inst)
            inst = None
        if inst is None:
            if party is not None and len(self.parties.online(party)) < d.get("min_players", 1):
                raise TravelError("NOT_ENOUGH_PLAYERS", f"needs at least {d['min_players']} online party members")
            iid = f"{did}#{next(self._serial)}"
            world = World(self.data, d["region"], self.tick_rate, self._rng, realm=self, ids=self._ids, instance_id=iid)
            inst = self.instances[iid] = Instance(iid, did, p.char_id, world, party=party.id if party else None)
            if party is None:
                self.owned[p.char_id] = inst
            else:
                self.by_party[(party.id, did)] = inst
        if len(inst.world.players) >= d["max_players"]:
            raise TravelError("INVALID_INPUT", "the dungeon is full")
        inst.empty_since = None
        (x, z) = inst.world.region.spawn
        self._relocate(p, inst.world, x, z, 0.0)

    def dungeon_leave(self, p: Player) -> None:
        """Back to the portal in the entrance region; a cleared, now empty instance is destroyed on the spot."""
        if p.instance is None or p.state == "dead" or self.instances[p.instance].arena is not None:
            raise TravelError("INVALID_INPUT", "not in a dungeon, or dead")
        inst = self.instances[p.instance]
        ent = self.data.dungeons[inst.dungeon_id]["entrance"]
        (x, z), (px, pz) = ent["arrive"], ent["pos"]
        self._relocate(p, self.worlds[ent["region"]], x, z, math.atan2(x - px, z - pz))
        if inst.world.cleared and not inst.world.players:
            self._destroy(inst)

    def open_arena(self, duel: Any) -> Instance:
        iid = f"arena#{next(self._serial)}"
        world = World(self.data, self.data.balance["arena"]["region"], self.tick_rate, self._rng, realm=self,
                      ids=self._ids, instance_id=iid)
        world.arena = duel
        inst = self.instances[iid] = Instance(iid, "", 0, world, arena=duel)
        return inst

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
        self.expel.pop(p.char_id, None)
        src = self.of(p)
        if src.region.pvp and not dst.region.pvp:
            p.session.send_nowait("ev", {"tick": self.tick_no, "list": [{"k": "pvp_zone", "on": False}]})
        src.release(p)
        src.combat.projectiles = [pr for pr in src.combat.projectiles if pr.owner is not p]
        src.combat.dead.pop(p.id, None)
        dst.adopt(p, x, z, yaw)
        p.lockouts = {r: u for r, u in p.lockouts.items() if u > self.utc()}
        char = {"id": p.char_id, "name": p.name, "class": p.proto, "level": p.level}
        msg = {"region": p.region, "you": p.id, "self": char_state(self.data, char, p)}
        if p.instance:
            msg["instance"] = p.instance
        if p.arena is not None:
            msg["arena"] = {"mode": p.arena.duel.mode, "team": p.arena.team}
        p.session.send_nowait("region_change", msg)
        self.env.enter(p)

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
