import math
import random
from typing import Any

from ..world.entities import MOB_RADIUS, Entity

SWITCH_RATIO = 1.1
WANDER_SPEED = 0.4
WANDER_WAIT_S = (2.0, 6.0)
CAMP_WAIT_S = (6.0, 16.0)  # a camp's mobs mostly stand around their fire
ARRIVE_M = 0.3
LEASH_REGEN_S = 2.0
STEER_ANGLES = (0.0, 0.7, -0.7, 1.4, -1.4)
MIN_GAP = 2 * MOB_RADIUS
RESCAN_TICKS = 5
FLEE_AFTER_HIT_S = 4.0
FLEE_STEP_M = 8.0


class MobAI:
    """Per-mob state machine: idle (wander) -> chase/attack -> leash (return home, invulnerable, regen)."""

    def __init__(self, world: Any, rng: random.Random | None = None) -> None:
        self.w = world
        self.rng = rng or random.Random(0)
        self.cfg = world.data.balance["ai"]

    def tick(self, tick: int) -> None:
        for m in self.w.mobs:
            if m.scripted:
                continue
            if m.state == "dead":
                m.ai, m.target, m.wander_to = "idle", 0, None
                m.threat.clear()
                continue
            if tick < m.stun_until or m.cast is not None:
                continue
            self._think(m, tick, self.w.data.mobs[m.proto])
            m.refresh_sig()

    def _alive_player(self, pid: int) -> Entity | None:
        p = self.w.players.get(pid)
        return p if p is not None and p.state != "dead" else None

    def _flee(self, m: Entity, tick: int, data: Any) -> None:
        """Wildlife that runs: from a player closer than its aggro radius, and for a few seconds from whoever hurt it."""
        near, best = None, data["aggro_radius_m"]
        for eid in self.w.grid.candidates(m.x, m.z, best):
            p = self._alive_player(eid)
            if p is not None and (d := math.hypot(p.x - m.x, p.z - m.z)) <= best:
                near, best = p, d
        if m.threat and tick - m.combat_tick <= 1:  # hurt just now (the threat map stays: it credits the kill)
            near = self._alive_player(max(m.threat, key=m.threat.get)) or near
            m.flee_until = tick + round(FLEE_AFTER_HIT_S * self.w.tick_rate)
        elif m.threat and tick >= m.flee_until:
            m.threat.clear()
        if m.ai != "leash" and math.hypot(m.x - m.home[0], m.z - m.home[1]) > data["leash_radius_m"]:
            m.ai, m.flee_until = "leash", 0
        if m.ai == "leash":
            self._leash(m, tick, data)
        elif near is None and tick >= m.flee_until:
            m.ai = "idle"
            self._wander(m, tick, data)
        else:
            m.ai = "flee"
            dx, dz = (m.x - near.x, m.z - near.z) if near is not None else (math.sin(m.yaw), math.cos(m.yaw))
            d = math.hypot(dx, dz) or 1.0
            self._walk(m, m.x + dx / d * FLEE_STEP_M, m.z + dz / d * FLEE_STEP_M, data["move_speed_mps"] * m.speed_mult, steer=True)
            m.state = "move"

    def _think(self, m: Entity, tick: int, data: Any) -> None:
        wild = data.get("wildlife")
        if wild == "flee":
            self._flee(m, tick, data)
            return
        if m.ai != "leash":
            scan = m.ai != "chase" or (tick + m.id) % RESCAN_TICKS == 0  # a mob in a fight looks for newcomers a few times a second
            if scan and wild is None:  # wildlife that fights back never starts a fight
                for eid in self.w.grid.candidates(m.x, m.z, data["aggro_radius_m"]):
                    p = self.w.players.get(eid)
                    if p and p.state != "dead" and eid not in m.threat \
                            and (d := math.hypot(p.x - m.x, p.z - m.z)) <= data["aggro_radius_m"] \
                            and (m.boss or self._sees(m, p, d)):
                        m.threat[eid] = 0.0
            if wild is None and not m.threat and not m.boss and (tick + m.id) % RESCAN_TICKS == 0:
                self._listen(m, tick)
            give_up = data.get("give_up_m", self.cfg["give_up_m"])
            for pid in [i for i in m.threat if (p := self._alive_player(i)) is None
                        or (not m.boss and math.hypot(p.x - m.x, p.z - m.z) > give_up)]:
                del m.threat[pid]
            if scan and m.threat and "pack_radius_m" in data:
                self._call_pack(m, data["pack_radius_m"], give_up)
            leash = data["leash_radius_m"] if m.boss or wild else max(data["leash_radius_m"], self.cfg["leash_min_m"])
            if not m.boss and (math.hypot(m.x - m.home[0], m.z - m.home[1]) > leash
                               or (m.ai == "chase" and not m.threat)):
                m.ai, m.target, m.wander_to = "leash", 0, None
                m.threat.clear()
        if m.ai == "leash":
            self._leash(m, tick, data)
        elif m.threat:
            m.ai = "chase"
            self._chase(m, tick, data)
        else:
            m.ai = "idle"
            self._wander(m, tick, data)

    def _sees(self, m: Entity, p: Entity, dist: float) -> bool:
        """Line of sight: walls and obstacles between a mob and a player block it."""
        return dist < 1e-6 or self.w.combat._clear_line(m, (p.x - m.x) / dist, (p.z - m.z) / dist, dist, p)

    def _listen(self, m: Entity, tick: int) -> None:
        """A mob without a target hears a fight within `ai.noise_radius_m` and joins it `ai.noise_delay_s` later."""
        r, rate = self.cfg["noise_radius_m"], self.w.tick_rate
        if m.alert_at:
            if tick >= m.alert_at:
                p, m.alert_at = self._alive_player(m.alert_pid), 0
                if p is not None and math.hypot(p.x - m.x, p.z - m.z) <= r:
                    m.threat[p.id] = 0.0
            return
        for eid in self.w.grid.candidates(m.x, m.z, r):
            p = self._alive_player(eid)
            if p is not None and tick - p.combat_tick <= rate and math.hypot(p.x - m.x, p.z - m.z) <= r:
                m.alert_at, m.alert_pid = tick + round(self.cfg["noise_delay_s"] * rate), eid
                return

    def _call_pack(self, m: Entity, radius: float, give_up: float) -> None:
        """Pack mobs share aggro: nearby living packmates of the same kind join the fight."""
        for eid in self.w.grid.candidates(m.x, m.z, radius):
            o = self.w.entities[eid]
            if o is not m and o.kind == "mob" and o.proto == m.proto and o.state != "dead" and o.ai != "leash" \
                    and math.hypot(o.x - m.x, o.z - m.z) <= radius:
                for pid in m.threat:
                    p = self.w.players.get(pid)
                    if p is not None and math.hypot(p.x - o.x, p.z - o.z) <= give_up:
                        o.threat.setdefault(pid, 0.0)

    def _use_ability(self, m: Entity, tick: int, data: Any, t: Entity, dist: float) -> bool:
        for key in data["abilities"] if m.abilities is None else m.abilities:
            spec = self.w.data.abilities[key]
            if tick >= m.cd.get(key, 0) and dist <= spec["range"]:
                m.cd[key] = tick + round(spec["cooldown_s"] * m.cd_mult * self.w.tick_rate)
                self.w.combat.mob_ability(m, key, spec, t)
                return True
        return False

    def _leash(self, m: Entity, tick: int, data: Any) -> None:
        m.iframe_until = tick + 2
        m.hp = min(m.hp_max, m.hp + max(1, math.ceil(m.hp_max / (LEASH_REGEN_S * self.w.tick_rate))))
        if math.hypot(m.home[0] - m.x, m.home[1] - m.z) <= ARRIVE_M:
            m.ai, m.hp, m.iframe_until, m.state = "idle", m.hp_max, 0, "idle"
            return
        self._walk(m, *m.home, data["move_speed_mps"], steer=True)
        m.state = "move"

    def _pick(self, m: Entity) -> Entity:
        """Stick to the current target unless someone has clearly more threat; the closest of the top-threat ones wins."""
        th = m.threat
        if m.target not in th or max(th.values()) > th[m.target] * SWITCH_RATIO:
            m.target = max(th, key=lambda i: (th[i], -math.hypot(self.w.players[i].x - m.x, self.w.players[i].z - m.z)))
        return self.w.players[m.target]

    def _chase(self, m: Entity, tick: int, data: Any) -> None:
        t = self._pick(m)
        dist = math.hypot(t.x - m.x, t.z - m.z)
        if self._use_ability(m, tick, data, t, dist):
            return
        speed = data["move_speed_mps"] * m.speed_mult * (1.0 if m.boss else self.cfg["chase_speed_mult"])
        keep = data.get("keep_range_m", 0)
        if keep and not m.boss and dist < keep / 2:  # a ranged mob backs off from a player who closes in
            self._walk(m, m.x + (m.x - t.x), m.z + (m.z - t.z), speed, steer=True)
            m.state = "move"
        elif dist <= data["attack_range_m"] or dist <= keep:
            m.yaw = math.atan2(t.x - m.x, t.z - m.z)
            if dist > data["attack_range_m"]:
                m.state = "idle"
                self._separate(m)
                return
            if tick >= m.next_attack:
                interval = data["attack_interval_s"] * (1.0 if m.boss else self.cfg["attack_interval_mult"])
                m.next_attack = tick + round(interval * self.w.tick_rate)
                windup = data.get("attack_windup_s", self.cfg["attack_windup_s"])
                if windup > 0 and not m.boss:
                    self.w.combat.mob_ability(m, "attack", {
                        "shape": "cone", "range": data["attack_range_m"] + 0.3, "angle_deg": 100, "telegraph_s": windup,
                        "skill_pct": 1.0, "effects": ()}, t)
                else:
                    self.w.combat.attack(m, t)
            else:
                m.state = "idle"
            self._separate(m)
        else:
            self._walk(m, t.x, t.z, speed, steer=True)
            m.state = "move" if tick >= m.root_until else "attack"

    def _wander(self, m: Entity, tick: int, data: Any) -> None:
        if m.wander_to is None:
            m.state = "idle"
            if tick < m.wait_until:
                return
            (cx, cz), r = m.spawn["pos"], m.spawn["radius"]
            a, d = self.rng.uniform(0, math.tau), r * math.sqrt(self.rng.random())
            m.wander_to = (cx + math.cos(a) * d, cz + math.sin(a) * d)
        moved = self._walk(m, *m.wander_to, data["move_speed_mps"] * WANDER_SPEED, steer=False)
        if moved < 1e-3 or math.hypot(m.wander_to[0] - m.x, m.wander_to[1] - m.z) <= ARRIVE_M:
            m.wander_to = None
            m.wait_until = tick + round(self.rng.uniform(*(WANDER_WAIT_S if m.camp is None else CAMP_WAIT_S)) * self.w.tick_rate)
            m.state = "idle"
        else:
            m.state = "move"

    def _walk(self, m: Entity, tx: float, tz: float, speed: float, steer: bool) -> float:
        """One tick of movement toward (tx, tz); with steer, falls back to rotated headings around obstacles."""
        dx, dz = tx - m.x, tz - m.z
        d = math.hypot(dx, dz)
        if d < 1e-6 or self.w.tick_no < m.root_until:
            return 0.0
        step = min(speed * self.w.region.speed_mult(m.x, m.z) / self.w.tick_rate, d)
        best = None
        reg, band = self.w.region, self.w.data.balance["deck"]["level_band_m"]
        for a in STEER_ANGLES if steer else STEER_ANGLES[:1]:
            c, s = math.cos(a), math.sin(a)
            nx, nz, deck, fy, _ = reg.walk3(m, m.x + (dx * c - dz * s) / d * step, m.z + (dx * s + dz * c) / d * step,
                                            False, True, band)
            score = math.hypot(tx - nx, tz - nz)
            if best is None or score < best[0] - 1e-9:
                best = (score, nx, nz, deck, fy)
            if score <= d - 0.7 * step:
                break
        ox, oz = m.x, m.z
        m.x, m.z, m.deck, m.fy = best[1], best[2], best[3], best[4]
        moved = math.hypot(m.x - ox, m.z - oz)
        if moved > 1e-6:
            m.yaw = math.atan2(m.x - ox, m.z - oz)
        self._separate(m)
        return moved

    def _separate(self, m: Entity) -> None:
        px = pz = 0.0
        for eid in self.w.grid.candidates(m.x, m.z, MIN_GAP):
            o = self.w.entities[eid]
            if o is m or o.kind != "mob" or o.state == "dead" or self.w.apart(m, o):
                continue
            ex, ez = m.x - o.x, m.z - o.z
            d = math.hypot(ex, ez)
            if d >= MIN_GAP:
                continue
            ex, ez = (ex / d, ez / d) if d > 1e-6 else ((1.0, 0.0) if m.id > o.id else (-1.0, 0.0))
            px, pz = px + ex * (MIN_GAP - d) / 2, pz + ez * (MIN_GAP - d) / 2
        if px or pz:
            m.x, m.z = self.w.region.resolve(m.x + px, m.z + pz, m.radius, self.w.region.y_of(m))
        self.w.grid.update(m.id, m.x, m.z)
