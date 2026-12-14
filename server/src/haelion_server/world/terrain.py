"""Terrain of a generated map (shared/world/<map>/): height, water depth and slope rasters plus object collision.

Read straight from the generator output with the standard library only: the raw `*.r16` / `*.r8` companions
(typed arrays, one byte copy each) and, when those are missing, the PNGs (zlib + struct). The formats are described in
shared/world/README.md. The server needs the terrain for rules (slope, water), never to send positions: the client
computes Y from the same heightmap.
"""
import gc
import hashlib
import json
import math
import struct
import sys
import zlib
from array import array
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .decks import DeckError, DeckMap
from .zones import ZoneMap


BRIDGE_LENGTH_M, BRIDGE_WIDTH_M = 4.93, 2.5  # the unscaled bridge_stone model (shared/world/README.md)
SAFE_CELL_M = 16.0  # WalkArea.clamp skips the polygon test for points deeper inside than their cell's half-diagonal plus r


# objects without a collision shape (flowers, ferns, mushrooms) are visual only and not kept; of the rest only what rules need
SERVER_OBJECT_KEYS = ("id", "kind", "pos", "yaw", "collision", "bridge", "ford")


class TerrainError(Exception):
    pass


@dataclass(frozen=True)
class TerrainRules:
    max_slope_deg: float
    shore_depth: float  # water shallower than this does not slow
    wade_depth: float  # up to here the wading factor is flat
    swim_depth: float  # deeper than this a player swims
    wade_mult: float
    swim_mult: float
    edge_margin: float = 0.0  # without `walk_bounds` in features.json the walkable area is the region rect inset by this


def decode_png(data: bytes) -> tuple[int, int, int, array]:
    """Grayscale PNG (8 or 16 bit, no interlace) -> (width, height, bit depth, row-major samples)."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise TerrainError("not a PNG file")
    pos, idat, head = 8, [], None
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            head = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat.append(body)
        pos += 12 + n
    if head is None:
        raise TerrainError("PNG without IHDR")
    w, h, depth, ctype, _, _, interlace = head
    if ctype != 0 or depth not in (8, 16) or interlace != 0:
        raise TerrainError("only non-interlaced 8/16-bit grayscale PNG is supported")
    bpp = depth // 8
    stride = w * bpp
    raw = zlib.decompress(b"".join(idat))
    if len(raw) != h * (stride + 1):
        raise TerrainError("PNG data has the wrong size")
    out = bytearray(h * stride)
    prev = bytearray(stride)
    for row in range(h):
        base = row * (stride + 1)
        ft = raw[base]
        cur = bytearray(raw[base + 1:base + 1 + stride])
        if ft == 1:
            for i in range(bpp, stride):
                cur[i] = (cur[i] + cur[i - bpp]) & 255
        elif ft == 2:
            cur = bytearray((a + b) & 255 for a, b in zip(cur, prev))
        elif ft == 3:
            for i in range(stride):
                left = cur[i - bpp] if i >= bpp else 0
                cur[i] = (cur[i] + ((left + prev[i]) >> 1)) & 255
        elif ft == 4:
            for i in range(stride):
                a = cur[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                cur[i] = (cur[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        elif ft != 0:
            raise TerrainError(f"unknown PNG filter {ft}")
        out[row * stride:(row + 1) * stride] = cur
        prev = cur
    if depth == 8:
        return w, h, 8, array("B", bytes(out))
    samples = array("H", bytes(out))
    if struct.pack("=H", 1) == b"\x01\x00":  # little-endian host: PNG samples are big-endian
        samples.byteswap()
    return w, h, 16, samples


def _finite(v: Any) -> bool:
    return not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)


class WalkArea:
    """Where bodies may stand: a polygon, a circle or a rect. `clamp` moves a circle of radius r back inside."""

    def __init__(self, poly: list[tuple[float, float]] | None = None, circle: tuple[float, float, float] | None = None,
                 rect: tuple[float, float, float, float] | None = None) -> None:
        self.poly, self.circle, self.rect = poly, circle, rect
        self._cells: dict[tuple[int, int], float] = {}
        if poly is not None:
            area = sum(ax * bz - bx * az for (ax, az), (bx, bz) in zip(poly, poly[1:] + poly[:1]))
            self._ccw = area > 0

    def contains(self, x: float, z: float) -> bool:
        return self.clamp(x, z, 0.0) == (x, z)

    def clamp(self, x: float, z: float, r: float) -> tuple[float, float]:
        if self.rect is not None:
            x0, z0, x1, z1 = self.rect
            return min(max(x, x0 + r), x1 - r), min(max(z, z0 + r), z1 - r)
        if self.circle is not None:
            cx, cz, rad = self.circle
            d, lim = math.hypot(x - cx, z - cz), max(rad - r, 0.0)
            return (x, z) if d <= lim else (cx + (x - cx) / d * lim, cz + (z - cz) / d * lim)
        if self._clearance(x, z) > r + SAFE_CELL_M * 0.7072:  # well inside: nothing to push (the common case, 120 edges saved)
            return x, z
        for _ in range(4):
            x, z, moved = self._poly_push(x, z, r)
            if not moved:
                break
        return x, z

    def _clearance(self, x: float, z: float) -> float:
        """Distance from the centre of the SAFE_CELL_M cell around (x, z) to the polygon edge when that centre is inside,
        else -1; computed once per cell. Any point of the cell is at least this minus the cell's half-diagonal from the edge."""
        key = (math.floor(x / SAFE_CELL_M), math.floor(z / SAFE_CELL_M))
        c = self._cells.get(key)
        if c is None:
            cx, cz = (key[0] + 0.5) * SAFE_CELL_M, (key[1] + 0.5) * SAFE_CELL_M
            inside, best = False, math.inf
            for (ax, az), (bx, bz) in zip(self.poly, self.poly[1:] + self.poly[:1]):
                if (az > cz) != (bz > cz) and cx < ax + (cz - az) * (bx - ax) / (bz - az):
                    inside = not inside
                ex, ez = bx - ax, bz - az
                L2 = ex * ex + ez * ez
                t = min(max(((cx - ax) * ex + (cz - az) * ez) / L2, 0.0), 1.0) if L2 > 0 else 0.0
                best = min(best, (cx - ax - ex * t) ** 2 + (cz - az - ez * t) ** 2)
            c = self._cells[key] = math.sqrt(best) if inside else -1.0
        return c

    def _poly_push(self, x: float, z: float, r: float) -> tuple[float, float, bool]:
        poly, inside = self.poly, False
        best = (math.inf, 0.0, 0.0, 0.0, 0.0)
        for (ax, az), (bx, bz) in zip(poly, poly[1:] + poly[:1]):
            if (az > z) != (bz > z) and x < ax + (z - az) * (bx - ax) / (bz - az):
                inside = not inside
            ex, ez = bx - ax, bz - az
            L2 = ex * ex + ez * ez
            t = min(max(((x - ax) * ex + (z - az) * ez) / L2, 0.0), 1.0) if L2 > 0 else 0.0
            qx, qz = ax + ex * t, az + ez * t
            d2 = (x - qx) ** 2 + (z - qz) ** 2
            if d2 < best[0]:
                L = math.sqrt(L2) or 1.0
                nx, nz = (-ez / L, ex / L) if self._ccw else (ez / L, -ex / L)  # inward normal of the edge
                best = (d2, qx, qz, nx, nz)
        d2, qx, qz, nx, nz = best
        d = math.sqrt(d2)
        if inside and d >= r:
            return x, z, False
        if d > 1e-9:
            nx, nz = ((qx - x) / d, (qz - z) / d) if not inside else ((x - qx) / d, (z - qz) / d)
        return qx + nx * (r + 1e-6), qz + nz * (r + 1e-6), True


def _walk_bounds(wb: Any) -> WalkArea | None:
    """`walk_bounds` of features.json: a polygon [[x, z], ...] or {"circle": [cx, cz, r]}; None when absent."""
    if wb is None:
        return None
    if isinstance(wb, dict) and isinstance(c := wb.get("circle"), list) and len(c) == 3 and all(map(_finite, c)) \
            and c[2] > 0:
        return WalkArea(circle=(float(c[0]), float(c[1]), float(c[2])))
    if isinstance(wb, list) and len(wb) >= 3 and all(isinstance(p, list) and len(p) == 2 and all(map(_finite, p))
                                                     for p in wb):
        return WalkArea(poly=[(float(p[0]), float(p[1])) for p in wb])
    raise TerrainError("features.json: walk_bounds must be [[x, z], ...] (3+ points) or {\"circle\": [cx, cz, r]}")


def _deck(b: dict[str, Any]) -> tuple[float, float, float, float, float, float]:
    """Deck rectangle of a bridge: the a-b abutment segment and `width` when the generator gave them, else the scaled model."""
    if "a" in b and "b" in b and "width" in b:
        (ax, az), (bx, bz) = b["a"], b["b"]
        length = math.hypot(bx - ax, bz - az)
        if length > 1e-9:
            return ((ax + bx) / 2, (az + bz) / 2, length / 2, b["width"] / 2, (bx - ax) / length, -(bz - az) / length)  # (cos, sin) of the yaw convention
    return (b["pos"][0], b["pos"][1], b["scale"][0] * BRIDGE_LENGTH_M / 2, b["scale"][2] * BRIDGE_WIDTH_M / 2,
            math.cos(b["yaw"]), math.sin(b["yaw"]))


def _read_raw(path: Path, typecode: str, count: int, sha: str | None) -> array:
    """Little-endian raw raster -> typed array (one byte copy), checked against the sha256 in meta.json."""
    data = path.read_bytes()
    size = array(typecode).itemsize
    if len(data) != count * size:
        raise TerrainError(f"{path.name} has {len(data)} bytes, expected {count * size}")
    if sha is not None and hashlib.sha256(data).hexdigest() != sha:
        raise TerrainError(f"{path.name} does not match the sha256 in meta.json")
    out = array(typecode)
    out.frombytes(data)
    if size > 1 and sys.byteorder == "big":
        out.byteswap()
    return out


class Terrain:
    def __init__(self, meta: dict[str, Any], height: array, water: array, slope: array, objects: list[dict[str, Any]],
                 bridges: list[dict[str, Any]], rules: TerrainRules, zones: ZoneMap | None = None,
                 pois: list[dict[str, Any]] | None = None, walk_bounds: Any = None) -> None:
        self.res = float(meta["resolution_m"])
        self.w, self.h = int(meta["width_px"]), int(meta["height_px"])
        self.h_min, self.h_span = float(meta["height_min"]), float(meta["height_max"]) - float(meta["height_min"])
        self.w_max = float(meta["water_depth_max"])
        self._height, self._water, self._slope = height, water, slope
        self.objects = objects
        self.decks: Any = None  # decks.DeckMap of the optional decks.json (multi-level surfaces, S-060)
        self.colliders: Any = None  # spatial hash of `objects`, built once by the first Region that uses this terrain
        self.rules = rules
        self.zones = zones
        self.pois = pois or []
        self.walk_bounds = _walk_bounds(walk_bounds)
        self.roads: list[dict[str, Any]] = []  # features.json roads: {"width", "samples": [[x, z, y], ...]}
        self.biome: array | None = None  # 8-bit index into `biomes`, same raster layout as the height map
        self.biomes: tuple[str, ...] = ()
        # (cx, cz, half length, half width, cos, sin): above these decks the river runs underneath, not around the walker
        self._decks = [_deck(b) for b in bridges]

    @classmethod
    def load(cls, folder: Path, rules: TerrainRules) -> "Terrain":
        gc_was_on = gc.isenabled()
        gc.disable()  # tens of thousands of fresh dicts would trigger repeated full collections of the whole heap
        try:
            return cls._load(folder, rules)
        finally:
            if gc_was_on:
                gc.enable()

    @classmethod
    def _load(cls, folder: Path, rules: TerrainRules) -> "Terrain":
        try:
            meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
            objects = [{k: o[k] for k in SERVER_OBJECT_KEYS if k in o}
                       for o in json.loads((folder / "objects.json").read_bytes())["objects"] if o.get("collision")]
            bridges = json.loads((folder / "water.json").read_text(encoding="utf-8")).get("bridges", [])
            features = json.loads((folder / "features.json").read_bytes())
            n = int(meta["width_px"]) * int(meta["height_px"])
            hashes = meta.get("files_sha256", {})
            rasters = {}
            for name, code, ext, depth in (("height", "H", "r16", 16), ("water", "H", "r16", 16), ("slope", "B", "r8", 8)):
                raw = folder / f"{name}.{ext}"
                if raw.is_file():
                    rasters[name] = (0, 0, 0, _read_raw(raw, code, n, hashes.get(raw.name)))
                    continue
                png = folder / f"{name}.png"
                w, h, d, samples = decode_png(png.read_bytes())
                if (w, h, d) != (meta["width_px"], meta["height_px"], depth):
                    raise TerrainError(f"{folder}: {name}.png does not match meta.json")
                rasters[name] = (w, h, d, samples)
        except (OSError, ValueError, KeyError, zlib.error, struct.error) as e:
            raise TerrainError(f"{folder}: {e}") from None
        t = cls(meta, rasters["height"][3], rasters["water"][3], rasters["slope"][3], objects, bridges, rules,
                ZoneMap(features.get("zones", [])), features.get("pois", []), features.get("walk_bounds"))
        t.roads = features.get("roads", [])
        if (folder / "decks.json").is_file():
            try:
                t.decks = DeckMap.load(folder / "decks.json")
            except DeckError as e:
                raise TerrainError(f"{folder}: {e}") from None
        biome = folder / "biome.png"
        if biome.is_file() and meta.get("biomes"):
            w, h, d, samples = decode_png(biome.read_bytes())
            if (w, h, d) == (t.w, t.h, 8):
                t.biome, t.biomes = samples, tuple(meta["biomes"])
        return t

    def biome_at(self, x: float, z: float) -> str | None:
        if self.biome is None:
            return None
        i = min(max(int(x / self.res), 0), self.w - 1)
        j = min(max(int(z / self.res), 0), self.h - 1)
        return self.biomes[self.biome[j * self.w + i]]

    def _bilinear(self, arr: array, x: float, z: float) -> float:
        u = min(max(x / self.res - 0.5, 0.0), self.w - 1.0)
        v = min(max(z / self.res - 0.5, 0.0), self.h - 1.0)
        i, j = min(int(u), self.w - 2), min(int(v), self.h - 2)
        fu, fv = u - i, v - j
        k = j * self.w + i
        top = arr[k] * (1 - fu) + arr[k + 1] * fu
        bot = arr[k + self.w] * (1 - fu) + arr[k + self.w + 1] * fu
        return top * (1 - fv) + bot * fv

    def height(self, x: float, z: float) -> float:
        return self.h_min + self._bilinear(self._height, x, z) / 65535 * self.h_span

    def depth(self, x: float, z: float) -> float:
        """Water depth in metres (0 = dry, and on a bridge deck)."""
        for cx, cz, hl, hw, c, s in self._decks:
            dx, dz = x - cx, z - cz
            if abs(dx * c - dz * s) <= hl and abs(dx * s + dz * c) <= hw:
                return 0.0
        return self._bilinear(self._water, x, z) / 65535 * self.w_max

    def slope_deg(self, x: float, z: float) -> float:
        i = min(max(int(x / self.res), 0), self.w - 1)
        j = min(max(int(z / self.res), 0), self.h - 1)
        return self._slope[j * self.w + i] / 2

    def swimming(self, x: float, z: float) -> bool:
        return self.depth(x, z) > self.rules.swim_depth

    def water_mult(self, x: float, z: float) -> float:
        """Speed factor of the water at (x, z): flat wading factor up to wade_depth, easing to the swimming factor."""
        r, d = self.rules, self.depth(x, z)
        if d < r.shore_depth:
            return 1.0
        if d <= r.wade_depth:
            return r.wade_mult
        if d >= r.swim_depth:
            return r.swim_mult
        return r.wade_mult + (r.swim_mult - r.wade_mult) * (d - r.wade_depth) / (r.swim_depth - r.wade_depth)

    def can_step(self, x0: float, z0: float, x1: float, z1: float, swim: bool) -> bool:
        """Is the step walkable? Onto steep ground (slope raster at the target), too steep along the step, or (for walkers
        that cannot swim) into deep water, is not. Someone already standing on steep ground may only leave it: step
        downhill or onto less steep ground, so a push or knockback never traps them."""
        dist = math.hypot(x1 - x0, z1 - z0)
        if dist < 1e-9:
            return True
        mx = self.rules.max_slope_deg
        dh = self.height(x1, z1) - self.height(x0, z0)
        s0, s1 = self.slope_deg(x0, z0), self.slope_deg(x1, z1)
        if s0 > mx:
            if dh >= 0 and s1 >= s0:
                return False
        elif s1 > mx or math.degrees(math.atan2(abs(dh), dist)) > mx:
            return False
        return swim or not self.swimming(x1, z1) or self.depth(x1, z1) <= self.depth(x0, z0)
