import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from .decks import DeckMap
from .terrain import Terrain, WalkArea
from .zones import Spot, ZoneMap

BODY_LO, BODY_HI = 0.3, 1.8  # a collider with a height range applies to a body spanning floor + 0.3 .. floor + 1.8 m
CELL_M = 4.0
REACH_M = 1.2  # a solid is registered this far beyond its outline: no body that blocks is wider


@dataclass(frozen=True)
class Exit:
    """Leaves a dungeon (instance templates only): the world has no exits between places."""
    id: str
    x: float
    z: float
    radius: float


@dataclass(frozen=True)
class Waypoint:
    id: str
    x: float
    z: float
    radius: float


class Colliders:
    """Static circles and (rotated) boxes of a terrain map in a coarse hash grid, so a query touches only its neighbourhood.

    circle = (0, x, z, r); box = (1, cx, cz, half_w, half_d, cos, sin) with local axes x = (cos, -sin), z = (sin, cos).
    """

    def __init__(self, solids: list[tuple[float, ...]], slows: list[tuple[float, float, float, float]]) -> None:
        self._solid: dict[tuple[int, int], list[tuple[float, ...]]] = {}
        self._slow: dict[tuple[int, int], list[tuple[float, float, float, float]]] = {}
        for sh in solids:
            if sh[0] in (0, 2):
                ex = ez = sh[3]
            else:
                ex, ez = sh[3] * abs(sh[5]) + sh[4] * abs(sh[6]), sh[3] * abs(sh[6]) + sh[4] * abs(sh[5])
            self._put(self._solid, sh, sh[1], sh[2], ex + REACH_M, ez + REACH_M)
        for sl in slows:
            self._put(self._slow, sl, sl[0], sl[1], sl[2], sl[2])

    @staticmethod
    def _put(grid: dict[Any, list[Any]], item: Any, cx: float, cz: float, ex: float, ez: float) -> None:
        for i in range(math.floor((cx - ex) / CELL_M), math.floor((cx + ex) / CELL_M) + 1):
            for j in range(math.floor((cz - ez) / CELL_M), math.floor((cz + ez) / CELL_M) + 1):
                grid.setdefault((i, j), []).append(item)

    def near(self, x: float, z: float) -> list[tuple[float, ...]]:
        return self._solid.get((math.floor(x / CELL_M), math.floor(z / CELL_M)), [])

    def slow(self, x: float, z: float) -> float:
        k = 1.0
        for cx, cz, r, f in self._slow.get((math.floor(x / CELL_M), math.floor(z / CELL_M)), ()):
            if (x - cx) ** 2 + (z - cz) ** 2 < r * r:
                k = min(k, f)
        return k


def yrange(sh: tuple[float, ...]) -> tuple[float, float] | None:
    """Height range of a solid, None = infinite (every shape without `y0`/`y1`, as before decks existed).
    Layouts: circle (0, x, z, r[, y0, y1]); box (1, cx, cz, hw, hd, cos, sin[, y0, y1]); profile circle (2, x, z, rmax, y0, y1, profile)."""
    if sh[0] == 1:
        return (sh[7], sh[8]) if len(sh) == 9 else None
    return (sh[4], sh[5]) if len(sh) >= 6 else None


def profile_radius(profile: tuple[tuple[float, float], ...], lo: float, hi: float) -> float:
    """Largest radius of a tapering trunk (`[[y, r], ...]`, linear between samples, constant beyond) over heights lo..hi."""
    def at(y: float) -> float:
        if y <= profile[0][0]:
            return profile[0][1]
        for (ya, ra), (yb, rb) in zip(profile, profile[1:]):
            if y <= yb:
                return ra + (rb - ra) * (y - ya) / (yb - ya)
        return profile[-1][1]
    return max([at(lo), at(hi), *(r for y, r in profile if lo < y < hi)])


def _object_colliders(objects: list[dict[str, Any]], rails: list[tuple[float, ...]] = ()) -> Colliders:
    solids: list[tuple[float, ...]] = list(rails)
    slows: list[tuple[float, float, float, float]] = []
    for ob in objects:
        col = ob.get("collision")
        for sh in col if isinstance(col, list) else ([col] if col else []):
            x, z = ob["pos"]
            rng = (sh["y0"], sh["y1"]) if "y0" in sh and "y1" in sh else ()
            if sh["shape"] == "circle":
                if sh.get("solid", True):
                    if "profile" in sh and rng:
                        prof = tuple((float(a), float(b)) for a, b in sh["profile"])
                        solids.append((2, x, z, max(r for _, r in prof), *rng, prof))
                    else:
                        solids.append((0, x, z, sh["r"], *rng))
                elif "slow" in sh:
                    slows.append((x, z, sh["r"], sh["slow"]))
                continue
            if not sh.get("solid", True):
                continue
            c, s = math.cos(ob["yaw"]), math.sin(ob["yaw"])
            ox, oz = sh.get("offset", (0, 0))
            solids.append((1, x + ox * c + oz * s, z - ox * s + oz * c, sh["size"][0] / 2, sh["size"][1] / 2, c, s, *rng))
    return Colliders(solids, slows)


def _terrain_colliders(terrain: Terrain) -> Colliders:
    if getattr(terrain, "colliders", None) is None:
        decks = getattr(terrain, "decks", None)
        terrain.colliders = _object_colliders(terrain.objects, decks.rail_boxes() if decks is not None else [])
    return terrain.colliders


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
    instance: bool = False
    boss_spawn: Mapping[str, Any] | None = None
    exits: tuple[Exit, ...] = ()
    waypoints: tuple[Waypoint, ...] = ()
    zone_names: Mapping[str, str] = field(default_factory=dict)
    camps: tuple[Mapping[str, Any], ...] = ()  # hand-placed camps (camps.py `fixed_sites`); empty = generated ones
    terrain: Terrain | None = field(default=None, compare=False, repr=False)
    colliders: Colliders | None = field(default=None, compare=False, repr=False)
    dev: bool = False
    walk: WalkArea | None = field(default=None, compare=False, repr=False)  # world edge (`walk_bounds` or inset rect)

    @property
    def zones(self) -> ZoneMap | None:
        return self.terrain.zones if self.terrain is not None else None

    def spot(self, x: float, z: float) -> Spot | None:
        """Zones at a spot; None where the region has none (instances)."""
        zm = self.zones
        return zm.at(x, z) if zm is not None else None

    def in_safe_zone(self, x: float, z: float) -> bool:
        zm = self.zones
        return zm is not None and zm.safe_at(x, z)

    @classmethod
    def from_data(cls, d: Mapping[str, Any], terrain: Terrain | None = None) -> "Region":
        circles, boxes = [], []
        for ob in d["obstacles"]:
            x, z = ob["pos"]
            if ob["shape"] == "circle":
                circles.append((x, z, ob["radius"]))
            else:
                w, h = ob["size"]
                boxes.append((x - w / 2, z - h / 2, x + w / 2, z + h / 2))
        walk = None
        if terrain is not None:
            (x0, z0), (x1, z1), m = d["bounds"]["min"], d["bounds"]["max"], terrain.rules.edge_margin
            walk = terrain.walk_bounds or WalkArea(rect=(x0 + m, z0 + m, x1 - m, z1 - m))
        return cls(
            id=d["id"],
            min_x=d["bounds"]["min"][0], min_z=d["bounds"]["min"][1],
            max_x=d["bounds"]["max"][0], max_z=d["bounds"]["max"][1],
            spawn=tuple(d["spawn"]), respawn=tuple(d["respawn"]),
            circles=tuple(circles), boxes=tuple(boxes), mob_spawns=tuple(d["mob_spawns"]),
            instance=d.get("instance", False),
            boss_spawn=d.get("boss_spawn"),
            exits=tuple(Exit(e["id"], *e["pos"], e["radius"]) for e in d.get("exits", ())),
            waypoints=tuple(Waypoint(w["id"], *w["pos"], w["radius"]) for w in d.get("waypoints", ())),
            zone_names=d.get("zone_names", {}), camps=tuple(d.get("camps", ())),
            terrain=terrain, colliders=_terrain_colliders(terrain) if terrain is not None else None,
            dev=d.get("dev", False), walk=walk,
        )

    @property
    def decks(self) -> DeckMap | None:
        return getattr(self.terrain, "decks", None) if self.terrain is not None else None

    def y_of(self, e: Any) -> float | None:
        """Floor height under an entity (its deck, its fall, else the terrain); None on a map without decks, where
        colliders with a height range are not consulted."""
        if self.decks is None:
            return None
        return e.fy if (e.deck is not None or e.fall is not None) else self.terrain.height(e.x, e.z)

    def stand(self, x: float, z: float, y: float | None = None) -> tuple[str | None, float]:
        """(deck, floor y) of something placed at (x, z): the terrain unless a height `y` is given."""
        ds = self.decks
        if ds is None or y is None:
            return None, 0.0
        f = ds.floor(x, z, y, self.terrain.height(x, z))
        return (f[1], f[0]) if f is not None and f[1] is not None else (None, 0.0)

    def resolve(self, x: float, z: float, r: float, y: float | None = None) -> tuple[float, float]:
        """Push a circle of radius r out of all obstacles and back inside the bounds. With a floor height `y` only the
        colliders whose height range overlaps the body (y + BODY_LO .. y + BODY_HI) count; without it, ranged ones are skipped."""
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
            if self.colliders is not None:
                for sh in self.colliders.near(x, z):
                    if (yr := yrange(sh)) is not None:
                        if y is None or yr[1] < y + BODY_LO or yr[0] > y + BODY_HI:
                            continue
                        if sh[0] == 2:
                            sh = (0, sh[1], sh[2], profile_radius(sh[6], y + BODY_LO, y + BODY_HI))
                    x, z, hit = _push(sh, x, z, r)
                    moved = moved or hit
            if not moved:
                break
        x, z = min(max(x, self.min_x + r), self.max_x - r), min(max(z, self.min_z + r), self.max_z - r)
        return self.walk.clamp(x, z, r) if self.walk is not None else (x, z)

    def move(self, x: float, z: float, tx: float, tz: float, r: float, swim: bool = True) -> tuple[float, float]:
        """Walk from (x, z) toward (tx, tz): obstacles push out, terrain that is too steep (or deep water for those who
        cannot swim) stops the step; a blocked step slides along the axis that still works. Terrain only (no decks)."""
        rx, rz = self.resolve(tx, tz, r)
        t = self.terrain
        if t is None or t.can_step(x, z, rx, rz, swim):
            return rx, rz
        best, gain = (x, z), 1e-9
        for cx, cz in (self.resolve(tx, z, r), self.resolve(x, tz, r)):
            if (g := math.hypot(cx - x, cz - z)) > gain and t.can_step(x, z, cx, cz, swim):
                best, gain = (cx, cz), g
        return best

    def walk3(self, e: Any, tx: float, tz: float, swim: bool = True, mob: bool = False,
              band: float = 0.0) -> tuple[float, float, str | None, float, bool]:
        """One step of entity `e` toward (tx, tz) on a map with decks, without applying it: (x, z, deck, floor y, fell).
        Terrain to terrain is exactly `move` (`Terrain.can_step`); onto, along and off decks the floor rule decides: a floor
        within STEP_UP above and STEP_DOWN below is walked, a deeper one is a fall (`fell`; mobs never step there), none
        within reach is a wall. Ground mobs never step onto a deck; a deck mob keeps its floor within `band` of `e.home_fy`.
        An airborne entity only meets walls."""
        ds, t = self.decks, self.terrain
        r, x, z = e.radius, e.x, e.z
        if ds is None:
            nx, nz = self.move(x, z, tx, tz, r, swim)
            return nx, nz, None, 0.0, False
        if e.fall is not None:
            nx, nz = self.resolve(tx, tz, r, e.fy)
            return nx, nz, None, e.fy, False
        on_deck = e.deck is not None
        cur = e.fy if on_deck else t.height(x, z)

        def attempt(ax: float, az: float) -> tuple[float, float, str | None, float, bool] | None:
            rx, rz = self.resolve(ax, az, r, cur)
            if not on_deck and not ds.near(rx, rz):
                return (rx, rz, None, 0.0, False) if t.can_step(x, z, rx, rz, swim) else None
            kind, h, sid = ds.step(cur, rx, rz, t.height(rx, rz))
            if not on_deck:
                if sid is None:
                    return (rx, rz, None, 0.0, False) if t.can_step(x, z, rx, rz, swim) else None
                return None if mob or kind != "walk" else (rx, rz, sid, h, False)
            if kind == "block":
                return None
            if kind == "fall":
                return None if mob else (rx, rz, None, cur, True)
            if mob and (e.home_fy is None or abs(h - e.home_fy) > band):
                return None
            return rx, rz, sid, (h if sid is not None else 0.0), False

        res = attempt(tx, tz)
        if res is not None:
            return res
        best, gain = (x, z, e.deck, e.fy, False), 1e-9
        for cx, cz in ((tx, z), (x, tz)):
            alt = attempt(cx, cz)
            if alt is not None and (g := math.hypot(alt[0] - x, alt[1] - z)) > gain:
                best, gain = alt, g
        return best

    def move3(self, e: Any, tx: float, tz: float, swim: bool = True, mob: bool = False, band: float = 0.0) -> bool:
        """`walk3` applied. True when the entity just stepped off an open edge: it now falls from where it stood (plus any
        jump height `e.jy`, which is dropped); the caller marks the state."""
        x, z, deck, fy, fell = self.walk3(e, tx, tz, swim, mob, band)
        e.x, e.z = x, z
        if fell:
            e.fall = [fy + e.jy, 0.0, fy + e.jy]
            e.fy, e.deck, e.jy = fy + e.jy, None, 0.0
        elif e.fall is None:
            e.deck, e.fy = deck, fy
        return fell

    def settle(self, e: Any) -> bool:
        """Re-check the floor after the entity was moved without walking (push, blink): True when it lost its floor."""
        if self.decks is None or e.deck is None or e.fall is not None:
            return False
        return self.move3(e, e.x, e.z, mob=e.kind != "player", band=1e9)

    def speed_mult(self, x: float, z: float) -> float:
        """Movement factor at a spot: bushes and water (D-44, D-40)."""
        k = self.colliders.slow(x, z) if self.colliders is not None else 1.0
        return k * self.terrain.water_mult(x, z) if self.terrain is not None else k

    def swim_at(self, x: float, z: float) -> bool:
        return self.terrain is not None and self.terrain.swimming(x, z)

    def blocked(self, x: float, z: float, r: float, y: float | None = None) -> bool:
        rx, rz = self.resolve(x, z, r, y)
        return abs(rx - x) > 1e-6 or abs(rz - z) > 1e-6


def _push(sh: tuple[float, ...], x: float, z: float, r: float) -> tuple[float, float, bool]:
    """Push a circle of radius r out of one collider shape."""
    if sh[0] == 0:
        dx, dz = x - sh[1], z - sh[2]
        lim = sh[3] + r
        d2 = dx * dx + dz * dz
        if d2 >= lim * lim:
            return x, z, False
        d = math.sqrt(d2)
        nx, nz = (dx / d, dz / d) if d > 1e-9 else (1.0, 0.0)
        return sh[1] + nx * lim, sh[2] + nz * lim, True
    _, cx, cz, hx, hz, c, s = sh[:7]
    dx, dz = x - cx, z - cz
    lx, lz = dx * c - dz * s, dx * s + dz * c
    px, pz = min(max(lx, -hx), hx), min(max(lz, -hz), hz)
    ex, ez = lx - px, lz - pz
    d2 = ex * ex + ez * ez
    if d2 >= r * r:
        return x, z, False
    if d2 > 1e-12:
        d = math.sqrt(d2)
        lx, lz = px + ex / d * r, pz + ez / d * r
    else:
        g, sx, sz = min((lx + hx, -1, 0), (hx - lx, 1, 0), (lz + hz, 0, -1), (hz - lz, 0, 1))
        lx, lz = lx + sx * (g + r), lz + sz * (g + r)
    return cx + lx * c + lz * s, cz - lx * s + lz * c, True
