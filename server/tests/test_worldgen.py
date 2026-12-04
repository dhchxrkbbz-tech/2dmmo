"""Checks on the generated sample map (shared/world/sample). Stdlib only: the server venv has no numpy/Pillow."""
import hashlib
import json
import math
import struct
import subprocess
import sys
import zlib
from collections import deque
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MAP = ROOT / "shared" / "world" / "sample"
WG_PY = ROOT / "tools" / "worldgen" / ".venv" / "Scripts" / "python.exe"

pytestmark = pytest.mark.skipif(not (MAP / "meta.json").exists(), reason="sample map not generated")


def read_png(path):
    """Decode a non-interlaced 8/16-bit PNG -> (width, height, channels, bit_depth, rows of ints)."""
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos, idat, hdr = 8, b"", None
    while pos < len(data):
        n, typ = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        if typ == b"IHDR":
            hdr = struct.unpack(">IIBBBBB", body)
        elif typ == b"IDAT":
            idat += body
        pos += 12 + n
    w, h, depth, ctype, _, _, interlace = hdr
    assert interlace == 0
    ch = {0: 1, 2: 3, 4: 2, 6: 4}[ctype]
    bpp = ch * depth // 8
    stride = w * bpp
    raw = zlib.decompress(idat)
    rows, prev = [], bytearray(stride)
    for y in range(h):
        f = raw[y * (stride + 1)]
        cur = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        if f == 1:
            for i in range(bpp, stride):
                cur[i] = (cur[i] + cur[i - bpp]) & 255
        elif f == 2:
            for i in range(stride):
                cur[i] = (cur[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                a = cur[i - bpp] if i >= bpp else 0
                cur[i] = (cur[i] + (a + prev[i]) // 2) & 255
        elif f == 4:
            for i in range(stride):
                a = cur[i - bpp] if i >= bpp else 0
                c = prev[i - bpp] if i >= bpp else 0
                p = a + prev[i] - c
                pa, pb, pc = abs(p - a), abs(p - prev[i]), abs(p - c)
                pr = a if pa <= pb and pa <= pc else (prev[i] if pb <= pc else c)
                cur[i] = (cur[i] + pr) & 255
        rows.append(cur)
        prev = cur
    if depth == 16:
        rows = [struct.unpack(">%dH" % (w * ch), bytes(r)) for r in rows]
    else:
        rows = [list(r) for r in rows]
    return w, h, ch, depth, rows


@pytest.fixture(scope="module")
def meta():
    return json.loads((MAP / "meta.json").read_text(encoding="utf8"))


@pytest.fixture(scope="module")
def maps(meta):
    _, _, _, _, hr = read_png(MAP / "height.png")
    _, _, _, _, sr = read_png(MAP / "slope.png")
    _, _, _, _, wr = read_png(MAP / "water.png")
    res = meta["resolution_m"]
    span = meta["height_max"] - meta["height_min"]
    return {
        "res": res,
        "h": lambda c, r: meta["height_min"] + hr[r][c] / 65535 * span,
        "slope": lambda c, r: sr[r][c] / 2.0,
        "depth": lambda c, r: wr[r][c] / 65535 * meta["water_depth_max"],
    }


@pytest.fixture(scope="module")
def feats():
    return json.loads((MAP / "features.json").read_text(encoding="utf8"))


@pytest.fixture(scope="module")
def objects():
    return json.loads((MAP / "objects.json").read_text(encoding="utf8"))["objects"]


@pytest.fixture(scope="module")
def water():
    return json.loads((MAP / "water.json").read_text(encoding="utf8"))


def cell(meta, x, z):
    r = meta["resolution_m"]
    return min(int(x / r), meta["width_px"] - 1), min(int(z / r), meta["height_px"] - 1)


def test_meta_consistent(meta):
    r = meta["resolution_m"]
    assert meta["width_px"] == round(meta["size_m"][0] / r)
    assert meta["height_px"] == round(meta["size_m"][1] / r)
    assert meta["height_min"] < meta["height_max"]
    assert 25 <= meta["height_max"] - meta["height_min"] <= 60
    for name, digest in meta["files_sha256"].items():
        assert hashlib.sha256((MAP / name).read_bytes()).hexdigest() == digest, name


def test_png_sizes_and_depths(meta):
    for name, ch, depth in [("height.png", 1, 16), ("water.png", 1, 16), ("slope.png", 1, 8), ("grass.png", 1, 8),
                            ("splat.png", 4, 8), ("splat2.png", 4, 8)]:
        w, h, c, d, _ = read_png(MAP / name)
        k = meta["splat_scale"] if name.startswith("splat") else 1
        assert (w, h, c, d) == (meta["width_px"] * k, meta["height_px"] * k, ch, depth), name


def test_binary_files_match_png(meta):
    n = meta["width_px"] * meta["height_px"]
    for png, raw, fmt in [("height.png", "height.r16", "<H"), ("water.png", "water.r16", "<H"),
                          ("slope.png", "slope.r8", "B"), ("grass.png", "grass.r8", "B")]:
        data = (MAP / raw).read_bytes()
        assert len(data) == n * struct.calcsize(fmt), raw
        _, _, _, _, rows = read_png(MAP / png)
        flat = [v for r in rows for v in r]
        assert list(struct.unpack("<%d%s" % (n, fmt[-1]), data)) == flat, raw
    assert hashlib.sha256((MAP / "height.r16").read_bytes()).hexdigest() == meta["height_sha256"]


def test_object_chunks_index_every_object(meta, objects):
    idx = json.loads((MAP / "objects_chunks.json").read_text(encoding="utf8"))
    assert idx["chunk_m"] == meta["object_chunk_m"]
    seen = [i for v in idx["chunks"].values() for i in v]
    assert sorted(seen) == list(range(len(objects)))
    for key, items in idx["chunks"].items():
        cx, cz = map(int, key.split(","))
        for i in items:
            x, z = objects[i]["pos"]
            assert min(int(x // idx["chunk_m"]), idx["cols"] - 1) == cx
            assert min(int(z // idx["chunk_m"]), idx["rows"] - 1) == cz


def test_height_uses_full_range():
    _, _, _, _, rows = read_png(MAP / "height.png")
    flat = [v for r in rows for v in r]
    assert min(flat) == 0 and max(flat) == 65535


def test_splat_weights_sum_255(meta):
    _, _, _, _, a = read_png(MAP / "splat.png")
    _, _, _, _, b = read_png(MAP / "splat2.png")
    k = meta["splat_scale"]
    for r in range(0, meta["height_px"] * k, 37):
        for c in range(0, meta["width_px"] * k, 41):
            assert sum(a[r][c * 4:c * 4 + 4]) + b[r][c * 4] + b[r][c * 4 + 1] == 255


def test_road_grade(feats, maps, meta):
    for road in feats["roads"]:
        s = road["samples"]
        step = road["step_m"]
        exempt = set()
        for sp in road["spans"]:
            exempt.update(range(sp["i0"] - 3, sp["i1"] + 4))
        k = max(2, int(round(2.0 / step)))
        assert max(abs(s[i + 1][2] - s[i][2]) for i in range(len(s) - 1)) / step <= road["max_grade"] + 1e-6
        for i in range(0, len(s) - k, 1):
            if i in exempt or i + k in exempt:
                continue
            ya = maps["h"](*cell(meta, s[i][0], s[i][1]))
            yb = maps["h"](*cell(meta, s[i + k][0], s[i + k][1]))
            ds = math.hypot(s[i + k][0] - s[i][0], s[i + k][1] - s[i][1])
            assert abs(yb - ya) / ds <= road["max_grade"] * 1.3 + 0.03, (road["id"], i)


def _rect_inside(p, pad, margin=0.0):
    yaw = math.radians(pad.get("yaw_deg", 0.0))
    dx, dz = p[0] - pad["center"][0], p[1] - pad["center"][1]
    u = dx * math.cos(yaw) - dz * math.sin(yaw)
    v = dx * math.sin(yaw) + dz * math.cos(yaw)
    return abs(u) < pad["size"][0] / 2 + margin and abs(v) < pad["size"][1] / 2 + margin


def test_no_procedural_object_in_water_roads_pads(objects, feats, maps, meta):
    proc = [o for o in objects if o["src"] == "proc"]
    assert len(proc) > 300
    road_pts = [(r["width"] / 2, [(x, z) for x, z, _ in r["samples"]]) for r in feats["roads"]]
    for o in proc:
        x, z = o["pos"]
        assert maps["depth"](*cell(meta, x, z)) == 0, o
        assert not any(_rect_inside(o["pos"], pad) for pad in feats["pads"]), o
        for hw, pts in road_pts:
            assert min(math.hypot(x - px, z - pz) for px, pz in pts) > hw, o
        assert maps["slope"](*cell(meta, x, z)) <= 40 or o["id"].startswith("rock_"), o


def test_object_format(objects):
    for o in objects:
        assert {"id", "kind", "pos", "y", "yaw", "scale", "collision", "src"} <= set(o)
        assert o["kind"] in ("tree", "rock", "bush", "decor", "building")
    assert any(o["kind"] == "tree" and o["collision"]["shape"] == "circle" for o in objects)


def _flood(meta, maps, start, blocked=lambda c, r: False, extra_walk=lambda c, r: False):
    W, H = meta["width_px"], meta["height_px"]
    seen = {start}
    q = deque([start])
    while q:
        c, r = q.popleft()
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (c + dc, r + dr)
            if n in seen or not (0 <= n[0] < W and 0 <= n[1] < H):
                continue
            ok = extra_walk(*n) or (maps["slope"](*n) <= 40 and maps["depth"](*n) <= 1.0)
            if ok and not blocked(*n):
                seen.add(n)
                q.append(n)
    return seen


def _deck(meta, water):
    b = water["bridges"][0]
    hl, hw = 4.93 * b["scale"][0] / 2, 2.5 * b["scale"][2] / 2
    ax, az = math.cos(b["yaw"]), -math.sin(b["yaw"])

    def inside(c, r):
        x, z = (c + 0.5) * meta["resolution_m"], (r + 0.5) * meta["resolution_m"]
        dx, dz = x - b["pos"][0], z - b["pos"][1]
        return abs(dx * ax + dz * az) <= hl and abs(-dx * az + dz * ax) <= hw
    return inside, b


def test_walkable_spawn_to_gate_bridge_hilltop(feats, maps, meta, water):
    pois = {p["id"]: p for p in feats["pois"]}
    deck, b = _deck(meta, water)
    seen = _flood(meta, maps, cell(meta, *pois["player_spawn"]["pos"]), extra_walk=deck)
    assert cell(meta, *pois["gate"]["pos"]) in seen
    assert cell(meta, *b["pos"]) in seen
    assert cell(meta, *pois["hilltop"]["pos"]) in seen


def test_hilltop_reachable_by_ford_without_bridge(feats, maps, meta, water):
    pois = {p["id"]: p for p in feats["pois"]}
    deck, _ = _deck(meta, water)
    seen = _flood(meta, maps, cell(meta, *pois["player_spawn"]["pos"]), blocked=deck)
    assert cell(meta, *pois["hilltop"]["pos"]) in seen


def test_deep_river_blocks_without_ford_or_bridge(feats, maps, meta, water):
    pois = {p["id"]: p for p in feats["pois"]}
    deck, _ = _deck(meta, water)
    ford = water["fords"][0]
    fx, fz = ford["pos"]
    half = ford["length"] / 2 + 3

    def blocked(c, r):
        x, z = (c + 0.5) * meta["resolution_m"], (r + 0.5) * meta["resolution_m"]
        return deck(c, r) or math.hypot(x - fx, z - fz) < half

    seen = _flood(meta, maps, cell(meta, *pois["player_spawn"]["pos"]), blocked=blocked)
    assert cell(meta, *pois["hilltop"]["pos"]) not in seen


def test_cliffs_on_steep_side(maps, meta):
    cx, cz = 150.0, 45.0
    steep = [(c, r) for r in range(0, meta["height_px"], 2) for c in range(0, meta["width_px"], 2)
             if maps["slope"](c, r) > 40 and math.hypot((c + .5) * .5 - cx, (r + .5) * .5 - cz) < 95]
    assert len(steep) > 800
    ne = sum(1 for c, r in steep if ((c + .5) * .5 - cx) - ((r + .5) * .5 - cz) > 0)
    assert ne / len(steep) > 0.6


def test_deterministic_regeneration(meta, tmp_path):
    if not WG_PY.exists():
        pytest.skip("tools/worldgen/.venv not created")
    out = tmp_path / "regen"
    subprocess.run([str(WG_PY), str(ROOT / "tools" / "worldgen" / "build.py"), "sample", "--out", str(out),
                    "--no-preview"], check=True, capture_output=True, timeout=120)
    again = json.loads((out / "meta.json").read_text(encoding="utf8"))
    assert again["height_sha256"] == meta["height_sha256"]
    assert again["files_sha256"]["objects.json"] == meta["files_sha256"]["objects.json"]
    for name in ("splat.png", "splat2.png"):
        assert again["files_sha256"][name] == meta["files_sha256"][name], name


def _near(p, pts, r):
    return any(math.hypot(p[0] - x, p[1] - z) <= r for x, z, *_ in pts)


def test_road_network_connected_and_ends_are_pois(feats):
    roads = {r["id"]: r for r in feats["roads"]}
    pois = feats["pois"]

    def at_poi(p):
        return any(math.hypot(p[0] - q["pos"][0], p[1] - q["pos"][1]) <= q["radius"] + 3 for q in pois)

    parent = {k: k for k in roads}

    def find(k):
        while parent[k] != k:
            k = parent[k]
        return k

    for rid, r in roads.items():
        for end in (r["samples"][0], r["samples"][-1]):
            joined = [o for o, ro in roads.items() if o != rid and _near(end, ro["samples"], 3.0)]
            assert at_poi(end) or joined, f"dead end of {rid} at {end[:2]}"
            for o in joined:
                parent[find(rid)] = find(o)
    assert len({find(k) for k in roads}) == 1
    main = roads["main_road"]["samples"]
    for pid in ("gate", "bridge", "hilltop", "plaza"):
        poi = next(p for p in pois if p["id"] == pid)
        assert _near(poi["pos"], main, 4.0), pid
    ford = next(p for p in pois if p["id"] == "ford")
    assert _near(ford["pos"], roads["ford_path"]["samples"], 3.0)
    spawn = next(p for p in pois if p["id"] == "player_spawn")
    assert _near(spawn["pos"], main, 15.0)


def test_serpentine_cut_banks_not_steeper_than_35(maps, meta, feats):
    main = feats["roads"][0]["samples"][::8]
    bad = total = 0
    for r in range(0, meta["height_px"], 2):
        for c in range(0, meta["width_px"], 2):
            x, z = (c + .5) * .5, (r + .5) * .5
            if x - 150 - (z - 45) >= 0 or z > 100 or not _near((x, z), main, 8.0):
                continue
            total += 1
            bad += maps["slope"](c, r) > 40
    assert total > 500 and bad / total < 0.03


def test_city_wall_encloses_pad(objects, feats):
    walls = [o for o in objects if o["id"] == "city_wall"]
    north = [o for o in walls if abs(o["pos"][1] - 150) < 1]
    west = [o for o in walls if abs(o["pos"][0] - 22) < 1 and o["pos"][1] > 151]
    east = [o for o in walls if abs(o["pos"][0] - 102) < 1 and o["pos"][1] > 151]
    assert len(north) >= 12 and len(west) >= 4 and len(east) >= 4
    assert max(o["pos"][1] for o in west) >= 168
    gate = next(o for o in objects if o["id"] == "city_gate")
    main = feats["roads"][0]["samples"]
    assert _near(gate["pos"], main, 1.5)
    assert not any(abs(o["pos"][0] - gate["pos"][0]) < 10 for o in north)


def test_dense_forest_northwest(objects):
    trees = [o for o in objects if o["kind"] == "tree" and o["pos"][0] < 100 and o["pos"][1] < 55]
    assert len(trees) >= 80
