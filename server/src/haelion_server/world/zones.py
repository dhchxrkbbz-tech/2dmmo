"""Zones of a generated map (`features.json` `zones`, shared/world/README.md): what the rules and the UI ask of a spot.

`safe` = no combat at all, `pvp` = players may fight each other (unless the spot is also safe), `level` = recommended
level band (the last matching band wins), `area` = named place; the smallest area around a spot is its `area`.
"""
import math
from typing import Any, NamedTuple


class Spot(NamedTuple):
    safe: bool
    pvp: bool  # inside a pvp zone and not inside a safe zone
    area: str | None  # smallest named area containing the spot
    areas: tuple[str, ...]  # all containing named areas, smallest first
    level: tuple[int, int] | None


class _Zone:
    __slots__ = ("kind", "id", "level", "box", "size", "_shape")

    def __init__(self, z: dict[str, Any]) -> None:
        self.kind, self.id = z["type"], z.get("id")
        self.level = tuple(z["range"]) if "range" in z else None
        shape = z["shape"]
        if shape == "polygon":
            pts = [(float(x), float(y)) for x, y in z["points"]]
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            self.box = (min(xs), min(ys), max(xs), max(ys))
            self.size = abs(sum(pts[i][0] * pts[i - 1][1] - pts[i - 1][0] * pts[i][1] for i in range(len(pts)))) / 2
            self._shape = pts
        elif shape == "circle":
            (cx, cz), r = z["center"], float(z["radius"])
            self.box = (cx - r, cz - r, cx + r, cz + r)
            self.size = math.pi * r * r
            self._shape = (float(cx), float(cz), r * r)
        elif shape == "rect":
            (cx, cz), (w, d) = z["center"], z["size"]
            self.box = (cx - w / 2, cz - d / 2, cx + w / 2, cz + d / 2)
            self.size = float(w * d)
            self._shape = None
        else:
            raise ValueError(f"unknown zone shape '{shape}'")

    def contains(self, x: float, z: float) -> bool:
        x0, z0, x1, z1 = self.box
        if not (x0 <= x <= x1 and z0 <= z <= z1):
            return False
        sh = self._shape
        if sh is None:
            return True
        if isinstance(sh, tuple):
            return (x - sh[0]) ** 2 + (z - sh[1]) ** 2 <= sh[2]
        inside, j = False, len(sh) - 1
        for i, (xi, zi) in enumerate(sh):
            xj, zj = sh[j]
            if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi:
                inside = not inside
            j = i
        return inside


class ZoneMap:
    def __init__(self, zones: list[dict[str, Any]]) -> None:
        zs = [_Zone(z) for z in zones]
        areas = sorted((z for z in zs if z.kind == "area"), key=lambda z: z.size)
        self._rules = [(*z.box, z) for z in zs if z.kind != "area"]
        self._safe = [(*z.box, z) for z in zs if z.kind == "safe"]
        self._areas = [(*z.box, z) for z in areas]
        self.area_ids = frozenset(z.id for z in areas)
        self._cache: dict[tuple, Spot] = {}

    def safe_at(self, x: float, z: float) -> bool:
        return any(x0 <= x <= x1 and z0 <= z <= z1 and zn.contains(x, z) for x0, z0, x1, z1, zn in self._safe)

    def at(self, x: float, z: float) -> Spot:
        safe = pvp = False
        level = None
        for x0, z0, x1, z1, zn in self._rules:
            if x0 <= x <= x1 and z0 <= z <= z1 and zn.contains(x, z):
                k = zn.kind
                if k == "safe":
                    safe = True
                elif k == "pvp":
                    pvp = True
                else:
                    level = zn.level
        areas = tuple(zn.id for x0, z0, x1, z1, zn in self._areas if x0 <= x <= x1 and z0 <= z <= z1 and zn.contains(x, z))
        key = (safe, pvp and not safe, areas, level)
        spot = self._cache.get(key)
        if spot is None:
            spot = self._cache[key] = Spot(safe, pvp and not safe, areas[0] if areas else None, areas, level)
        return spot
