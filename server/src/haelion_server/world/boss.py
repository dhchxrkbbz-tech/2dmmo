from typing import Any

from .entities import Entity
from .mechanics import Mechanics


class BossFight:
    """Phases, adds and enrage of one boss (bosses.json). phase 0 = not pulled; 1.. = the active phase."""

    def __init__(self, world: Any, boss: Entity, spec: Any) -> None:
        self.w, self.boss, self.spec = world, boss, spec
        self.atk0, self.hp0 = boss.atk, boss.hp_max
        self.base_atk = boss.atk
        self.phase = 0
        self.enrage_tick = 0
        self.enraged = False
        self.done = False
        self.adds: list[Entity] = []
        self.mech = Mechanics(self)

    def _emit(self) -> None:
        b = self.boss
        self.w.combat._emit(b.x, b.z, {"k": "boss", "id": b.id, "phase": self.phase, "enrage_tick": self.enrage_tick})

    def _enter(self, n: int) -> None:
        ph, b = self.spec["phases"][n - 1], self.boss
        b.abilities = tuple(ph["abilities"])
        b.speed_mult, b.cd_mult = ph.get("speed_mult", 1.0), ph.get("cooldown_mult", 1.0)
        self.phase = n
        self._refresh_atk()
        self.mech.enter_phase(ph, self.w.tick_no)
        adds = ph.get("adds")
        if adds:
            for i in range(adds["count"]):
                x, z = adds["positions"][i % len(adds["positions"])]
                a = self.w.spawn_mob({"mob": adds["mob"], "pos": (x, z), "radius": 0})
                a.threat = dict(b.threat)
                self.adds.append(a)

    def _scale(self) -> None:
        """At the pull: boss HP (keeping the current HP share) and damage grow with the players in the instance."""
        sc = self.spec.get("scaling")
        if sc is None:
            return
        extra, b = max(0, len(self.w.players) - 1), self.boss
        frac = b.hp / b.hp_max
        b.hp_max = round(self.hp0 * (1 + sc["hp_per_extra_player"] * extra))
        b.hp = max(1, round(frac * b.hp_max))
        self.base_atk = self.atk0 * (1 + sc["dmg_per_extra_player"] * extra)
        self.w.combat._touch(b)

    def _refresh_atk(self) -> None:
        mult = self.spec["phases"][self.phase - 1].get("dmg_mult", 1.0)
        self.boss.atk = self.base_atk * mult * (self.spec["enrage_dmg_mult"] if self.enraged else 1.0)

    def tick(self, tick: int) -> None:
        b = self.boss
        if self.done:
            return
        if b.state == "dead":
            self.done = True
            self._drop_adds()
            return
        if self.phase == 0:
            if b.threat:
                self.enrage_tick = tick + round(self.spec["enrage_s"] * self.w.tick_rate)
                self._scale()
                self._enter(1)
                self._emit()
            return
        if self.check_wipe():
            return
        pct = 100.0 * b.hp / b.hp_max
        target = max(i + 1 for i, ph in enumerate(self.spec["phases"]) if pct <= ph["hp_pct"])
        if target > self.phase:
            for n in range(self.phase + 1, target + 1):
                self._enter(n)
            self._emit()
        if not self.enraged and tick >= self.enrage_tick:
            self.enraged = True
            self._refresh_atk()
        self.mech.tick(tick, self.spec["phases"][self.phase - 1])

    def check_wipe(self) -> bool:
        """Every player dead or gone: the boss resets to full health with its adds removed."""
        if self.phase == 0 or self.done or any(p.state != "dead" for p in self.w.players.values()):
            return False
        self.reset()
        return True

    def _drop_adds(self) -> None:
        self.mech.clear()
        for a in self.adds:
            self.w.remove_mob(a)
        self.adds.clear()

    def reset(self) -> None:
        b = self.boss
        self._drop_adds()
        self.phase, self.enrage_tick, self.enraged = 0, 0, False
        b.hp_max = self.hp0
        self.base_atk = self.atk0
        b.hp, b.state, b.cast, b.ai, b.target, b.wander_to = b.hp_max, "idle", None, "idle", 0, None
        b.threat.clear()
        b.cd.clear()
        b.stun_until = b.iframe_until = 0
        b.abilities, b.speed_mult, b.cd_mult, b.atk = None, 1.0, 1.0, self.base_atk
        b.x, b.z = b.home
        self.w.grid.update(b.id, b.x, b.z)
        self.w.combat.projectiles = [pr for pr in self.w.combat.projectiles if pr.owner is not b]
        self.w.combat._touch(b)
        self._emit()
