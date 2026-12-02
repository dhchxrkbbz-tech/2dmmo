import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Exit:
    id: str
    x: float
    z: float
    radius: float
    to_region: str
    to_exit: str
    arrive: tuple[float, float]


@dataclass(frozen=True)
class Waypoint:
    id: str
    x: float
    z: float
    radius: float


@dataclass(frozen=True)
class Region:
    id: str
    min_x: float
    min_z: float
    max_x: float
    max_z: float
    spawn: tuple[float, float]
    respawn: tuple[float, float]
    circles: tuple[tuple[float, float, float], ...]
    boxes: tuple[tuple[float, float, float, float], ...]
    mob_spawns: tuple[Mapping[str, Any], ...]
    city_zone: tuple[float, float, float] | None = None
    city: bool = False
    safe: bool = False
    instance: bool = False
    boss_spawn: Mapping[str, Any] | None = None
    exits: tuple[Exit, ...] = ()
    waypoints: tuple[Waypoint, ...] = ()
    pvp: bool = False
    safe_zones: tuple[tuple[float, float, float], ...] = ()

    def in_safe_zone(self, x: float, z: float) -> bool:
        return any(math.hypot(x - cx, z - cz) <= r for cx, cz, r in self.safe_zones)

    def exit(self, exit_id: str) -> Exit:
        return next(e for e in self.exits if e.id == exit_id)

    @classmethod
    def from_data(cls, d: Mapping[str, Any]) -> "Region":
        circles, boxes = [], []
        for ob in d["obstacles"]:
            x, z = ob["pos"]
            if ob["shape"] == "circle":
                circles.append((x, z, ob["radius"]))
            else:
                w, h = ob["size"]
                boxes.append((x - w / 2, z - h / 2, x + w / 2, z + h / 2))
        return cls(
            id=d["id"],
            min_x=d["bounds"]["min"][0], min_z=d["bounds"]["min"][1],
            max_x=d["bounds"]["max"][0], max_z=d["bounds"]["max"][1],
            spawn=tuple(d["spawn"]), respawn=tuple(d["respawn"]),
            circles=tuple(circles), boxes=tuple(boxes), mob_spawns=tuple(d["mob_spawns"]),
            city_zone=(*zone["pos"], zone["radius"]) if (zone := d.get("city_zone")) else None,
            city=d["city"], safe=d.get("safe", False), instance=d.get("instance", False),
            boss_spawn=d.get("boss_spawn"),
            exits=tuple(Exit(e["id"], *e["pos"], e["radius"], e.get("to_region", ""), e.get("to_exit", ""),
                             tuple(e.get("arrive", (0.0, 0.0))))
                        for e in d.get("exits", ())),
            waypoints=tuple(Waypoint(w["id"], *w["pos"], w["radius"]) for w in d.get("waypoints", ())),
            pvp=d.get("pvp", False),
            safe_zones=tuple((*z["pos"], z["radius"]) for z in d.get("safe_zones", ())),
        )

    def resolve(self, x: float, z: float, r: float) -> tuple[float, float]:
        """Push a circle of radius r out of all obstacles and back inside the bounds."""
        for _ in range(3):
            moved = False
            for cx, cz, cr in self.circles:
                dx, dz = x - cx, z - cz
                lim = cr + r
                d2 = dx * dx + dz * dz
                if d2 < lim * lim:
                    d = math.sqrt(d2)
                    nx, nz = (dx / d, dz / d) if d > 1e-9 else (1.0, 0.0)
                    x, z, moved = cx + nx * lim, cz + nz * lim, True
            for x0, z0, x1, z1 in self.boxes:
                px, pz = min(max(x, x0), x1), min(max(z, z0), z1)
                dx, dz = x - px, z - pz
                d2 = dx * dx + dz * dz
                if d2 >= r * r:
                    continue
                if d2 > 1e-12:
                    d = math.sqrt(d2)
                    x, z = px + dx / d * r, pz + dz / d * r
                else:
                    gaps = ((x - x0, -1, 0), (x1 - x, 1, 0), (z - z0, 0, -1), (z1 - z, 0, 1))
                    g, sx, sz = min(gaps)
                    x, z = x + sx * (g + r), z + sz * (g + r)
                moved = True
            if not moved:
                break
        return (min(max(x, self.min_x + r), self.max_x - r), min(max(z, self.min_z + r), self.max_z - r))

    def blocked(self, x: float, z: float, r: float) -> bool:
        rx, rz = self.resolve(x, z, r)
        return abs(rx - x) > 1e-6 or abs(rz - z) > 1e-6
