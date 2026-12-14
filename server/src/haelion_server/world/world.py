import itertools
import json
import math
import random
import time
from collections.abc import Iterator
from typing import Any

from ..ai.system import MobAI
from ..combat.system import Combat
from ..data import ATTRS, GameData
from .boss import BossFight
from .camps import CampSystem
from .entities import PLAYER_RADIUS, Entity, Player
from .region import BODY_LO, Region
from .snapshot import build_snapshot, save_sig
from .spatial import SpatialGrid
from . import inventory, loot, npcs, quests, raid
from .stats import char_state, stats_for

INPUT_RATE_FACTOR = 3
CITY = "haelion"
UNSET: Any = ...  # `select` not sent: the selection stays
BACKPEDAL_DEG = 100.0  # moving farther than this from the body yaw (target selected) is a backpedal


class World:
    """Simulation of one region: its entities, spatial grid, AI, combat and loot. A Realm routes players between regions."""

    def __init__(self, data: GameData, region_id: str = CITY, tick_rate: int = 20, rng: Any = None,
                 realm: Any = None, ids: Iterator[int] | None = None, instance_id: str | None = None,
                 camps: bool = False) -> None:
        self.data = data
        self.realm = realm
        self.instance_id = instance_id
        self.dungeon_id = next((k for k, d in data.dungeons.items() if d["region"] == region_id), None) \
            if instance_id else None
        self.cleared = False
        self.arena: Any = None  # the running arena Duel when this world is an arena instance
        self.clock = (lambda: realm.utc()) if realm is not None else time.time
        self._ids = ids if ids is not None else itertools.count(1)
        self.transfers: list[Player] = []  # players standing in a dungeon exit: leave the dungeon
        self._wp_ids = {w["id"] for r in data.regions.values() for w in r.get("waypoints", ())}
        self.combat = Combat(self, rng)
        self.item_rng = random.Random()  # loot rolls and enhancement outcomes
        self.ai = MobAI(self, random.Random("ai"))
        reg = data.regions[region_id]
        self.region = Region.from_data(reg, data.terrains.get(reg.get("terrain")))
        self.action_root = round(data.balance.get("combat", {}).get("action_root_ms", 200) / 1000 * tick_rate)
        self.backpedal_mult = float(data.balance["combat"]["backpedal_mult"])
        self.backpedal_rad = math.radians(BACKPEDAL_DEG)
        self.tick_rate = tick_rate
        self.stamina_cfg = data.balance["stamina"]
        self.hp_regen = data.balance["hp_regen"]
        jc = data.balance["jump"]
        self.jump_ticks = max(2, round(jc["duration_s"] * tick_rate))
        self.jump_ready_ticks = round(jc["cooldown_s"] * tick_rate)
        self.jump_height, self.jump_cost = float(jc["height_m"]), float(jc["stamina_cost"])
        self.fall_cfg = data.balance["fall"]
        self.sprint_mult = float(data.balance["player"]["sprint_mult"])
        self.aoi = float(data.balance["aoi_radius_m"])
        self.grid = SpatialGrid(self.aoi)
        self.entities: dict[int, Entity] = {}
        self.players: dict[int, Player] = {}
        self.tick_no = 0
        self.mobs: list[Entity] = []
        self.npc_defs: dict[str, Any] = {}
        self.npc_ents: list[Entity] = []
        self.camps: CampSystem | None = None  # the living world (camps, elites, wildlife, night layer); off unless asked for
        self._spawn_mobs()
        if camps and instance_id is None:
            self.camps = CampSystem.create(self)
        self.boss_fight: BossFight | None = None
        if (bs := self.region.boss_spawn) is not None:
            self.boss_fight = BossFight(self, self.spawn_mob({"mob": bs["boss"], "pos": bs["pos"], "radius": 0}),
                                        data.bosses[bs["boss"]])
        for nid, n in data.npcs.items():
            if n["region"] == region_id:
                npcs.spawn(self, nid, n)

    def _new_id(self) -> int:
        return next(self._ids)

    def all_players(self) -> list[Player]:
        return list(self.players.values())

    def _add(self, e: Entity) -> None:
        e.refresh_sig()
        self.entities[e.id] = e
        self.grid.update(e.id, e.x, e.z)

    def _spawn_mobs(self) -> None:
        self._rng = random.Random(self.region.id)
        mult = self.data.dungeons[self.dungeon_id].get("trash_hp_mult", {}) if self.dungeon_id else {}
        for sp in self.region.mob_spawns:
            if sp.get("parked"):
                continue
            k = mult.get(self.data.mobs[sp["mob"]]["rank"], 1)
            for _ in range(int(sp["count"])):
                self.spawn_mob(sp, k)

    def spawn_mob(self, sp: Any, hp_mult: float = 1) -> Entity:
        mob = self.data.mobs[sp["mob"]]
        x, z = self.spawn_pos(sp)
        el = mob.get("elite", {})
        hp = round(mob["hp"] * el.get("hp_mult", 1) * hp_mult)
        m = Entity(self._new_id(), "mob", sp["mob"], x, z, self._rng.uniform(-math.pi, math.pi),
                   hp, hp, level=mob["level"], atk=mob["attack"] * el.get("dmg_mult", 1),
                   defense=mob["defense"], spawn=sp, home=(x, z), boss=mob["rank"] == "boss",
                   body_r=self.data.balance["body"]["mob_radius_m"] * mob.get("scale", 1))
        m.deck, m.fy = self.region.stand(x, z, sp.get("y"))
        m.home_fy = m.fy if m.deck is not None else None
        self._add(m)
        self.mobs.append(m)
        return m

    def remove_mob(self, m: Entity) -> None:
        """Take a mob out of the simulation for good (boss adds); clients see it as gone."""
        self.mobs.remove(m)
        self.entities.pop(m.id, None)
        self.grid.remove(m.id)
        self.combat.dead.pop(m.id, None)
        self.combat._despawned.discard(m.id)
        self.combat._touched.pop(m.id, None)
        self.combat.projectiles = [pr for pr in self.combat.projectiles if pr.owner is not m]

    def spawn_pos(self, sp: Any) -> tuple[float, float]:
        cx, cz = sp["pos"]
        x, z = cx, cz
        for _ in range(20):
            a, d = self._rng.uniform(0, math.tau), sp["radius"] * math.sqrt(self._rng.random())
            x, z = cx + math.cos(a) * d, cz + math.sin(a) * d
            if self._standable(x, z):
                return x, z
        return cx, cz

    def _standable(self, x: float, z: float) -> bool:
        t = self.region.terrain
        return not self.region.blocked(x, z, 0.5) and not self.region.swim_at(x, z) and (
            t is None or t.slope_deg(x, z) <= t.rules.max_slope_deg)

    def has_char(self, char_id: int) -> bool:
        return any(p.char_id == char_id for p in self.players.values())

    def on_mob_death(self, mob: Entity) -> None:
        """Dungeon clear: the boss dies, or (without a boss) the last mob does."""
        if self.dungeon_id is None or self.cleared:
            return
        boss = self.data.dungeons[self.dungeon_id].get("boss")
        if (mob.proto != boss) if boss else any(m.state != "dead" for m in self.mobs):
            return
        self.cleared = True
        if self.data.dungeons[self.dungeon_id].get("raid"):
            self._lock_raid()
        for p in self.players.values():
            self.combat._emit_own(p, {"k": "dungeon", "id": self.dungeon_id, "status": "cleared"})
            if p.quests:
                quests.on_dungeon_clear(self, p, self.dungeon_id)

    def _lock_raid(self) -> None:
        """Boss down: everyone inside who was not locked yet is locked out of this raid until the weekly reset."""
        now = self.clock()
        until = raid.next_reset(now)
        for p in self.players.values():
            if p.lockouts.get(self.dungeon_id, 0) <= now:
                p.lockouts[self.dungeon_id] = until
                p.lockout_dirty.add(self.dungeon_id)
                self.combat._emit_own(p, {"k": "lockout", "raid": self.dungeon_id, "until": until})

    def boss_loot_denied(self, p: Player, mob: Entity) -> bool:
        """A character already locked out of the raid can help but gets no loot from its boss."""
        d = self.data.dungeons.get(self.dungeon_id)
        return (d is not None and bool(d.get("raid")) and mob.proto == d.get("boss")
                and p.lockouts.get(self.dungeon_id, 0) > self.clock())

    def enter(self, session: Any, char: dict[str, Any]) -> tuple[Player, dict[str, Any]]:
        alloc = {a: char.get(f"alloc_{a}", 0) for a in ATTRS}
        bag, equip = inventory.load(self.data, char.get("items", ()))
        _, stats = stats_for(self.data, char["class"], char["level"], alloc, equip)
        hp_max = stats["hp"]
        x, z, yaw, hp = *self.region.spawn, 0.0, hp_max
        deck, fy = None, 0.0
        if char.get("entered"):
            sx, sz = char["pos_x"], char["pos_z"]
            hp = min(int(char["hp"]), hp_max)
            if char["region"] == self.region.id and not self.region.blocked(sx, sz, PLAYER_RADIUS):
                x, z, yaw = sx, sz, char["yaw"]
                deck, fy = self._restore_deck(x, z, char.get("pos_fy"))
            if hp <= 0:
                (x, z), yaw, hp, deck, fy = self.region.respawn, 0.0, hp_max, None, 0.0
        p = Player(self._new_id(), "player", char["class"], x, z, yaw, hp, hp_max,
                   xp=char.get("xp", 0), free_points=char.get("free_points", 0), alloc=alloc, gold=char.get("gold", 0), bag=bag, equip=equip,
                   eq=inventory.visible(self.data, equip), last_city=CITY, session=session, char_id=char["id"],
                   region=self.region.id, instance=self.instance_id, name=char.get("name", ""),
                   waypoints={w for w in json.loads(char.get("waypoints") or "[]") if w in self._wp_ids},
                   speed=float(self.data.balance["player"]["move_speed_mps"]),
                   stamina=float(self.stamina_cfg["max"]), stamina_max=float(self.stamina_cfg["max"]),
                   body_r=float(self.data.balance["body"]["player_radius_m"]),
                   level=char["level"], atk=stats["attack"], defense=stats["defense"], crit=stats["crit"], dodge=stats["dodge"],
                   atk_speed=stats["atk_speed"], pvp_kills=char.get("pvp_kills", 0),
                   arena_rating={m: char.get(f"arena_{m}", self.data.balance["arena"]["start_rating"])
                                 for m in self.data.balance["arena"]["modes"]})
        p.deck, p.fy = deck, fy
        p.quests = quests.load(self, char.get("quests", ()))
        now = self.clock()
        p.lockouts = {r["raid"]: r["until"] for r in char.get("lockouts", ()) if r["until"] > now}
        self._add(p)
        self.players[p.id] = p
        session.player = p
        p.saved_sig = save_sig(p, self.region.id) if char.get("entered") else None
        return p, char_state(self.data, char, p)

    def _restore_deck(self, x: float, z: float, fy: float | None) -> tuple[str | None, float]:
        """The deck a character saved at floor height `fy` still stands on at (x, z); (None, 0) when `fy` was not a deck
        or the map no longer has a deck at that height (the character then stands on the ground there)."""
        ds = self.region.decks
        if fy is None or ds is None:
            return None, 0.0
        f = ds.floor(x, z, fy, self.region.terrain.height(x, z))
        if f is None or f[1] is None or abs(f[0] - fy) > 0.1 or self.region.blocked(x, z, PLAYER_RADIUS, f[0]):
            return None, 0.0
        return f[1], f[0]

    def leave(self, session: Any) -> Player | None:
        p = session.player
        if p is None:
            return None
        session.player = None
        self.release(p)
        return p

    def release(self, p: Player) -> None:
        self.players.pop(p.id, None)
        self.entities.pop(p.id, None)
        self.grid.remove(p.id)
        if self.boss_fight is not None:
            self.boss_fight.check_wipe()

    def adopt(self, p: Player, x: float, z: float, yaw: float) -> None:
        """Take over a player coming from another region: new entity id, clean per-region state."""
        p.id, p.region, p.instance, p.x, p.z, p.yaw = self._new_id(), self.region.id, self.instance_id, x, z, yaw
        p.inputs.clear()
        p.known, p.loot = {}, {}
        p.cast, p.sel, p.pause, p.combat_sent, p.queued = None, 0, None, None, None
        p.jump_n, p.jy, p.jump_ready, p.jump_seen, p.slow_until = 0, 0.0, 0, None, 0
        p.deck, p.fy, p.fall, p.fall_immune_until = None, 0.0, None, 0
        p.state, p.stun_until, p.iframe_until, p.sent_ack, p.stamina_sent = "idle", 0, 0, None, None
        p.stamina_spent = -10 ** 9  # tick numbers are per region
        p.pvp, p.spot = self.arena is not None, None
        self._add(p)
        self.players[p.id] = p

    def teleport_to(self, p: Player, x: float, z: float) -> None:
        p.x, p.z = x, z
        p.inputs.clear()
        p.cast, p.queued = None, None
        p.jump_n, p.jy = 0, 0.0
        p.deck, p.fy, p.fall = None, 0.0, None
        p.state = "idle"
        self.grid.update(p.id, x, z)
        p.refresh_sig()

    def _zone(self, p: Player) -> None:
        """Zone bookkeeping of one player: the pvp flag, the `zone` event and the weather zone, each on change."""
        spot = self.region.spot(p.x, p.z)
        old = p.spot
        if spot is None or spot == old:
            return
        p.spot = spot
        if spot.pvp != p.pvp and self.arena is None:
            p.pvp = spot.pvp
            p.refresh_sig()
            self.combat._emit_own(p, {"k": "pvp_zone", "on": spot.pvp})
        if old is None or (old.area, old.safe, old.pvp, old.level) != (spot.area, spot.safe, spot.pvp, spot.level):
            ev = {"k": "zone", "id": spot.area, "name": self.region.zone_names.get(spot.area, spot.area or ""),
                  "kind": "safe" if spot.safe else "pvp" if spot.pvp else "wild"}
            if spot.level is not None:
                ev["level"] = list(spot.level)
            self.combat._emit_own(p, ev)
        if self.realm is not None:
            self.realm.env.on_move(p, self.region.id, spot)

    def _travel(self, p: Player) -> None:
        """Waypoint discovery and dungeon exit zones for one living player."""
        for wp in self.region.waypoints:
            if wp.id not in p.waypoints and math.hypot(p.x - wp.x, p.z - wp.z) <= wp.radius:
                p.waypoints.add(wp.id)
                self.combat._emit_own(p, {"k": "waypoint", "id": wp.id})
        if self.realm is not None:
            for ex in self.region.exits:
                if math.hypot(p.x - ex.x, p.z - ex.z) <= ex.radius:
                    self.transfers.append(p)
                    return

    def queue_input(self, p: Player, seq: int, move: tuple[float, float], yaw: float,
                    act: str | None = None, sprint: bool = False, jump: int | None = None,
                    select: Any = UNSET, auto: bool | None = None) -> bool:
        """Queue one input; False means the client is flooding and should be dropped. `select`: an entity id, None to
        clear, UNSET to keep the selection; `auto`: None keeps the flag."""
        now = time.monotonic()
        if now - p.window_start >= 1.0:
            p.window_start, p.window_count = now, 0
        p.window_count += 1
        if p.window_count > INPUT_RATE_FACTOR * self.tick_rate:
            return False
        if seq > p.last_queued_seq:
            p.last_queued_seq = seq
            p.inputs.append((seq, move, yaw, act, sprint, jump, select, auto))
        return True

    def _step(self, p: Player) -> None:
        """One input: the selection, movement (terrain, water, root, backpedal), facing (with a target selected the body
        follows the camera yaw, else the movement direction) and the ability key."""
        dt = 1.0 / self.tick_rate
        if not p.inputs:
            return
        seq, (mx, mz), aim, act, sprint, jump, select, auto = p.inputs.popleft()
        p.ack = seq
        if select is not UNSET:
            self.combat.select(p, select)
        if auto is not None:
            p.auto = auto
        if self.combat.locked(p):
            if act and p.cast is not None:
                self.combat.act(p, act)  # the press during a cast-time windup waits in the queue
            return
        length = math.hypot(mx, mz)
        if length > 1.0:
            mx, mz = mx / length, mz / length
        aim = math.remainder(aim, math.tau)
        if jump is not None and jump != p.jump_seen:
            p.jump_seen = jump
            self._jump(p)
        slowed = self.tick_no < p.slow_until
        locked_on = self.combat._selection(p) is not None
        if length > 0:
            aloft = p.deck is not None or p.fall is not None  # no water, bushes or terrain slowing up in the trees
            k = 1.0 if aloft else self.region.speed_mult(p.x, p.z)
            back = locked_on and abs(math.remainder(math.atan2(mx, mz) - aim, math.tau)) > self.backpedal_rad
            if back:
                k *= self.backpedal_mult
            if slowed:
                k *= p.slow_mult
            elif p.fall is not None:
                k *= self.fall_cfg["air_control"]
            elif sprint and not back and self._sprint(p, dt):
                k *= self.sprint_mult
            if self.region.move3(p, p.x + mx * p.speed * k * dt, p.z + mz * p.speed * k * dt):
                self._fall_start(p)
            self.grid.update(p.id, p.x, p.z)
        if locked_on:
            p.yaw = aim
        elif length > 0 and not slowed:
            p.yaw = math.atan2(mx, mz)
        swim = p.deck is None and p.fall is None and self.region.swim_at(p.x, p.z)
        if p.fall is not None:
            p.state = "fall"
        elif swim or not slowed:  # the `attack` state holds through the slowed window
            p.state = "swim" if swim else "move" if length > 0 else "idle"
        if act:
            self.combat.act(p, act)
        p.refresh_sig()

    def _jump(self, p: Player) -> None:
        """Start a jump (always available, also in combat): grounded, past the landing cooldown, not swimming. It costs
        a little stamina but is never refused for lack of it, and it never lifts the walking rules (`Region.move`)."""
        if p.jump_n or self.tick_no < p.jump_ready or p.state == "swim" or p.fall is not None:
            return
        p.stamina = max(0.0, p.stamina - self.jump_cost)
        p.stamina_spent = self.tick_no
        p.jump_n = 1
        p.jy = self._jump_y(1)
        self.combat._emit(p.x, p.z, {"k": "jump", "src": p.id, "t": self.tick_no})

    def _jump_y(self, n: int) -> float:
        u = n / self.jump_ticks
        return 4 * self.jump_height * u * (1 - u)

    def _air(self, p: Player) -> None:
        """Advance the jump arc one tick (also while casting, dodging or stunned)."""
        p.jump_n += 1
        if p.jump_n >= self.jump_ticks:
            p.jump_n, p.jy, p.jump_ready = 0, 0.0, self.tick_no + self.jump_ready_ticks
        else:
            p.jy = self._jump_y(p.jump_n)
        p.refresh_sig()

    def _fall_start(self, p: Player) -> None:
        """The player just stepped off an open deck edge (`Region.move3` set `p.fall`): the jump arc and any cast end."""
        p.jump_n, p.cast, p.queued, p.state = 0, None, None, "fall"
        p.refresh_sig()

    def _fall(self, p: Player) -> None:
        """Advance a fall one tick; on touching a surface land: a `fall` event, and damage past `fall.safe_m` that never
        kills (HP stays >= `fall.min_hp`) and cannot repeat within `fall.immune_s`."""
        cfg, dt = self.fall_cfg, 1.0 / self.tick_rate
        y, vy, top = p.fall
        t = self.region.terrain
        vy = min(vy + cfg["gravity"] * dt, cfg["terminal_mps"])
        ny = y - vy * dt
        h, sid = self.region.decks.land(p.x, p.z, y, t.height(p.x, p.z))
        if h < ny:
            p.fall[0], p.fall[1], p.fy = ny, vy, ny
            p.refresh_sig()
            return
        p.fall, p.deck, p.fy = None, sid, (h if sid is not None else 0.0)
        dmg = 0
        drop = top - h
        wet = sid is None and t.depth(p.x, p.z) >= t.rules.wade_depth
        if p.state != "dead":
            p.state = "idle"
            if drop > cfg["safe_m"] and not wet and self.tick_no >= p.fall_immune_until:
                want = round(p.hp_max * min(cfg["cap_pct"], cfg["per_m_pct"] * (drop - cfg["safe_m"])))
                dmg = max(0, min(want, p.hp - int(cfg["min_hp"])))
                p.hp -= dmg
                p.fall_immune_until = self.tick_no + round(cfg["immune_s"] * self.tick_rate)
        self.combat._emit(p.x, p.z, {"k": "fall", "src": p.id, "from_y": round(top, 2), "to_y": round(h, 2), "dmg": dmg})
        p.refresh_sig()

    def dist3(self, a: Entity, b: Entity) -> float:
        """Distance between two entities including the floor height difference. Two entities on the terrain are 2D
        (the terrain is not a level), so only decks and falls add a vertical part."""
        d2 = (a.x - b.x) ** 2 + (a.z - b.z) ** 2
        if self.region.decks is not None and (a.deck is not None or b.deck is not None or a.fall is not None or b.fall is not None):
            d2 += (self.region.y_of(a) - self.region.y_of(b)) ** 2
        return math.sqrt(d2)

    def _sprint(self, p: Player, dt: float) -> bool:
        """Spend sprint stamina for one moving step; False (walk) while swimming or exhausted."""
        if p.exhausted or (p.deck is None and self.region.swim_at(p.x, p.z)):
            return False
        p.stamina = max(0.0, p.stamina - self.stamina_cfg["sprint_drain_per_s"] * dt)
        p.stamina_spent = self.tick_no
        p.exhausted = p.stamina <= 0
        return True

    def _regen_stamina(self, p: Player) -> None:
        cfg = self.stamina_cfg
        if p.exhausted and p.stamina >= cfg["sprint_resume"]:
            p.exhausted = False
        if p.stamina < p.stamina_max and self.tick_no - p.stamina_spent >= round(cfg["regen_delay_s"] * self.tick_rate):
            p.stamina = min(p.stamina_max, p.stamina + cfg["regen_per_s"] / self.tick_rate)

    def _regen_hp(self, p: Player) -> None:
        """Slow constant regeneration in percent of `hp_max` per second, faster once `out_combat_delay_s` has passed since the
        player last dealt or took damage or was targeted by a hostile cast. Not while falling, and not in an arena duel."""
        if p.hp >= p.hp_max or p.fall is not None or self.arena is not None:
            p.hp_frac = 0.0
            return
        cfg = self.hp_regen
        out = self.tick_no - p.fight_tick >= round(cfg["out_combat_delay_s"] * self.tick_rate)
        p.hp_frac += p.hp_max * cfg["out_combat_pct_per_s" if out else "in_combat_pct_per_s"] / 100 / self.tick_rate
        gain = int(p.hp_frac)
        if gain:
            p.hp_frac -= gain
            p.hp = min(p.hp_max, p.hp + gain)
            self.combat._touch(p)

    def _push_bodies(self) -> None:
        """Bodies do not overlap (D-44): every pair with a player closer than the sum of the body radii is pushed apart
        (half each; a boss does not budge), then back out of the obstacles. A hash of cell = 2 m keeps it O(n)."""
        cells: dict[tuple[int, int], list[Entity]] = {}
        for e in (*self.players.values(), *self.mobs):
            if e.state != "dead":
                cells.setdefault((math.floor(e.x / 2), math.floor(e.z / 2)), []).append(e)
        moved: dict[int, Entity] = {}
        for p in self.players.values():
            if p.state == "dead":
                continue
            cx, cz = math.floor(p.x / 2), math.floor(p.z / 2)
            for i in range(cx - 1, cx + 2):
                for j in range(cz - 1, cz + 2):
                    for o in cells.get((i, j), ()):
                        if o is p or (o.kind == "player" and o.id < p.id):
                            continue
                        dx, dz = p.x - o.x, p.z - o.z
                        gap = p.body + o.body
                        d2 = dx * dx + dz * dz
                        if d2 >= gap * gap or self.apart(p, o):
                            continue
                        d = math.sqrt(d2)
                        nx, nz = (dx / d, dz / d) if d > 1e-6 else (1.0, 0.0) if p.id > o.id else (-1.0, 0.0)
                        push = gap - d
                        share_p, share_o = (0.5, 0.5) if not o.boss else (1.0, 0.0)
                        p.x, p.z = p.x + nx * push * share_p, p.z + nz * push * share_p
                        o.x, o.z = o.x - nx * push * share_o, o.z - nz * push * share_o
                        moved[p.id], moved[o.id] = p, o
        for e in moved.values():
            e.x, e.z = self.region.resolve(e.x, e.z, e.radius, self.region.y_of(e))
            if e.kind == "player" and self.region.settle(e):
                self._fall_start(e)
            self.grid.update(e.id, e.x, e.z)
            e.refresh_sig()

    def apart(self, a: Entity, b: Entity) -> bool:
        """On different levels (a floor height gap of body height or more, with a deck or a fall involved): no body contact."""
        d = self.region
        return d.decks is not None and (a.deck is not None or b.deck is not None or a.fall is not None or b.fall is not None) \
            and abs(d.y_of(a) - d.y_of(b)) > BODY_LO + 1.2

    def tick(self, tick: int) -> None:
        self.tick_no = tick
        for p in self.players.values():
            if p.jump_n:
                self._air(p)
            if p.fall is not None:
                self._fall(p)
            self._step(p)
        for p in self.players.values():
            loot.expire(self, p)
            if p.state != "dead":
                self._regen_stamina(p)
                self._regen_hp(p)
                self._zone(p)
                self._travel(p)
                if p.quests:
                    quests.on_tick(self, p)
        if self.boss_fight is not None:
            self.boss_fight.tick(tick)
        if self.camps is not None:
            self.camps.tick(tick)
        self.ai.tick(tick)
        self.combat.tick(tick)
        if self.players:
            self._push_bodies()
        shared: dict[Any, Any] = {}
        for p in self.players.values():
            snap = build_snapshot(p, self.grid, self.entities, self.aoi, tick, shared)
            if snap is not None:
                p.session.send_nowait("snap", snap)
        self.combat.flush()
