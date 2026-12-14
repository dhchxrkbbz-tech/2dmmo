"""Writes the synthetic multi-level test map "decktest" (flat ground at y = 0, 220 x 220 m) for the client and a temporary server.

python client/tests/deck_world.py <out>   ->   <out>/world/decktest/*, <out>/regions/decktest.json

The surfaces and colliders are client/tests/fixtures/deckworld/{decks,objects}.json (moved by SHIFT on the map: a platform at 6 m with a ramp, a bridge
under it, a bend, a spiral, a log, a house with a 1.4 m door, a tapered trunk). Nothing is written into shared/.
"""
import json
import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures" / "deckworld"
N = 110  # 2 m per pixel
SIZE = 220.0
SHIFT = 60.0  # the server wants bounds inside (0, 0)..size: the fixture (which starts at x = -12) moves this far east and south


def png(path: Path, w: int, h: int, rgba: tuple[int, int, int, int]) -> None:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    rows = b"".join(b"\x00" + bytes(rgba) * w for _ in range(h))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def shifted(node: object) -> object:
    """The fixture with every x and z moved by SHIFT (points are [x, y, z], positions [x, z])."""
    if isinstance(node, dict):
        return {k: (shifted_pts(v) if k in ("pts", "pos") else shifted(v)) for k, v in node.items()}
    if isinstance(node, list):
        return [shifted(v) for v in node]
    return node


def shifted_pts(v: object) -> object:
    if isinstance(v, list) and v and isinstance(v[0], (int, float)):
        return [v[0] + SHIFT, v[1], v[2] + SHIFT] if len(v) == 3 else [v[0] + SHIFT, v[1] + SHIFT]
    return [shifted_pts(p) for p in v]


def write(out: Path) -> None:
    world = out / "world" / "decktest"
    world.mkdir(parents=True, exist_ok=True)
    (out / "regions").mkdir(parents=True, exist_ok=True)
    meta = {"format_version": 1, "map": "decktest", "size_m": [SIZE, SIZE], "resolution_m": SIZE / N, "width_px": N, "height_px": N,
            "origin_m": [0.0, 0.0], "splat_scale": 1, "splat_width_px": 16, "splat_height_px": 16, "height_min": 0.0,
            "height_max": 1.0, "water_depth_max": 1.0, "water_levels": [], "biomes": []}
    (world / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    (world / "height.r16").write_bytes(bytes(2 * N * N))
    (world / "water.r16").write_bytes(bytes(2 * N * N))
    (world / "slope.r8").write_bytes(bytes(N * N))
    png(world / "splat.png", 16, 16, (255, 0, 0, 0))
    png(world / "splat2.png", 16, 16, (0, 0, 0, 255))
    objects = shifted(json.loads((FIXTURE / "objects.json").read_text(encoding="utf-8")))["objects"]
    (world / "objects.json").write_text(json.dumps({"version": 1, "count": len(objects), "objects": objects}), encoding="utf-8")
    (world / "objects_chunks.json").write_text(json.dumps({"chunk_m": 64, "cols": 4, "rows": 4, "chunks": {}}), encoding="utf-8")
    (world / "features.json").write_text(json.dumps({"version": 1, "zones": [], "pois": []}), encoding="utf-8")
    (world / "water.json").write_text(json.dumps({"rivers": [], "lakes": [], "fords": [], "bridges": []}), encoding="utf-8")
    decks = shifted(json.loads((FIXTURE / "decks.json").read_text(encoding="utf-8")))
    (world / "decks.json").write_text(json.dumps(decks), encoding="utf-8")
    region = {"id": "decktest", "terrain": "decktest", "dev": True, "bounds": {"min": [0, 0], "max": [220, 220]},
              "spawn": [SHIFT - 20, SHIFT + 15], "respawn": [SHIFT - 20, SHIFT + 15], "obstacles": [], "mob_spawns": []}
    (out / "regions" / "decktest.json").write_text(json.dumps(region, indent=1), encoding="utf-8")


if __name__ == "__main__":
    write(Path(sys.argv[1]))
