import math
import random
import re
from dataclasses import dataclass, field
from typing import Any

from ..wire import Shared
from ..world import loot, progression, pvp, quests
from ..world.entities import Entity, Player
from .damage import Rng, roll_damage

EYE_M = 1.5  # eye height above the floor for deck sight lines
STEP_M = 0.25
PROJECTILE_RADIUS = 0.3
DESPAWN_S = 2.0
PLAYER_RESPAWN_S = 5.0
MOB_HIT = {"skill_pct": 1.0, "effects": ()}
ACT_ABILITY = re.compile(r"ab([1-4])")


@dataclass
class Projectile:
    owner: Entity
    spec: Any
    x: float
    z: float
    dx: float
    dz: float
    left: float
    pierce: int = 1  # hits left; the projectile ends with the last one
    pid: int = 0
    hit: set[int] = field(default_factory=set)  # entities already hit: never twice


class Combat:
    """Server-side combat: act handling, casts, dodge, projectiles, damage, death and respawn."""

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
        return e.state == "dead" or e.cast is not None or e.dodge is not None or self.w.tick_no < e.stun_until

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
        """The brief stop when a mob action starts (D-32); players are only slowed (`_start`, S-054)."""
        e.root_until = max(e.root_until, self.w.tick_no + self.w.action_root + 1)

    def act(self, p: Player, act: str, target: tuple[float, float] | None, move: tuple[float, float],
            aim: float | None = None) -> None:
        """`aim` is the cursor direction of the input: where the action goes when it has no target (and the dodge when
        there is no move)."""
        if self.locked(p) or p.state == "swim" or (act != "dodge" and self.w.region.in_safe_zone(p.x, p.z)):
            return
        tick = self.w.tick_no
        if act == "dodge":
            self._dodge(p, move, aim)
        elif act == "attack":
            spec = self.basic_spec(p)
            if tick >= p.next_attack:
                p.next_attack = tick + max(1, round(self.ticks(spec["interval_s"]) / p.atk_speed))
                self._start(p, "attack", spec, target, aim)
        elif act == "attack2" or ACT_ABILITY.fullmatch(act):
            cls = self.w.data.classes[p.proto]
            aid = cls["rmb"] if act == "attack2" else cls["abilities"][int(act[2]) - 1]
            if tick >= p.cd.get(aid, 0):
                spec = self.w.data.abilities[aid]
                ready = tick + self.ticks(spec["cooldown_s"])
                p.cd[aid] = ready
                self._emit_own(p, {"k": "cd", "ab": aid, "ready_tick": ready})
                self._start(p, aid, spec, target, aim)

    def basic_spec(self, p: Player) -> Any:
        """The left-click attack: the class basic attack, or the equipped weapon type's own (`weapon_basic`)."""
        cls = self.w.data.classes[p.proto]
        w = p.equip.get("weapon")
        wb = cls.get("weapon_basic")
        return wb.get(self.w.data.items["bases"][w.base]["type"], cls["basic_attack"]) if wb and w else cls["basic_attack"]

    def attack(self, src: Entity, dst: Entity, spec: Any = MOB_HIT) -> None:
        """Instant melee hit used by mob AI; goes through the same damage path as player attacks."""
        src.yaw, src.state = math.atan2(dst.x - src.x, dst.z - src.z), "attack"
        self.root(src)
        self._emit(src.x, src.z, {"k": "cast", "src": src.id, "ab": "attack", "target": [round(dst.x, 2), round(dst.z, 2)]})
        self._apply(src, dst, spec)

    def mob_ability(self, m: Entity, key: str, spec: Any, t: Entity) -> None:
        """Start a mob ability: windup now, effect at the resolve tick on the ground fixed at windup start
        (telegraphed shapes announce themselves with a `telegraph` event; projectiles just cast)."""
        dx, dz = t.x - m.x, t.z - m.z
        d = math.hypot(dx, dz)
        dx, dz = (dx / d, dz / d) if d > 1e-6 else (math.sin(m.yaw), math.cos(m.yaw))
        m.yaw = math.atan2(dx, dz)
        self.root(m)
        shape = spec["shape"]
        ox, oz = (t.x, t.z) if shape == "circle" and spec.get("center", "target") == "target" else (m.x, m.z)
        resolve = self.w.tick_no + (self.ticks(spec["cast_time_s"]) if shape == "projectile"
                                    else max(1, self.ticks(spec["telegraph_s"])))
        if shape == "projectile":
            self._emit(m.x, m.z, {"k": "cast", "src": m.id, "ab": key, "target": [round(t.x, 2), round(t.z, 2)]})
        else:
            ev: dict[str, Any] = {"k": "telegraph", "src": m.id, "ab": key, "shape": shape,
                                  "pos": [round(ox, 2), round(oz, 2)], "yaw": round(m.yaw, 3),
                                  "resolve_tick": resolve}
            if shape == "circle":
                ev["radius"] = spec["radius"]
            else:
                ev["length"] = spec["range"]
                if shape == "cone":
                    ev["angle"] = spec["angle_deg"]
                else:
                    ev["width"] = spec["width"]
            self._emit(m.x, m.z, ev)
        m.state = "cast"
        m.cast = (resolve, spec, (ox, oz, dx, dz), key)
        self._touch(m)
        if resolve <= self.w.tick_no:
            self._finish_mob_cast(m)

    def _finish_mob_cast(self, m: Entity) -> None:
        _, spec, (ox, oz, dx, dz), key = m.cast
        m.cast, m.state = None, "attack"
        self._touch(m)
        shape = spec["shape"]
        if shape == "projectile":
            self._launch(m, spec, dx, dz)
            return
        self._emit(m.x, m.z, {"k": "cast", "src": m.id, "ab": key, "target": [round(ox, 2), round(oz, 2)]})
        reach = spec["radius"] if shape == "circle" else spec["range"]
        for eid in sorted(self.w.grid.candidates(ox, oz, reach + 1)):
            e = self.w.entities[eid]
            ex, ez = e.x - ox, e.z - oz
            d = math.hypot(ex, ez)
            if not self._valid(m, e, False) or (shape != "line" and d > reach + e.radius):
                continue
            if shape == "cone" and d > 1e-6 and \
                    math.acos(max(-1.0, min(1.0, (ex * dx + ez * dz) / d))) > math.radians(spec["angle_deg"]) / 2:
                continue
            if shape == "line":
                along, across = ex * dx + ez * dz, abs(ex * dz - ez * dx)
                if not -e.radius <= along <= reach + e.radius or across > spec["width"] / 2 + e.radius:
                    continue
            self._apply(m, e, spec)

    def _start(self, p: Player, key: str, spec: Any, target: tuple[float, float] | None, aim_yaw: float | None = None) -> None:
        reach = float(spec.get("range", 0))
        dx, dz = (target[0] - p.x, target[1] - p.z) if target else (0.0, 0.0)
        d = math.hypot(dx, dz)
        if not d >= self.w.data.balance.get("combat", {}).get("aim_min_dist_m", 0.75):
            # no target, or one too close to give a stable direction: face the aim yaw (a near point stays the circle centre)
            yaw = p.yaw if aim_yaw is None else aim_yaw
            aim_d = d if 1e-6 <= d < math.inf else reach
            dx, dz, d = math.sin(yaw), math.cos(yaw), 1.0
        else:
            aim_d = min(d, reach)
        dx, dz = dx / d, dz / d
        if spec["shape"] == "circle":
            aim_d = self._clear_aim(p, dx, dz, aim_d)
        aim = (p.x + dx * aim_d, p.z + dz * aim_d, dx, dz)
        p.yaw = math.atan2(dx, dz)
        p.slow_until = max(p.slow_until, self.w.tick_no + self.w.action_root + 1)
        p.slow_mult = spec.get("move_mult", self.w.data.balance["combat"]["attack_move_mult"])
        self._emit(p.x, p.z, {"k": "cast", "src": p.id, "ab": key, "target": [round(aim[0], 2), round(aim[1], 2)]})
        n = self.ticks(spec.get("cast_time_s", 0))
        if n > 0:
            p.cast = (self.w.tick_no + n, spec, aim)
            p.state = "cast"
        else:
            p.state = "attack"
            self._resolve(p, spec, aim)
        self._touch(p)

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

    def _dodge(self, p: Player, move: tuple[float, float], aim: float | None = None) -> None:
        cfg = self.w.data.balance["dodge"]
        tick = self.w.tick_no
        p.dodge_used = [t for t in p.dodge_used if t > tick]
        if len(p.dodge_used) >= cfg["charges"] or p.stamina < cfg["stamina_cost"]:
            return
        length = math.hypot(*move)
        yaw = p.yaw if aim is None else aim
        dx, dz = (move[0] / length, move[1] / length) if length > 1e-6 else (math.sin(yaw), math.cos(yaw))
        steps = max(1, self.ticks(cfg["duration_s"]))
        style = self.w.data.classes[p.proto]["dodge_style"]
        ev: dict[str, Any] = {"k": "dodge", "src": p.id, "style": style, "yaw": round(math.atan2(dx, dz), 3)}
        if style == "blink":
            self._blink(p, dx, dz, cfg["blink_distance_m"])
            ev["to"] = [round(p.x, 2), round(p.z, 2)]
            p.dodge = (steps, dx, dz, 0.0)  # in place for the rest of the window: i-frames, no actions
        else:
            p.dodge = (steps, dx, dz, cfg["distance_m"] / steps)
        p.iframe_until = tick + self.ticks(cfg["iframe_s"])
        p.dodge_used.append(tick + self.ticks(cfg["recharge_s"]))
        p.stamina -= cfg["stamina_cost"]
        p.stamina_spent = tick
        p.yaw = math.atan2(dx, dz)
        p.state = "dodge"
        self._emit(p.x, p.z, ev)
        left = cfg["charges"] - len(p.dodge_used)
        self._emit_own(p, {"k": "cd", "ab": "dodge", "charges": left,
                           "ready_tick": tick if left else min(p.dodge_used)})
        self._touch(p)

    def _blink(self, p: Player, dx: float, dz: float, dist: float) -> None:
        """Instant teleport along (dx, dz): walks the path in short steps and stops at the last spot that needs no push
        out of an obstacle or the world edge and whose step the terrain allows, so it never passes a wall."""
        reg, x, z = self.w.region, p.x, p.z
        n = max(1, math.ceil(dist / STEP_M))
        for _ in range(n):
            nx, nz = x + dx * dist / n, z + dz * dist / n
            if reg.blocked(nx, nz, p.radius, reg.y_of(p)) or (reg.terrain is not None and not reg.terrain.can_step(x, z, nx, nz, True)):
                break
            x, z = nx, nz
        p.x, p.z = x, z
        if reg.settle(p):
            self.w._fall_start(p)
        self.w.grid.update(p.id, x, z)
        self._touch(p)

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

    def _resolve(self, p: Entity, spec: Any, aim: tuple[float, float, float, float]) -> None:
        shape, heal = spec["shape"], "heal_pct" in spec
        ax, az, dx, dz = aim
        if shape == "projectile":
            self._launch(p, spec, dx, dz)
            return
        hits: list[Entity] = []
        if shape == "self":
            hits = [p] if heal else []
        else:
            cx, cz, r = (p.x, p.z, spec["range"]) if shape == "melee_arc" else (ax, az, spec["radius"])
            half = math.radians(spec.get("angle_deg", 360)) / 2
            for eid in sorted(self.w.grid.candidates(cx, cz, r + 1)):
                e = self.w.entities[eid]
                ex, ez = e.x - cx, e.z - cz
                d = math.hypot(ex, ez)
                if not self._valid(p, e, heal) or d > r + e.radius:
                    continue
                if shape == "melee_arc" and d > 1e-6 and math.acos(max(-1.0, min(1.0, (ex * dx + ez * dz) / d))) > half:
                    continue
                if shape == "melee_arc" and d > 1e-6 and not self._clear_line(p, ex / d, ez / d, d - e.radius, e):
                    continue
                hits.append(e)
            if shape == "melee_arc":
                hits.sort(key=lambda e: (math.hypot(e.x - p.x, e.z - p.z), e.id))
                cap = self.w.data.balance["combat"]["melee_max_targets"]
                del hits[int(spec.get("max_targets", cap)):]
        extra = self.w.data.balance["combat"]["melee_extra_target_mult"] if shape == "melee_arc" else 1.0
        for i, e in enumerate(hits):
            self._apply(p, e, spec, extra if i else 1.0)

    def _apply(self, src: Entity, dst: Entity, spec: Any, mult: float = 1.0) -> None:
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
        amt, crit = roll_damage(src.atk, spec["skill_pct"] * mult, dst.defense, src.duel_level or src.level, src.crit,
                                self.w.data.balance["damage"], self.rng)
        if src.kind == dst.kind == "player":
            amt = max(1, round(amt * self.w.data.balance["pvp"]["damage_mult"]))
        dst.hp = max(0, dst.hp - amt)
        src.combat_tick = dst.combat_tick = tick
        self._emit(dst.x, dst.z, {"k": "dmg", "src": src.id, "dst": dst.id, "amt": amt, "crit": crit})
        if dst.kind == "mob" and src.kind == "player":
            dst.threat[src.id] = dst.threat.get(src.id, 0.0) + amt
        if dst.hp == 0:
            self._die(dst, src)
            return
        for fx in spec.get("effects", ()):
            if fx["type"] == "stun":
                dst.stun_until = max(dst.stun_until, tick + self.ticks(fx["duration_s"]))
                dst.cast = None
                if dst.dodge is None:
                    dst.state = "idle"
            else:
                kx, kz = dst.x - src.x, dst.z - src.z
                d = math.hypot(kx, kz)
                kx, kz = (kx / d, kz / d) if d > 1e-6 else (math.sin(src.yaw), math.cos(src.yaw))
                self._move(dst, kx, kz, fx["distance_m"])
        self._touch(dst)

    def _die(self, e: Entity, killer: Entity | None = None) -> None:
        e.hp, e.state, e.cast, e.dodge, e.jy = 0, "dead", None, None, 0.0
        self.dead[e.id] = self.w.tick_no
        if isinstance(e, Player):
            e.inputs.clear()
            e.jump_n = 0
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
                _, spec, aim = p.cast
                p.cast, p.state = None, "attack"
                self._resolve(p, spec, aim)
                self._touch(p)
            if p.dodge is not None:
                steps, dx, dz, length = p.dodge
                self._move(p, dx, dz, length)
                p.dodge = (steps - 1, dx, dz, length) if steps > 1 else None
                if p.dodge is None:
                    p.state = "idle"
        for m in self.w.mobs:
            if m.cast is not None and tick >= m.cast[0]:
                self._finish_mob_cast(m)
        self._projectiles()
        self._respawns(tick)
        for e in self._touched.values():
            e.refresh_sig()
        self._touched.clear()

    def _launch(self, owner: Entity, spec: Any, dx: float, dz: float) -> None:
        """A projectile flies straight along (dx, dz) for the full `range`, whatever the aim point was; it ends at the
        last of `pierce` (default 1) hostile hits, at an obstacle or the world edge, or at its range."""
        self._pid += 1
        pr = Projectile(owner, spec, owner.x, owner.z, dx, dz, float(spec["range"]), int(spec.get("pierce", 1)), self._pid)
        self.projectiles.append(pr)
        self._emit(owner.x, owner.z, {"k": "proj", "id": pr.pid, "src": owner.id, "pos": [round(owner.x, 2), round(owner.z, 2)],
                                      "dir": [round(dx, 3), round(dz, 3)], "speed": spec["speed"], "range": spec["range"],
                                      "pierce": pr.pierce})

    def _projectiles(self) -> None:
        alive = []
        for pr in self.projectiles:
            heal = "heal_pct" in pr.spec
            length = min(pr.spec["speed"] / self.w.tick_rate, pr.left)
            n = max(1, math.ceil(length / STEP_M))
            why = ""
            for _ in range(n):
                pr.x += pr.dx * length / n
                pr.z += pr.dz * length / n
                if self.w.region.blocked(pr.x, pr.z, 0.05, self.w.region.y_of(pr.owner)):
                    why = "blocked"
                    break
                near = []
                for eid in self.w.grid.candidates(pr.x, pr.z, 2.0):
                    e = self.w.entities[eid]
                    d = math.hypot(e.x - pr.x, e.z - pr.z)
                    if e is not pr.owner and eid not in pr.hit and d <= PROJECTILE_RADIUS + e.radius \
                            and self._valid(pr.owner, e, heal):
                        near.append((d, eid, e))
                for _, eid, e in sorted(near, key=lambda t: t[:2]):
                    self._apply(pr.owner, e, pr.spec)
                    pr.hit.add(eid)
                    pr.pierce -= 1
                    if pr.pierce <= 0:
                        why = "hit"
                        break
                if why:
                    break
            pr.left -= length
            if not why and pr.left <= 1e-9:
                why = "range"
            if why:
                self._emit(pr.x, pr.z, {"k": "proj_end", "id": pr.pid, "pos": [round(pr.x, 2), round(pr.z, 2)], "why": why})
            else:
                alive.append(pr)
        self.projectiles = alive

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
