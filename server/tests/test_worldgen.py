"""Checks on the generated sample map (shared/world/sample). Stdlib only: the server venv has no numpy/Pillow."""
import hashlib
import json
import math
import os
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

HAE = Path(os.environ.get("HAELION_DIR", ROOT / "shared" / "world" / "haelion"))
PROPS_DIR = ROOT / "client" / "assets" / "generated" / "props"

pytestmark = pytest.mark.skipif(not (MAP / "meta.json").exists(), reason="sample map not generated")
haelion = pytest.mark.skipif(not (HAE / "meta.json").exists(), reason="haelion map not generated")


def read_png(path, max_rows=None):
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
    for y in range(h if max_rows is None else min(h, max_rows)):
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
        for i in range(len(s) - 1):   # kit bridge ramps are model geometry (rise over ramp_m), spans are exempt
            if i not in exempt:
                assert abs(s[i + 1][2] - s[i][2]) / step <= road["max_grade"] + 1e-6, (road["id"], i)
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
    assert max(o["pos"][1] for o in west) >= 166
    gate = next(o for o in objects if o["id"] == "city_gate")
    main = feats["roads"][0]["samples"]
    assert _near(gate["pos"], main, 1.5)
    assert not any(abs(o["pos"][0] - gate["pos"][0]) < 10 for o in north)


def test_dense_forest_northwest(objects):
    trees = [o for o in objects if o["kind"] == "tree" and o["pos"][0] < 100 and o["pos"][1] < 55]
    assert len(trees) >= 80


# ------------------------------------------------------------------ haelion (W-007a, 1536 x 1536 m)
@pytest.fixture(scope="module")
def hmeta():
    return json.loads((HAE / "meta.json").read_text(encoding="utf8"))


@pytest.fixture(scope="module")
def hfeats():
    return json.loads((HAE / "features.json").read_text(encoding="utf8"))


@pytest.fixture(scope="module")
def hobjs():
    return json.loads((HAE / "objects.json").read_text(encoding="utf8"))["objects"]


@pytest.fixture(scope="module")
def hgrid(hmeta):
    from array import array
    n = hmeta["width_px"] * hmeta["height_px"]
    h, w = array("H"), array("H")
    h.frombytes((HAE / "height.r16").read_bytes())
    w.frombytes((HAE / "water.r16").read_bytes())
    sl = (HAE / "slope.r8").read_bytes()
    assert len(h) == len(w) == len(sl) == n
    return {"W": hmeta["width_px"], "H": hmeta["height_px"], "res": hmeta["resolution_m"], "h": h, "w": w, "slope": sl,
            "dmax": hmeta["water_depth_max"]}


def _cellh(g, x, z):
    return min(int(x / g["res"]), g["W"] - 1), min(int(z / g["res"]), g["H"] - 1)


def _idx(g, p):
    c, r = _cellh(g, *p)
    return r * g["W"] + c


def _depth(g, i):
    return g["w"][i] / 65535 * g["dmax"]


def _bridge_deck_cells(g, objs):
    cells = set()
    for o in objs:
        if "bridge" not in o:
            continue
        sx, _, sz = o["scale"]
        ml = 4.93 if o["id"] == "bridge_stone" else 4.6
        hl, hw = ml * sx / 2, 2.5 * sz / 2
        ax, az = math.cos(o["yaw"]), -math.sin(o["yaw"])
        r = int(hl + hw + 2)
        c0, r0 = _cellh(g, o["pos"][0], o["pos"][1])
        for rr in range(r0 - r, r0 + r + 1):
            for cc in range(c0 - r, c0 + r + 1):
                dx, dz = (cc + 0.5) * g["res"] - o["pos"][0], (rr + 0.5) * g["res"] - o["pos"][1]
                if abs(dx * ax + dz * az) <= hl and abs(-dx * az + dz * ax) <= hw:
                    cells.add(rr * g["W"] + cc)
    return cells


def _hflood(g, start, wade_only, deck=frozenset(), blocked=None):
    """Walk on slope <= 40 deg (slope.r8 = degrees * 2); water: swim anywhere, or wade <= 1 m; bridge decks always."""
    W, H, sl = g["W"], g["H"], g["slope"]
    seen = bytearray(W * H)
    stack = [start]
    seen[start] = 1
    while stack:
        i = stack.pop()
        r, c = divmod(i, W)
        for n, ok in ((i + 1, c + 1 < W), (i - 1, c > 0), (i + W, r + 1 < H), (i - W, r > 0)):
            if not ok or seen[n]:
                continue
            if n in deck or (sl[n] <= 80 and (not wade_only or _depth(g, n) <= 1.0)):
                if not (blocked and blocked(n)):
                    seen[n] = 1
                    stack.append(n)
    return seen


@pytest.fixture(scope="module")
def floods(hgrid, hobjs, hfeats):
    pois = {p["id"]: p for p in hfeats["pois"]}
    start = _idx(hgrid, pois["player_spawn"]["pos"])
    deck = _bridge_deck_cells(hgrid, hobjs)
    gx, gz = pois["wastes_gate"]["pos"]
    res, W = hgrid["res"], hgrid["W"]

    def near_gate(i):
        r, c = divmod(i, W)
        return math.hypot((c + 0.5) * res - gx, (r + 0.5) * res - gz) < 60

    return {"swim": _hflood(hgrid, start, False, deck), "wade": _hflood(hgrid, start, True, deck),
            "sealed": _hflood(hgrid, start, False, deck, near_gate)}


@haelion
def test_haelion_meta_and_binaries(hmeta):
    m = hmeta
    assert m["size_m"] == [1536, 1536] and m["resolution_m"] == 1.0 and m["width_px"] == m["height_px"] == 1536
    assert m["splat_scale"] == 2 and m["splat_width_px"] == 3072
    n = 1536 * 1536
    for name, size in (("height.r16", 2 * n), ("water.r16", 2 * n), ("slope.r8", n), ("grass.r8", n)):
        assert (HAE / name).stat().st_size == size, name
    for name, digest in m["files_sha256"].items():
        assert hashlib.sha256((HAE / name).read_bytes()).hexdigest() == digest, name
    assert m["height_sha256"] == m["files_sha256"]["height.r16"]
    for png, raw in (("height.png", "height.r16"), ("water.png", "water.r16")):
        w, h, _, d, rows = read_png(HAE / png, max_rows=40)
        assert (w, h, d) == (1536, 1536, 16)
        data = (HAE / raw).read_bytes()
        flat = [v for r in rows for v in r]
        assert list(struct.unpack("<%dH" % len(flat), data[:2 * len(flat)])) == flat, png
    w, h, ch, d, _ = read_png(HAE / "splat.png", max_rows=1)
    assert (w, h, ch, d) == (3072, 3072, 4, 8)


@haelion
def test_haelion_object_caps_and_assets(hmeta, hobjs):
    assert 20000 <= len(hobjs) <= 90000
    assert hmeta["object_stats"]["max_per_chunk"] <= 400
    idx = json.loads((HAE / "objects_chunks.json").read_text(encoding="utf8"))
    assert sorted(i for v in idx["chunks"].values() for i in v) == list(range(len(hobjs)))
    needs = json.loads((HAE / "needs_assets.json").read_text(encoding="utf8"))
    have = {p.name[5:-4] for p in PROPS_DIR.glob("prop_*.glb")}
    used = {o["id"] for o in hobjs}
    promised = set(needs["kit_promised"])
    assert promised <= used  # the client may already have delivered some of the promised kit props
    assert used - have - promised == set(needs["assets"]), "needs_assets.json must list exactly the missing prop ids"
    for pid, e in needs["assets"].items():
        assert e["description"] and "footprint" in e and len(e["size_m"]) == 3, pid
    for o in hobjs:
        assert {"id", "kind", "pos", "y", "yaw", "scale", "collision", "src"} <= set(o)


@haelion
def test_haelion_no_proc_objects_in_water_roads_pads(hobjs, hfeats, hgrid):
    pads = hfeats["pads"]
    road_pts = {}
    for r in hfeats["roads"]:
        for x, z, _ in r["samples"][::2]:
            road_pts.setdefault((int(x // 16), int(z // 16)), []).append((x, z, r["width"] / 2))
    for o in hobjs:
        if o["src"] != "proc":
            continue
        x, z = o["pos"]
        assert _depth(hgrid, _idx(hgrid, o["pos"])) == 0, o
        assert not any(_in_poly(o["pos"], p["points"]) if "points" in p else _rect_inside(o["pos"], p) for p in pads), o
        for i in range(int(x // 16) - 1, int(x // 16) + 2):
            for j in range(int(z // 16) - 1, int(z // 16) + 2):
                for px, pz, hw in road_pts.get((i, j), ()):
                    assert math.hypot(x - px, z - pz) > hw, o


def _in_poly(p, pts):
    inside = False
    for a, b in zip(pts, pts[1:] + pts[:1]):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            inside = not inside
    return inside


def _in_zone(p, z):
    if z["shape"] == "polygon":
        return _in_poly(p, z["points"])
    if z["shape"] == "circle":
        return math.hypot(p[0] - z["center"][0], p[1] - z["center"][1]) <= z["radius"]
    return abs(p[0] - z["center"][0]) <= z["size"][0] / 2 and abs(p[1] - z["center"][1]) <= z["size"][1] / 2


@haelion
def test_haelion_island_walk_bounds(hfeats, hmeta, hgrid):
    wb = hfeats["walk_bounds"]
    assert 64 <= len(wb) <= 200
    size = hmeta["size_m"]
    assert all(0 <= x <= size[0] and 0 <= z <= size[1] for x, z in wb)

    def inside(x, z):
        c = False
        for (ax, az), (bx, bz) in zip(wb, wb[1:] + wb[:1]):
            if (az > z) != (bz > z) and x < ax + (z - az) * (bx - ax) / (bz - az):
                c = not c
        return c

    for p in hfeats["pois"]:
        if "pos" in p:
            assert inside(*p["pos"]), p["id"]
    for r in hfeats["roads"]:
        assert all(inside(x, z) for x, z, _ in r["samples"][::8]), r["id"]
    assert not inside(1.0, 1.0) or size[0] <= 2


@haelion
def test_haelion_zones_well_formed(hfeats):
    pois = {p["id"]: p for p in hfeats["pois"]}
    zones = hfeats["zones"]
    for z in zones:
        assert z["type"] in ("safe", "pvp", "level", "area") and z["shape"] in ("polygon", "circle", "rect")
        if z["shape"] == "polygon":
            assert len(z["points"]) >= 3 and all(-1 <= x <= 1537 and -1 <= y <= 1537 for x, y in z["points"])
        if z["type"] == "level":
            assert len(z["range"]) == 2 and 1 <= z["range"][0] < z["range"][1] <= 20
        else:
            assert z["id"]
    safe = [z for z in zones if z["type"] == "safe"]
    pvp = [z for z in zones if z["type"] == "pvp"]
    assert pvp
    for q in ("player_spawn", "respawn_haelion", "haelion_plaza", "north_gate", "south_gate", "bridge_gate", "keep",
              "quay", "wastes_arrival"):
        assert any(_in_zone(pois[q]["pos"], z) for z in safe), q
    assert not any(_in_zone(pois[q]["pos"], z) for z in pvp for q in ("player_spawn", "bridge_gate", "east_bank"))
    assert any(_in_zone(pois["wastes_arrival"]["pos"], z) for z in pvp)
    areas = {z["id"] for z in zones if z["type"] == "area"}
    assert {"haelion_city", "old_ruins", "eastern_watch", "mirror_lake", "ember_wastes", "greenvale"} <= areas
    mobs = json.loads((ROOT / "shared" / "data" / "mobs.json").read_text(encoding="utf8"))
    for p in hfeats["pois"]:
        if p["type"] == "mob_spawn":
            lv = mobs[p["mob"]]["level"]
            assert any(z["range"][0] - 1 <= lv <= z["range"][1] + 1 for z in zones
                       if z["type"] == "level" and _in_zone(p["pos"], z)), (p["id"], lv)


@haelion
def test_haelion_road_network(hfeats):
    roads = {r["id"]: r for r in hfeats["roads"]}
    pois = hfeats["pois"]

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
    assert len({find(k) for k in roads}) == 1, "roads form more than one network"
    for p in pois:
        if p["type"] in ("spawn", "respawn", "waypoint", "dungeon_portal", "mob_spawn", "npc", "poi"):
            best = min(math.hypot(p["pos"][0] - x, p["pos"][1] - z) for r in roads.values()
                       for x, z, _ in r["samples"][::3])
            assert best <= max(p["radius"], 6) + 6, (p["id"], best)
    for r in roads.values():
        s = r["samples"]
        exempt = set()
        for sp in r["spans"]:
            exempt.update(range(sp["i0"] - 2, sp["i1"] + 3))
        for i in range(len(s) - 1):
            if i not in exempt:
                assert abs(s[i + 1][2] - s[i][2]) / r["step_m"] <= r["max_grade"] + 1e-6, (r["id"], i)


@haelion
def test_haelion_everything_reachable(hfeats, hgrid, floods):
    for p in hfeats["pois"]:
        if p["type"] != "reserved":
            assert floods["swim"][_idx(hgrid, p["pos"])], ("swim", p["id"])
        if p["type"] in ("spawn", "respawn", "waypoint", "dungeon_portal", "npc", "mob_spawn"):
            assert floods["wade"][_idx(hgrid, p["pos"])], ("wade/bridge", p["id"])


@haelion
def test_haelion_pvp_border_has_one_walkable_entry(hfeats, hgrid, floods):
    pois = {p["id"]: p for p in hfeats["pois"]}
    assert floods["wade"][_idx(hgrid, pois["wastes_arrival"]["pos"])]
    for pid in ("wastes_arrival", "ember_obelisk_ring"):
        assert not floods["sealed"][_idx(hgrid, pois[pid]["pos"])], pid + " reachable without the pass"


@haelion
def test_haelion_water_features(hgrid):
    water = json.loads((HAE / "water.json").read_text(encoding="utf8"))
    assert {r["id"] for r in water["rivers"]} >= {"main", "west_brook", "east_brook", "south_creek"}
    assert water["lakes"] and water["fords"] and len(water["bridges"]) >= 2
    for r in water["rivers"]:
        s = [p[2] for p in r["points"]]
        assert all(b <= a + 1e-3 for a, b in zip(s, s[1:])), r["id"]
    for f in water["fords"]:
        assert _depth(hgrid, _idx(hgrid, f["pos"])) <= 1.0


# ------------------------------------------------------------------ bridges rest on the banks, walls meet their towers
def _r16_height(d):
    from array import array
    m = json.loads((d / "meta.json").read_text(encoding="utf8"))
    a = array("H")
    a.frombytes((d / "height.r16").read_bytes())
    W, res = m["width_px"], m["resolution_m"]
    span = m["height_max"] - m["height_min"]
    return lambda x, z: m["height_min"] + a[min(int(z / res), m["height_px"] - 1) * W + min(int(x / res), W - 1)] / 65535 * span


def _bridges_ok(d):
    water = json.loads((d / "water.json").read_text(encoding="utf8"))
    feats = json.loads((d / "features.json").read_text(encoding="utf8"))
    height = _r16_height(d)
    # kit bridges (tools/blender props): length along X, flat deck height above the end-ground pivot
    models = {"bridge_wood": (8.0, 0.8), "bridge_stone": (12.0, 1.2), "bridge_stone_large": (24.0, 2.0)}
    assert water["bridges"]
    roads = {r["id"]: r for r in feats["roads"]}
    for b in water["bridges"]:
        assert {"deck_y", "a", "b", "width"} <= set(b), b["id"]
        span = math.hypot(b["b"][0] - b["a"][0], b["b"][1] - b["a"][1])
        model_len, deck = models[b["prop"]]
        length = model_len * b["scale"][0]
        assert abs(b["pos"][0] - (b["a"][0] + b["b"][0]) / 2) < 0.02
        for r in roads.values():
            for sp in r["spans"]:
                if sp["kind"] == "bridge" and sp["id"] == b["id"]:
                    s = r["samples"]
                    # pivot y = ground at both ends, flat deck over the middle, ramps at the ends
                    assert abs(length - span) < 0.05, (b["id"], span, length)
                    if b["prop"] == "bridge_stone_large":
                        assert 0.75 <= b["scale"][0] <= 1.5 + 1e-6
                    assert abs(b["y"] - b["base_y"]) < 1e-6
                    assert abs(b["deck_y"] - b["base_y"] - deck * b["scale"][1]) < 1e-6
                    for end in (b["a"], b["b"]):
                        assert abs(b["base_y"] - height(*end)) <= 0.9, (b["id"], "ends do not rest on the ground")
                    assert b["base_y"] >= max(height(*b["a"]), height(*b["b"])) - 0.7
                    flat = [q[2] for q in s[sp["i0"]:sp["i1"] + 1] if abs(q[2] - b["deck_y"]) < 1e-3]
                    assert len(flat) >= b["flat_m"] / r["step_m"] - 2
                    assert abs(s[sp["i0"]][2] - b["base_y"]) < 0.3 and abs(s[sp["i1"]][2] - b["base_y"]) < 0.3


def _walls_ok(d):
    objs = json.loads((d / "objects.json").read_text(encoding="utf8"))["objects"]
    lay = d / "layout.json" if (d / "layout.json").exists() else ROOT / "shared" / "world" / "haelion" / "layout.json"
    layout = json.loads(lay.read_text(encoding="utf8"))
    towers = [o["pos"] for o in objs if o["id"] == "tower_round" and o["src"] == "layout"]
    pieces = [o for o in objs if o["id"] == "city_wall"]
    assert pieces and towers
    radii = {st.get("tower_r", 1.8) for st in layout["structures"] if st["type"] == "wall"}
    ends = []
    for o in pieces:
        half = 2.0 * o["scale"][0]
        ux, uz = math.cos(o["yaw"]), -math.sin(o["yaw"])
        ends.append([(o["pos"][0] - ux * half, o["pos"][1] - uz * half), (o["pos"][0] + ux * half, o["pos"][1] + uz * half)])
    for i, pair in enumerate(ends):
        for e in pair:
            at_tower = any(abs(math.hypot(e[0] - t[0], e[1] - t[1]) - r) <= 0.1 for t in towers for r in radii)
            at_piece = any(math.hypot(e[0] - f[0], e[1] - f[1]) <= 0.1 for j, other in enumerate(ends) if j != i
                           for f in other)
            assert at_tower or at_piece, ("wall end hangs free", e)
    for st in layout["structures"]:
        if st["type"] == "wall":
            for n in st["nodes"]:
                assert any(math.hypot(n[0] - t[0], n[1] - t[1]) <= 0.05 for t in towers), ("node without tower", n)
    # consecutive pieces of one wall run: no gap and no overlap
    for st in layout["structures"]:
        if st["type"] != "wall":
            continue
        for k, (a, b) in enumerate(zip(st["nodes"], st["nodes"][1:])):
            if k in st.get("gaps", []):
                continue
            run = [e for e, o in zip(ends, pieces) if abs((o["pos"][0] - a[0]) * (b[1] - a[1]) - (o["pos"][1] - a[1]) * (b[0] - a[0]))
                   / math.hypot(b[0] - a[0], b[1] - a[1]) < 0.05 and min(a[0], b[0]) - 3 <= o["pos"][0] <= max(a[0], b[0]) + 3
                   and min(a[1], b[1]) - 3 <= o["pos"][1] <= max(a[1], b[1]) + 3]
            total = sum(math.hypot(p[0][0] - p[1][0], p[0][1] - p[1][1]) for p in run)
            assert abs(total - (math.hypot(b[0] - a[0], b[1] - a[1]) - 2 * st.get("tower_r", 1.8))) <= 0.1, (a, b, total)


def test_sample_bridge_rests_on_banks():
    _bridges_ok(MAP)


def test_sample_walls_meet_towers():
    _walls_ok(MAP)


@haelion
def test_haelion_bridges_rest_on_banks():
    _bridges_ok(HAE)


@haelion
def test_haelion_walls_meet_towers():
    _walls_ok(HAE)


def _solid(o):
    c = o.get("collision")
    if not c:
        return False
    return any(sh.get("solid") for sh in (c if isinstance(c, list) else [c]))


def _clear_spots_ok(objs, pois):
    spots = [p for p in pois if p["type"] in ("spawn", "respawn", "waypoint", "npc", "dungeon_portal")]
    assert spots
    for p in spots:
        for o in objs:
            if not _solid(o) or o["id"].endswith("_portal"):
                continue
            d = math.hypot(o["pos"][0] - p["pos"][0], o["pos"][1] - p["pos"][1])
            assert d >= 6.0, (p["id"], o["id"], round(d, 1))


def test_sample_spawn_spots_clear_of_solids():
    objs = json.loads((MAP / "objects.json").read_text(encoding="utf8"))["objects"]
    feats = json.loads((MAP / "features.json").read_text(encoding="utf8"))
    _clear_spots_ok(objs, [p for p in feats["pois"] if p["id"] != "gate"])


@haelion
def test_haelion_spawn_spots_clear_of_solids(hobjs, hfeats):
    _clear_spots_ok(hobjs, hfeats["pois"])


def _png_size(path):
    head = path.read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR"
    return struct.unpack(">II", head[16:24])


def _webp_size(path):
    head = path.read_bytes()[:30]
    assert head[:4] == b"RIFF" and head[8:12] == b"WEBP" and head[12:16] == b"VP8 "
    w, h = struct.unpack("<HH", head[26:30])
    return w & 0x3FFF, h & 0x3FFF


@haelion
def test_haelion_map_images():
    """W-008: top-down map images (tools/worldgen/map_render.py), square, within the repo size budget."""
    assert _png_size(HAE / "map_2048.png") == (2048, 2048)
    assert _webp_size(HAE / "map_4096.webp") == (4096, 4096)
    assert (HAE / "map_2048.png").stat().st_size + (HAE / "map_4096.webp").stat().st_size <= 12_000_000


def test_sample_map_image():
    assert _png_size(MAP / "map_2048.png") == (2048, 2048)
