"""Terrain of a generated map (shared/world/<map>/): height, water depth and slope rasters plus object collision.

Read straight from the generator output with the standard library only (zlib + struct); the formats are described in
shared/world/README.md. The server needs the terrain for rules (slope, water), never to send positions: the client
computes Y from the same heightmap.
"""
import json
import math
import struct
import zlib
from array import array
from dataclasses import dataclass
from pathlib import Path
from typing import Any


BRIDGE_LENGTH_M, BRIDGE_WIDTH_M = 4.93, 2.5  # the unscaled bridge_stone model (shared/world/README.md)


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


class Terrain:
    def __init__(self, meta: dict[str, Any], height: array, water: array, slope: array, objects: list[dict[str, Any]],
                 bridges: list[dict[str, Any]], rules: TerrainRules) -> None:
        self.res = float(meta["resolution_m"])
        self.w, self.h = int(meta["width_px"]), int(meta["height_px"])
        self.h_min, self.h_span = float(meta["height_min"]), float(meta["height_max"]) - float(meta["height_min"])
        self.w_max = float(meta["water_depth_max"])
        self._height, self._water, self._slope = height, water, slope
        self.objects = objects
        self.rules = rules
        # (cx, cz, half length, half width, cos, sin): above these decks the river runs underneath, not around the walker
        self._decks = [(b["pos"][0], b["pos"][1], b["scale"][0] * BRIDGE_LENGTH_M / 2, b["scale"][2] * BRIDGE_WIDTH_M / 2,
                        math.cos(b["yaw"]), math.sin(b["yaw"])) for b in bridges]

    @classmethod
    def load(cls, folder: Path, rules: TerrainRules) -> "Terrain":
        try:
            meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
            objects = json.loads((folder / "objects.json").read_text(encoding="utf-8"))["objects"]
            bridges = json.loads((folder / "water.json").read_text(encoding="utf-8")).get("bridges", [])
            rasters = {n: decode_png((folder / f"{n}.png").read_bytes()) for n in ("height", "water", "slope")}
        except (OSError, ValueError, KeyError, zlib.error, struct.error) as e:
            raise TerrainError(f"{folder}: {e}") from None
        for n, depth in (("height", 16), ("water", 16), ("slope", 8)):
            w, h, d, _ = rasters[n]
            if (w, h, d) != (meta["width_px"], meta["height_px"], depth):
                raise TerrainError(f"{folder}: {n}.png does not match meta.json")
        return cls(meta, rasters["height"][3], rasters["water"][3], rasters["slope"][3], objects, bridges, rules)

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
        """Is the step walkable? Too steep along the step, or (for walkers that cannot swim) into deep water, is not.
        Someone already standing on a steep slope may always walk downhill, so a push or knockback never traps them."""
        dist = math.hypot(x1 - x0, z1 - z0)
        if dist < 1e-9:
            return True
        dh = self.height(x1, z1) - self.height(x0, z0)
        if math.degrees(math.atan2(abs(dh), dist)) > self.rules.max_slope_deg \
                and not (dh <= 0 and self.slope_deg(x0, z0) > self.rules.max_slope_deg):
            return False
        return swim or not self.swimming(x1, z1) or self.depth(x1, z1) <= self.depth(x0, z0)
