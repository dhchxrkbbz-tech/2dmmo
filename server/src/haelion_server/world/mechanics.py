import math
import random
from typing import Any

from .entities import Entity, Player


class Mechanics:
    """Team mechanics of a boss phase (bosses.json phase 'mechanics'), emitted as `mark` events:
    spread (marked players explode on their neighbours), stack (shared damage split by who stands in the circle),
    fixate (an add chases one player and explodes on contact or when its time is up)."""

    def __init__(self, fight: Any) -> None:
        self.f, self.w = fight, fight.w
        self.rng = random.Random()
        self.next: list[int] = []
        self.pending: list[dict[str, Any]] = []
        self.fixates: list[dict[str, Any]] = []

    def _alive(self) -> list[Player]:
        return sorted((p for p in self.w.players.values() if p.state != "dead"), key=lambda p: p.id)

    def _ticks(self, seconds: float) -> int:
        return round(seconds * self.w.tick_rate)

    def enter_phase(self, spec: dict[str, Any], tick: int) -> None:
        self.next = [tick + self._ticks(m["first_s"]) for m in spec.get("mechanics", ())]

    def _mark(self, src: Entity, kind: str, targets: list[Player], radius: float, resolve: int) -> None:
        self.w.combat._emit(self.f.boss.x, self.f.boss.z, {
            "k": "mark", "src": src.id, "kind": kind, "targets": [p.id for p in targets],
            "radius": radius, "resolve_tick": resolve})

    def _hit(self, p: Entity, skill_pct: float) -> None:
        self.w.combat._apply(self.f.boss, p, {"skill_pct": skill_pct, "effects": ()})

    def _blast(self, x: float, z: float, radius: float, ab: str, skip: int = 0) -> list[Player]:
        """Everyone alive standing in the circle (the boss's own cast event shows it)."""
        self.w.combat._emit(x, z, {"k": "cast", "src": self.f.boss.id, "ab": ab, "target": [round(x, 2), round(z, 2)]})
        return [p for p in self._alive() if p.id != skip and math.hypot(p.x - x, p.z - z) <= radius + p.radius]

    def tick(self, tick: int, phase_spec: dict[str, Any]) -> None:
        mechs = phase_spec.get("mechanics", ())
        for i, m in enumerate(mechs):
            if tick >= self.next[i] and (alive := self._alive()):
                self.next[i] = tick + self._ticks(m["every_s"])
                self._start(m, alive, tick)
        for mk in [mk for mk in self.pending if tick >= mk["resolve"]]:
            self.pending.remove(mk)
            self._resolve(mk)
        for fx in list(self.fixates):
            self._chase(fx, tick)

    def _start(self, m: dict[str, Any], alive: list[Player], tick: int) -> None:
        kind, boss = m["kind"], self.f.boss
        if kind == "fixate":
            for target in self.rng.sample(alive, min(m["count"], len(alive))):
                self._fixate(m, target, tick)
            return
        n = min(len(alive), max(1, math.ceil(len(alive) / m["per_players"]))) if kind == "spread" else 1
        targets = self.rng.sample(alive, n)
        resolve = tick + self._ticks(m["delay_s"])
        self.pending.append({"kind": kind, "targets": [p.id for p in targets], "resolve": resolve, "m": m})
        self._mark(boss, kind, targets, m["radius"], resolve)

    def _resolve(self, mk: dict[str, Any]) -> None:
        m = mk["m"]
        marked = [p for pid in mk["targets"] if (p := self.w.players.get(pid)) is not None and p.state != "dead"]
        for t in marked:
            if mk["kind"] == "spread":
                for q in self._blast(t.x, t.z, m["radius"], "raid_spread", skip=t.id):
                    self._hit(q, m["skill_pct"])
            else:
                inside = self._blast(t.x, t.z, m["radius"], "raid_stack")
                for q in inside:
                    self._hit(q, m["skill_pct"] / len(inside))

    def _fixate(self, m: dict[str, Any], target: Player, tick: int) -> None:
        boss = self.f.boss
        add = self.w.spawn_mob({"mob": m["mob"], "pos": (boss.x, boss.z), "radius": 0})
        add.scripted = True
        until = tick + self._ticks(m["max_s"])
        self.fixates.append({"add": add, "target": target.id, "until": until, "m": m})
        self._mark(add, "fixate", [target], m["radius"], until)

    def _chase(self, fx: dict[str, Any], tick: int) -> None:
        add, m = fx["add"], fx["m"]
        if add.state == "dead":
            self._remove(fx)
            return
        target = self.w.players.get(fx["target"])
        if target is None or target.state == "dead":
            alive = self._alive()
            if not alive:
                self._remove(fx)
                return
            target = self.rng.choice(alive)
            fx["target"] = target.id
            self._mark(add, "fixate", [target], m["radius"], fx["until"])
        dx, dz = target.x - add.x, target.z - add.z
        d = math.hypot(dx, dz)
        if d <= m["contact_m"] or tick >= fx["until"]:
            for q in self._blast(add.x, add.z, m["radius"], "fixate_blast"):
                self._hit(q, m["skill_pct"])
            self._remove(fx)
            return
        step = min(self.w.data.mobs[add.proto]["move_speed_mps"] / self.w.tick_rate, d)
        add.x, add.z = self.w.region.resolve(add.x + dx / d * step, add.z + dz / d * step, add.radius)
        add.yaw, add.state = math.atan2(dx, dz), "move"
        self.w.grid.update(add.id, add.x, add.z)
        add.refresh_sig()

    def _remove(self, fx: dict[str, Any]) -> None:
        self.fixates.remove(fx)
        if fx["add"] in self.w.mobs:
            self.w.remove_mob(fx["add"])

    def clear(self) -> None:
        for fx in list(self.fixates):
            self._remove(fx)
        self.pending.clear()
        self.next = []
