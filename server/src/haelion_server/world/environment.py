"""Time of day and weather (W-005, D-45): a day is `balance.world.day_s` of real time, derived from the wall clock;
weather is a seeded state machine per weather zone (weather.json: a region's areas map to weather zones). Both are cosmetic and only announced to the clients."""
import math
import random
from collections.abc import Callable, Mapping
from typing import Any

KINDS = ("clear", "cloudy", "rain", "storm", "fog", "snow")
SEASONS = ("spring", "summer", "autumn", "winter")
FROZEN_DAY_S = 1_000_000_000  # reported day length while `balance.world.fixed_time` freezes the clock


def time_of_day(now_s: float, day_s: float) -> float:
    """0..1 through the day; 0 is midnight, 0.5 noon."""
    return (now_s % day_s) / day_s


def phase(t: float, phases: Mapping[str, float]) -> str:
    """`phases` = {"dawn", "day", "dusk", "night"}: the times of day at which each phase starts (night wraps midnight)."""
    if t >= phases["night"] or t < phases["dawn"]:
        return "night"
    if t < phases["day"]:
        return "dawn"
    return "day" if t < phases["dusk"] else "dusk"


class Weather:
    """State machine of one zone. `advance(now_ms)` is a pure function of the elapsed time, so the sequence does not
    depend on how often it is called."""

    def __init__(self, zone: str, cfg: Mapping[str, Any], now_ms: int, seed: str = "haelion") -> None:
        spec = cfg["zones"][zone]
        self.zone, self.season, self.fade_s = zone, spec["season"], cfg["transition_s"]
        self._kinds = cfg["kinds"]
        weights = {**cfg["seasons"][self.season], **spec.get("weights", {})}
        self._kind_list = [k for k in KINDS if weights.get(k, 0) > 0]
        self._weights = [weights[k] for k in self._kind_list]
        self._rng = random.Random(f"{seed}/{zone}")
        self._angle = self._rng.uniform(0, math.tau)
        self.kind, self.intensity, self.strength, self.until_ms = "clear", 0.0, 0.0, now_ms
        self._roll(now_ms)

    def _roll(self, start_ms: int) -> None:
        self.kind = self._rng.choices(self._kind_list, self._weights)[0]
        k = self._kinds[self.kind]
        self.intensity = self._rng.uniform(*k["intensity"])
        self.strength = self._rng.uniform(*k["wind"])
        self._angle += self._rng.uniform(-1.0, 1.0)
        self.until_ms = start_ms + round(self._rng.uniform(*k["duration_s"]) * 1000)

    def advance(self, now_ms: int) -> bool:
        changed = False
        while now_ms >= self.until_ms:
            self._roll(self.until_ms)
            changed = True
        return changed

    def message(self) -> dict[str, Any]:
        return {"zone": self.zone, "season": self.season, "kind": self.kind, "intensity": round(self.intensity, 2),
                "wind": {"dir": [round(math.sin(self._angle), 3), round(math.cos(self._angle), 3)],
                         "strength": round(self.strength, 2)},
                "until_ms": self.until_ms, "fade_s": self.fade_s}


class Environment:
    """The realm's clock and weather: `world_time` and `weather` messages on entering a region, on crossing into another
    weather zone and on change."""

    def __init__(self, realm: Any, clock: Callable[[], float] | None = None, seed: str = "haelion") -> None:
        self.realm = realm
        self.clock = clock or (lambda: realm.utc())
        w = realm.data.balance["world"]
        self.day_s, self.sync_s, self.phases = w["day_s"], w["time_sync_s"], w["phases"]
        self.fixed_time: float | None = w.get("fixed_time")
        self.weather_on: bool = w.get("weather_enabled", True)
        # a region's `environment` object overrides the global `balance.world` values
        self._region: dict[str, tuple[float | None, bool]] = {}
        for rid, reg in realm.data.regions.items():
            ov = reg.get("environment", {})
            self._region[rid] = (ov.get("fixed_time", self.fixed_time), ov.get("weather_enabled", self.weather_on))
        now_ms = round(self.clock() * 1000)
        self.zones = ({z: Weather(z, realm.data.weather, now_ms, seed) for z in realm.data.weather["zones"]}
                      if any(on for _, on in self._region.values()) else {})
        self.next_sync = 0.0
        self.offset_s = 0.0  # only dev_time moves it; the day is otherwise the wall clock

    def fixed_in(self, region_id: str | None) -> float | None:
        return self._region[region_id][0] if region_id in self._region else self.fixed_time

    def weather_in(self, region_id: str | None) -> bool:
        return self._region[region_id][1] if region_id in self._region else self.weather_on

    def _t(self, now: float, region_id: str | None = None) -> float:
        fixed = self.fixed_in(region_id)
        return fixed if fixed is not None else time_of_day(now + self.offset_s, self.day_s)

    def time_msg(self, now: float, region_id: str | None = None) -> dict[str, Any]:
        """With a fixed time the clock is frozen: the day length is reported as `FROZEN_DAY_S`, so the client's
        interpolation `t + (now - server_ms) / day_s` stays at the fixed time."""
        frozen = self.fixed_in(region_id) is not None
        return {"t": round(self._t(now, region_id), 6), "day_s": FROZEN_DAY_S if frozen else self.day_s,
                "server_ms": round(now * 1000)}

    def phase(self, now: float | None = None, region_id: str | None = None) -> str:
        now = self.clock() if now is None else now
        return phase(self._t(now, region_id), self.phases)

    def _send_time(self, now: float) -> None:
        msgs: dict[str, dict[str, Any]] = {}
        for p in self.realm.all_players():
            if p.region not in msgs:
                msgs[p.region] = self.time_msg(now, p.region)
            p.session.send_nowait("world_time", msgs[p.region])

    def set_time(self, t: float) -> None:
        """Dev: jump the time of day to `t` (0..1) for everyone."""
        now = self.clock()
        self.offset_s = t * self.day_s - now % self.day_s
        self._send_time(now)

    def zone_for(self, region_id: str, spot: Any) -> str | None:
        """Weather zone at a spot: that of its smallest area that has one, else the region's default."""
        cfg = self.realm.data.weather.get("regions", {}).get(region_id) if self.weather_in(region_id) else None
        if cfg is None:
            return None
        return next((cfg["areas"][a] for a in spot.areas if a in cfg["areas"]), cfg["default"])

    def on_move(self, p: Any, region_id: str, spot: Any) -> None:
        wz = self.zone_for(region_id, spot)
        if wz is not None and wz != p.wzone:
            p.wzone = wz
            p.session.send_nowait("weather", self.zones[wz].message())

    def _players_in(self, zone: str) -> list[Any]:
        return [p for p in self.realm.all_players() if p.instance is None and p.wzone == zone]

    def force_weather(self, zone: str, kind: str, intensity: float, wind: tuple[float, float, float] | None,
                      fade_s: float | None, hold_s: float = 600.0) -> dict[str, Any]:
        """Dev: set a zone's weather for `hold_s` seconds, then the seeded sequence resumes."""
        wz = self.zones[zone]
        wz.kind, wz.intensity = kind, intensity
        if wind is not None:
            dx, dz, wz.strength = wind
            wz._angle = math.atan2(dx, dz)
        if fade_s is not None:
            wz.fade_s = fade_s
        wz.until_ms = round((self.clock() + hold_s) * 1000)
        msg = wz.message()
        for p in self._players_in(zone):
            p.session.send_nowait("weather", msg)
        return msg

    def enter(self, p: Any) -> None:
        """Right after `world_enter` / `region_change`: the clock, and the weather where the player stands (none in an
        instance)."""
        p.session.send_nowait("world_time", self.time_msg(self.clock(), p.region))
        p.wzone = ""
        if p.instance is None and (spot := self.realm.of(p).region.spot(p.x, p.z)) is not None:
            self.on_move(p, p.region, spot)

    def tick(self) -> None:
        now = self.clock()
        if now >= self.next_sync:
            self.next_sync = now + self.sync_s
            self._send_time(now)
        now_ms = round(now * 1000)
        for zone, wz in self.zones.items():
            if wz.advance(now_ms):
                msg = wz.message()
                for p in self._players_in(zone):
                    p.session.send_nowait("weather", msg)
