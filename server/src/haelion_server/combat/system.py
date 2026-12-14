import math
import random
import re
from dataclasses import dataclass
from typing import Any

from ..wire import Shared
from ..world import loot, progression, pvp, quests
from ..world.entities import Entity, Player
from .damage import Rng, roll_damage

EYE_M = 1.5  # eye height above the floor for deck sight lines
STEP_M = 0.25
PROJECTILE_RADIUS = 0.3
HOMING_RANGE_MULT = 1.5  # a homing projectile gives up after this many times its range of flight
DENY_GAP_S = 0.5
DESPAWN_S = 2.0
PLAYER_RESPAWN_S = 5.0
MOB_HIT = {"shape": "target", "skill_pct": 1.0, "effects": ()}
ACT_ABILITY = re.compile(r"ab([1-8])")


@dataclass
class Projectile:
    owner: Entity
    spec: Any
    key: str
    dst: int
    x: float
    z: float
    left: float  # flight length left before it gives up
    pid: int = 0


class Combat:
    """Server-side combat (D-63): target selection, auto-attack, windups, abilities, homing projectiles, the miss roll,
    damage, death and respawn."""

    def __init__(self, world: Any, rng: Rng | None = None) -> None:
        self.w = world
        self.rng: Rng = rng or random.Random()
        self.projectiles: list[Projectile] = []
        self._pid = 0
        self.dead: dict[int, int] = {}
        self._despawned: set[int] = set()
        self._events: list[tuple[float, float, dict[str, Any]]] = []
        self._own: dict[int, list[dict[str, Any]]] = {}
        self._touched: dict[int, Entity] = {}

    def ticks(self, seconds: float) -> int:
        return round(seconds * self.w.tick_rate)

    def locked(self, e: Entity) -> bool:
        """No movement and no new action: dead, stunned, or in a cast-time ability (an auto-attack swing never locks)."""
        return e.state == "dead" or (e.cast is not None and e.cast[4]) or self.w.tick_no < e.stun_until

    def _emit(self, x: float, z: float, ev: dict[str, Any]) -> None:
        self._events.append((x, z, Shared(ev)))

    def _emit_own(self, p: Player, ev: dict[str, Any]) -> None:
        self._own.setdefault(p.id, []).append(ev)

    def _touch(self, e: Entity) -> None:
        self._touched[e.id] = e

    def flush(self) -> None:
        r2 = self.w.aoi ** 2
        for p in self.w.players.values():
            lst = [ev for x, z, ev in self._events if (x - p.x) ** 2 + (z - p.z) ** 2 <= r2]
            lst += self._own.get(p.id, [])
            if lst:
                p.session.send_nowait("ev", {"tick": self.w.tick_no, "list": lst})
        self._events.clear()
        self._own.clear()

    def root(self, e: Entity) -> None:
        """The brief stop when a mob action starts (D-32); players are only slowed (`_begin`, S-054)."""
        e.root_until = max(e.root_until, self.w.tick_no + self.w.action_root + 1)

    def _deny(self, p: Player, ab: str, why: str) -> None:
        tick = self.w.tick_no
        if tick - p.deny_at.get(why, -10 ** 9) >= self.ticks(DENY_GAP_S):
            p.deny_at[why] = tick
            self._emit_own(p, {"k": "deny", "ab": ab, "why": why})

    # --- geometry -------------------------------------------------------------------------------------------------

    def reach(self, a: Entity, b: Entity) -> float:
        """Distance to the edge of `b` (3D: decks and falls count)."""
        return self.w.dist3(a, b) - b.radius

    def front(self, a: Entity, b: Entity) -> bool:
        d = math.hypot(b.x - a.x, b.z - a.z)
        if d < 1e-6:
            return True
        half = math.radians(self.w.data.balance["combat"]["front_deg"]) / 2
        return abs(math.remainder(math.atan2(b.x - a.x, b.z - a.z) - a.yaw, math.tau)) <= half + 1e-9

    def sees(self, a: Entity, b: Entity) -> bool:
        d = math.hypot(b.x - a.x, b.z - a.z)
        return d < 1e-6 or self._clear_line(a, (b.x - a.x) / d, (b.z - a.z) / d, d - b.radius, b)

    def _clear_aim(self, p: Entity, dx: float, dz: float, dist: float, y1: float | None = None) -> float:
        """Line of fire: the distance up to the last step before an obstacle or the world edge. Colliders with a height
        range are tested at the shooter's floor height (`y1`: the target's, the height varies linearly along the line)."""
        reg, clear = self.w.region, 0.0
        y0 = reg.y_of(p)
        for i in range(1, math.ceil(dist / STEP_M) + 1):
            s = min(i * STEP_M, dist)
            y = y0 if y0 is None or y1 is None or dist < 1e-9 else y0 + (y1 - y0) * s / dist
            if reg.blocked(p.x + dx * s, p.z + dz * s, 0.05, y):
                break
            clear = s
        return clear

    def _clear_line(self, p: Entity, dx: float, dz: float, dist: float, to: Entity | None = None) -> bool:
        """Is the line free of obstacles? With the target `to`, and only when one of the two is on a deck or falling, also of
        deck floors and undersides between the eyes; terrain to terrain stays 2D."""
        reg, d = self.w.region, max(0.0, dist)
        if to is None or reg.decks is None or (p.deck is None and to.deck is None and p.fall is None and to.fall is None):
            return self._clear_aim(p, dx, dz, d) >= d - 1e-6
        y0, y1 = reg.y_of(p), reg.y_of(to)
        return self._clear_aim(p, dx, dz, d, y1) >= d - 1e-6 and not reg.decks.sight_blocked(
            p.x, p.z, y0 + EYE_M, p.x + dx * d, p.z + dz * d, y1 + EYE_M)

    # --- selection and auto-attack --------------------------------------------------------------------------------

    def select(self, p: Player, sel: int | None) -> None:
        """`select` of an input: null clears; an id sets the target when it is a living player, mob or npc of this region
        within the AOI (else ignored). A hostile target starts the auto-attack, a friendly one stops it."""
        if sel is None:
            p.sel = 0
            return
        e = self.w.entities.get(sel)
        if e is None or e is p or e.state == "dead" or e.kind not in ("player", "mob", "npc") or p.state == "dead" \
                or math.hypot(e.x - p.x, e.z - p.z) > self.w.aoi:
            return
        p.sel = sel
        p.auto = self._valid(p, e, False)

    def _selection(self, p: Player) -> Entity | None:
        """The selected entity; a target that died, despawned or left the AOI (or a dead player) clears the selection."""
        if not p.sel:
            return None
        e = self.w.entities.get(p.sel)
        if e is None or e.state == "dead" or p.state == "dead" or math.hypot(e.x - p.x, e.z - p.z) > self.w.aoi:
            p.sel = 0
            return None
        return e

    def _auto(self, p: Player, tick: int) -> None:
        p.pause = None
        t = self._selection(p)
        if t is None or not p.auto or self.locked(p) or p.cast is not None or p.state == "swim" \
                or self.w.region.in_safe_zone(p.x, p.z):
            return
        spec = self.basic_spec(p)
        if not self._valid(p, t, False):
            p.pause = "target"
        elif self.reach(p, t) > spec["range"]:
            p.pause = "range"
        elif not self.sees(p, t):
            p.pause = "los"
        elif not self.front(p, t):
            p.pause = "facing"
        elif tick >= p.next_attack:
            p.next_attack = tick + max(1, round(self.ticks(spec["interval_s"]) / p.atk_speed))
            cb = self.w.data.balance["combat"]
            windup = spec.get("windup_s", cb["windup_melee_s"] if spec["shape"] == "target" else cb["windup_ranged_s"])
            self._begin(p, "attack", spec, t, self.ticks(windup), False)

    def basic_spec(self, p: Player) -> Any:
        """The auto-attack: the class basic attack, or the equipped weapon type's own (`weapon_basic`)."""
        cls = self.w.data.classes[p.proto]
        w = p.equip.get("weapon")
        wb = cls.get("weapon_basic")
        return wb.get(self.w.data.items["bases"][w.base]["type"], cls["basic_attack"]) if wb and w else cls["basic_attack"]

    def act(self, p: Player, act: str) -> None:
        """An ability key: `ab1`..`ab8` is a slot of the class `loadout.bar`."""
        if p.state == "dead" or p.state == "swim" or self.w.region.in_safe_zone(p.x, p.z):
            return
        bar = self.w.data.classes[p.proto]["loadout"]["bar"]
        n = int(act[2:])
        if n > len(bar):
            return
        aid, tick = bar[n - 1], self.w.tick_no
        if p.cast is not None:
            p.queued = (act, tick)  # no ability starts in a windup: the latest press waits for its end
            return
        if self.locked(p):
            self._deny(p, aid, "busy")
            return
        if tick < p.cd.get(aid, 0):
            self._deny(p, aid, "cd")
            return
        spec = self.w.data.abilities[aid]
        heal = "heal_pct" in spec
        self_circle = spec["shape"] == "circle" and spec["centre"] == "self"
        sel = self._selection(p)
        if heal:
            dst = sel if sel is not None and sel.kind == "player" and self._valid(p, sel, True) else p
        elif sel is not None and self._valid(p, sel, False):
            dst = sel
        elif self_circle:
            dst = p
        else:
            self._deny(p, aid, "target")
            return
        if dst is not p and not self_circle:
            if self.reach(p, dst) > spec["range"]:
                self._deny(p, aid, "range")
                return
            if not heal and not self.front(p, dst):
                self._deny(p, aid, "facing")
                return
            if not heal and not self.sees(p, dst):
                self._deny(p, aid, "los")
                return
        ready = tick + self.ticks(spec["cooldown_s"])
        p.cd[aid] = ready
        self._emit_own(p, {"k": "cd", "ab": aid, "ready_tick": ready})
        self._begin(p, aid, spec, dst, self.ticks(spec.get("cast_time_s", 0)), True)

    def _fire_queued(self, p: Player, tick: int) -> None:
        """The queued press runs through `act` on the tick the windup ends; one that waited past
        `balance.combat.ability_queue_s` is dropped with `deny busy`."""
        act, t0 = p.queued
        if tick - t0 > self.ticks(self.w.data.balance["combat"]["ability_queue_s"]):
            p.queued = None
            self._deny(p, self.w.data.classes[p.proto]["loadout"]["bar"][int(act[2:]) - 1], "busy")
        elif p.cast is None:
            p.queued = None
            self.act(p, act)

    # --- windup and resolution ------------------------------------------------------------------------------------

    def _begin(self, src: Entity, key: str, spec: Any, dst: Entity | None, windup: int, lock: bool) -> None:
        """Start a swing or ability: the `cast` event now, the effect after `windup` ticks. A cast-time ability (and any
        mob action) holds the caster still; an instant player ability slows for `action_root_ms` (S-054); an
        auto-attack swing neither slows nor locks."""
        tick = self.w.tick_no
        if dst is not None and dst is not src and (src.kind != dst.kind or self.hostile(src, dst)):
            src.fight_tick = dst.fight_tick = tick
        if dst is not None and dst is not src and src.kind == "mob":
            src.yaw = math.atan2(dst.x - src.x, dst.z - src.z)
        if src.kind == "mob":
            self.root(src)
        elif key != "attack" and windup == 0:
            src.slow_until = max(src.slow_until, tick + self.w.action_root + 1)
            src.slow_mult = spec.get("move_mult", self.w.data.balance["combat"]["attack_move_mult"])
        self._emit(src.x, src.z, {"k": "cast", "src": src.id, "ab": key, "dst": (dst or src).id,
                                  "windup_ms": round(windup * 1000 / self.w.tick_rate)})
        src.state = "cast" if key != "attack" and windup else "attack"
        if windup > 0:
            src.cast = (tick + windup, key, spec, (dst or src).id, lock)
        else:
            self._finish(src, key, spec, (dst or src).id)
        self._touch(src)

    def _complete(self, e: Entity) -> None:
        _, key, spec, dst_id, _ = e.cast
        e.cast, e.state = None, "attack"
        self._finish(e, key, spec, dst_id)
        self._touch(e)

    def _gone(self, src: Entity, dst_id: int, key: str) -> None:
        self._emit(src.x, src.z, {"k": "miss", "src": src.id, "dst": dst_id, "ab": key, "why": "gone"})

    def _finish(self, src: Entity, key: str, spec: Any, dst_id: int) -> None:
        """The hit tick: nothing is re-checked but whether the target still exists and lives."""
        shape, heal = spec["shape"], "heal_pct" in spec
        dst = self.w.entities.get(dst_id)
        if shape == "circle" and spec["centre"] == "self":
            self._area(src, key, spec, src.x, src.z, spec["radius"], heal)
        elif dst is None or dst.state == "dead":
            self._gone(src, dst_id, key)
        elif shape == "target":
            self._apply(src, dst, spec, ab=key)
        elif shape == "projectile":
            self._launch(src, key, spec, dst)
        else:
            self._area(src, key, spec, dst.x, dst.z, spec["radius"], heal)

    def _area(self, src: Entity, key: str, spec: Any, cx: float, cz: float, r: float, heal: bool) -> None:
        hits: list[tuple[float, int, Entity]] = []
        for eid in self.w.grid.candidates(cx, cz, r + 1):
            e = self.w.entities[eid]
            d = math.hypot(e.x - cx, e.z - cz)
            if d <= r + e.radius and self._valid(src, e, heal) and not self.w.apart(src, e):
                hits.append((d, eid, e))
        hits.sort(key=lambda t: t[:2])
        cap = int(spec.get("max_targets", self.w.data.balance["combat"]["circle_max_targets"]))
        for _, _, e in hits[:cap]:
            self._apply(src, e, spec, ab=key, origin=(cx, cz))

    # --- hit -----------------------------------------------------------------------------------------------------

    def attack(self, src: Entity, dst: Entity, spec: Any = MOB_HIT) -> None:
        """Instant swing used by mob AI without a windup; goes through the same damage path as player attacks."""
        src.yaw, src.state = math.atan2(dst.x - src.x, dst.z - src.z), "attack"
        self.root(src)
        self._emit(src.x, src.z, {"k": "cast", "src": src.id, "ab": "attack", "dst": dst.id, "windup_ms": 0})
        self._apply(src, dst, spec, ab="attack")

    def mob_swing(self, m: Entity, t: Entity, windup_s: float, spec: Any = MOB_HIT) -> None:
        self._begin(m, "attack", spec, t, max(1, self.ticks(windup_s)), True)

    def mob_ability(self, m: Entity, key: str, spec: Any, t: Entity) -> None:
        self._begin(m, key, spec, t, self.ticks(spec["windup_s"]), True)

    def dodge_of(self, e: Entity) -> float:
        """The chance that a hit on `e` misses (balance.dodge_stat)."""
        cfg = self.w.data.balance["dodge_stat"]
        if e.kind == "player":
            return min(cfg["cap"], e.dodge)
        m = self.w.data.mobs[e.proto]
        return min(cfg["cap"], m.get("dodge", cfg["mob_by_rank"]["elite" if e.elite else m["rank"]]))

    def _move(self, e: Entity, dx: float, dz: float, dist: float) -> None:
        n = max(1, math.ceil(dist / STEP_M))
        player, band = e.kind == "player", self.w.data.balance["deck"]["level_band_m"]
        for _ in range(n):
            if self.w.region.move3(e, e.x + dx * dist / n, e.z + dz * dist / n, player, not player, band):
                self.w._fall_start(e)
        self.w.grid.update(e.id, e.x, e.z)
        self._touch(e)

    def hostile(self, a: Entity, b: Entity) -> bool:
        """Can player `a` hurt player `b`? Only opposing arena teams during the fight, or non-party players in a
        pvp zone outside its safe spots."""
        if a is b or a.kind != "player" or b.kind != "player":
            return False
        if (duel := self.w.arena) is not None:
            return duel.phase == "fight" and a.arena.team != b.arena.team
        if not (a.pvp and b.pvp) or self.w.realm is None or self.w.realm.parties.same(a, b):
            return False  # `pvp` follows the zone each tick; the exact check below only runs for players in the pvp zone
        sa, sb = self.w.region.spot(a.x, a.z), self.w.region.spot(b.x, b.z)
        return sa is not None and sa.pvp and sb is not None and sb.pvp

    def _valid(self, src: Entity, e: Entity, heal: bool) -> bool:
        if e.state == "dead" or e.kind == "npc":
            return False
        if e.kind != src.kind:
            return not heal
        return not self.hostile(src, e) if heal else self.hostile(src, e)

    def _apply(self, src: Entity, dst: Entity, spec: Any, mult: float = 1.0, ab: str | None = None,
               origin: tuple[float, float] | None = None) -> None:
        tick = self.w.tick_no
        if "heal_pct" in spec:
            amt = min(dst.hp_max - dst.hp, round(dst.hp_max * spec["heal_pct"]))
            dst.hp += amt
            self._emit(dst.x, dst.z, {"k": "heal", "src": src.id, "dst": dst.id, "amt": amt})
            self._touch(dst)
            return
        if tick < dst.iframe_until:
            return
        if self.w.realm is not None and self.w.realm.parties.same(src, dst):
            return
        if self.w.region.in_safe_zone(src.x, src.z) or self.w.region.in_safe_zone(dst.x, dst.z):
            return
        extra = {} if ab is None else {"ab": ab}
        src.combat_tick = dst.combat_tick = src.fight_tick = dst.fight_tick = tick
        if (chance := self.dodge_of(dst)) > 0 and self.rng.random() < chance:
            self._emit(dst.x, dst.z, {"k": "miss", "src": src.id, "dst": dst.id, "why": "dodge", **extra})
            if dst.kind == "mob" and src.kind == "player":
                dst.threat[src.id] = dst.threat.get(src.id, 0.0) + 1.0
            return
        amt, crit = roll_damage(src.atk, spec["skill_pct"] * mult, dst.defense, src.duel_level or src.level, src.crit,
                                self.w.data.balance["damage"], self.rng)
        if src.kind == dst.kind == "player":
            amt = max(1, round(amt * self.w.data.balance["pvp"]["damage_mult"]))
        dst.hp = max(0, dst.hp - amt)
        self._emit(dst.x, dst.z, {"k": "dmg", "src": src.id, "dst": dst.id, "amt": amt, "crit": crit, **extra})
        if dst.kind == "mob" and src.kind == "player":
            dst.threat[src.id] = dst.threat.get(src.id, 0.0) + amt
        if dst.hp == 0:
            self._die(dst, src)
            return
        for fx in spec.get("effects", ()):
            if fx["type"] == "stun":
                dst.stun_until = max(dst.stun_until, tick + self.ticks(fx["duration_s"]))
                dst.cast = None
                dst.state = "idle"
            else:
                ox, oz = origin if origin is not None else (src.x, src.z)
                kx, kz = dst.x - ox, dst.z - oz
                d = math.hypot(kx, kz)
                if d < 1e-6:
                    kx, kz = dst.x - src.x, dst.z - src.z
                    d = math.hypot(kx, kz)
                kx, kz = (kx / d, kz / d) if d > 1e-6 else (math.sin(src.yaw), math.cos(src.yaw))
                self._move(dst, kx, kz, fx["distance_m"])
        self._touch(dst)

    def _die(self, e: Entity, killer: Entity | None = None) -> None:
        e.hp, e.state, e.cast, e.jy = 0, "dead", None, 0.0
        self.dead[e.id] = self.w.tick_no
        if isinstance(e, Player):
            e.inputs.clear()
            e.jump_n = 0
            e.sel = 0
            e.queued = None
        self._emit(e.x, e.z, {"k": "death", "id": e.id, **({"night": True} if e.night else {})})
        if e.kind == "player" and killer is not None and killer.kind == "player":
            pvp.on_kill(self.w, killer, e)
        if e.kind == "mob":
            loot.drop(self.w, e)
            quests.on_kill(self.w, e)
            loot.drop_quest_items(self.w, e)
            progression.award_xp(self.w, self, e)
            self.w.on_mob_death(e)
        self._touch(e)

    def tick(self, tick: int) -> None:
        for p in self.w.players.values():
            if p.cast is not None and tick >= p.cast[0]:
                self._complete(p)
            if p.cast is not None and p.cast[1] != "attack" and p.next_attack > tick:
                p.next_attack += 1  # the swing timer waits while an ability casts
            if p.queued is not None:
                self._fire_queued(p, tick)
            self._auto(p, tick)
        for m in self.w.mobs:
            if m.cast is not None and tick >= m.cast[0]:
                self._complete(m)
        self._projectiles()
        self._respawns(tick)
        for e in self._touched.values():
            e.refresh_sig()
        self._touched.clear()

    # --- projectiles ----------------------------------------------------------------------------------------------

    def _launch(self, owner: Entity, key: str, spec: Any, dst: Entity) -> None:
        """A homing projectile: each tick it flies toward the target's current position, through anything in between
        (the line of sight was checked at the windup start)."""
        self._pid += 1
        pr = Projectile(owner, spec, key, dst.id, owner.x, owner.z, HOMING_RANGE_MULT * float(spec["range"]), self._pid)
        self.projectiles.append(pr)
        self._emit(owner.x, owner.z, {"k": "proj", "id": pr.pid, "src": owner.id, "dst": dst.id, "ab": key,
                                      "pos": [round(owner.x, 2), round(owner.z, 2)], "speed": spec["speed"]})

    def _projectiles(self) -> None:
        alive = []
        for pr in self.projectiles:
            dst = self.w.entities.get(pr.dst)
            if dst is None or dst.state == "dead":
                self._emit(pr.x, pr.z, {"k": "proj_end", "id": pr.pid, "pos": [round(pr.x, 2), round(pr.z, 2)], "why": "lost"})
                continue
            dx, dz = dst.x - pr.x, dst.z - pr.z
            d = math.hypot(dx, dz)
            step = pr.spec["speed"] / self.w.tick_rate
            if d - step <= PROJECTILE_RADIUS + dst.radius:
                self._emit(dst.x, dst.z, {"k": "proj_end", "id": pr.pid, "pos": [round(dst.x, 2), round(dst.z, 2)], "why": "hit"})
                self._impact(pr, dst)
                continue
            pr.x, pr.z = pr.x + dx / d * step, pr.z + dz / d * step
            pr.left -= step
            if pr.left <= 0:
                self._emit(pr.x, pr.z, {"k": "proj_end", "id": pr.pid, "pos": [round(pr.x, 2), round(pr.z, 2)], "why": "range"})
            else:
                alive.append(pr)
        self.projectiles = alive

    def _impact(self, pr: Projectile, dst: Entity) -> None:
        if "splash" in pr.spec:
            self._area(pr.owner, pr.key, pr.spec, dst.x, dst.z, pr.spec["splash"], "heal_pct" in pr.spec)
        else:
            self._apply(pr.owner, dst, pr.spec, ab=pr.key)

    def _respawns(self, tick: int) -> None:
        for eid, t0 in list(self.dead.items()):
            e = self.w.entities.get(eid)
            if e is None or e.state != "dead":
                del self.dead[eid]
            elif e.kind == "player":
                if self.w.arena is None and tick >= t0 + self.ticks(PLAYER_RESPAWN_S):
                    self._respawn(e, *self.w.region.respawn)
            elif e.camp is not None:
                if tick >= t0 + self.ticks(DESPAWN_S):
                    self.w.camps.reap(e)
            elif self.w.instance_id is None and tick >= t0 + self.ticks(self.w.data.mobs[e.proto]["respawn_s"]):
                self._respawn(e, *self.w.spawn_pos(e.spawn))
            elif tick >= t0 + self.ticks(DESPAWN_S) and eid not in self._despawned:
                self._despawned.add(eid)
                self.w.grid.remove(eid)

    def _respawn(self, e: Entity, x: float, z: float) -> None:
        del self.dead[e.id]
        self._despawned.discard(e.id)
        e.x, e.z, e.hp, e.state = x, z, e.hp_max, "idle"
        e.fall = None
        e.deck, e.fy = self.w.region.stand(x, z, e.spawn.get("y") if e.kind == "mob" and e.spawn is not None else None)
        e.home_fy = e.fy if e.kind == "mob" and e.deck is not None else None
        e.stun_until = e.iframe_until = 0
        if e.kind == "mob":
            e.cd.clear()
        elif e.kind == "player":
            e.stamina, e.exhausted = e.stamina_max, False
        e.home = (x, z)
        self.w.grid.update(e.id, x, z)
        self._emit(x, z, {"k": "respawn", "id": e.id, "pos": [round(x, 2), round(z, 2)]})
        self._touch(e)
