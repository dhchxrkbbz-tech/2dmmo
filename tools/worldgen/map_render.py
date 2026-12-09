"""Stylised top-down map images (W-008, D-51) for the minimap and the world map.

python tools/worldgen/map_render.py shared/world/haelion [--detail 4096] [--size 2048]

Writes <map>/map_2048.png (whole-world map, lossless) and, when --detail is given, <map>/map_<detail>.webp
(minimap zoom detail, lossy q92 to keep the repo small). Both cover the full map square (size_m), north up (row = z), so
u = x / size_m, v = z / size_m. Deterministic; needs only numpy + Pillow.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
from util import blur  # noqa: E402

Image.MAX_IMAGE_PIXELS = None

GROUND = np.array([(94, 140, 66), (142, 112, 76), (122, 116, 110), (190, 164, 116), (208, 190, 134), (242, 246, 250)],
                  dtype=np.float32)  # grass, dirt, rock, path, sand, snow
WATER_DEEP = np.array((34, 88, 168), dtype=np.float32)
WATER_SHALLOW = np.array((88, 160, 214), dtype=np.float32)
SHORE = np.array((196, 220, 214), dtype=np.float32)
ROAD = (206, 176, 118)
ROAD_EDGE = (120, 92, 56)
STONE = (112, 108, 104)
STONE_EDGE = (50, 48, 48)
ROOF = (150, 70, 52)
ROOF_EDGE = (62, 28, 22)
STONE_IDS = {"city_wall", "retaining_wall_straight", "retaining_wall_stairs", "quay_straight", "tower_round",
             "gate_lower", "ruin_wall", "ember_obelisk", "well", "statue_fountain", "crypt_portal", "bastion_portal",
             "sanctum_portal", "ember_gate", "bridge_stone_large", "bridge_wood"}
SKIP_IDS = {"fence_field"}
TREE_COL = {"pine": (26, 78, 42), "oak": (44, 100, 38), "birch": (74, 126, 48), "willow": (60, 112, 60),
            "snow": (170, 190, 186), "burnt": (46, 38, 34), "dead": (92, 80, 62), "autumn": (150, 96, 30)}


def tree_color(pid):
    for k in ("snow", "burnt", "dead", "autumn", "pine", "birch", "willow", "oak"):
        if k in pid:
            return TREE_COL[k]
    return TREE_COL["oak"]


def _resize(arr, n, mode=Image.BILINEAR):
    return np.asarray(Image.fromarray(arr).resize((n, n), mode))


def _heights(d, meta, n):
    w, h = meta["width_px"], meta["height_px"]
    if (d / "height.r16").exists():
        hr = np.fromfile(d / "height.r16", "<u2").reshape(h, w)
        wr = np.fromfile(d / "water.r16", "<u2").reshape(h, w)
    else:
        hr = np.asarray(Image.open(d / "height.png"))
        wr = np.asarray(Image.open(d / "water.png"))
    hf = hr.astype(np.float32) / 65535 * (meta["height_max"] - meta["height_min"]) + meta["height_min"]
    wf = wr.astype(np.float32) / 65535 * meta["water_depth_max"]
    return _resize(hf, n), _resize(wf, n)


def _ground(d, n):
    def chans(name):  # per channel: RGBA resize would premultiply by alpha
        a = np.asarray(Image.open(d / name).convert("RGBA"))
        return [_resize(np.ascontiguousarray(a[..., c]), n).astype(np.float32) for c in range(4)]
    s1, s2 = chans("splat.png"), chans("splat2.png")
    w = np.stack([s1[0], s1[1], s1[2], s1[3], s2[0], s2[1]], -1)
    w /= np.maximum(w.sum(-1, keepdims=True), 1.0)
    return w @ GROUND


def _poly(dr, pts, fill, outline=None):
    dr.polygon([tuple(p) for p in pts], fill=fill, outline=outline)


def _footprint(o, ppm):
    """Pixel-space polygon (or ('c', x, z, r)) of the object's collision footprint, else None."""
    cols = o.get("collision")
    if not cols:
        return []
    if isinstance(cols, dict):
        cols = [cols]
    ox, oz = o["pos"]
    yaw = o["yaw"]
    ax, az = np.cos(yaw), -np.sin(yaw)  # local +x in world
    bx, bz = np.sin(yaw), np.cos(yaw)   # local +z in world
    out = []
    for c in cols:
        if c["shape"] == "circle":
            out.append(("c", ox * ppm, oz * ppm, max(c["r"] * ppm, 1.2)))
        else:
            w, dd = c["size"]
            fx, fz = c.get("offset", [0, 0])
            pts = []
            for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                lx, lz = fx + sx * w / 2, fz + sz * dd / 2
                pts.append(((ox + lx * ax + lz * bx) * ppm, (oz + lx * az + lz * bz) * ppm))
            out.append(("p", pts))
    return out


def render(d, size=2048, detail=0):
    d = Path(d)
    meta = json.loads((d / "meta.json").read_text(encoding="utf8"))
    size_m = float(meta["size_m"][0])
    n = max(size, detail)
    ppm = n / size_m
    h, wd = _heights(d, meta, n)
    img = _ground(d, n)

    # hillshade (NW light), blended with a little height tint
    gz, gx = np.gradient(blur(h, 0.6), size_m / n, size_m / n)
    nrm = np.stack([-gx, np.ones_like(h), -gz])
    nrm /= np.linalg.norm(nrm, axis=0)
    light = np.array([-0.55, 0.7, -0.45], dtype=np.float32)
    light /= np.linalg.norm(light)
    shade = np.clip((nrm * light[:, None, None]).sum(0), 0, 1)
    shade = 0.45 + 0.75 * shade
    img *= shade[..., None]
    del nrm, gx, gz, shade

    # water: deeper = darker, a pale shore rim
    wet = blur((wd > 0.02).astype(np.float32), 0.8)
    deep = np.clip(wd / 3.0, 0, 1)[..., None]
    wcol = WATER_SHALLOW * (1 - deep) + WATER_DEEP * deep
    edge = np.clip(1 - np.abs(wet - 0.5) * 2, 0, 1)[..., None] * 0.55
    wcol = wcol * (1 - edge) + SHORE * edge
    wa = np.clip((wet - 0.15) / 0.5, 0, 1)[..., None]
    img = img * (1 - wa) + wcol * wa
    del wet, deep, wcol, edge, wa, wd

    feats = json.loads((d / "features.json").read_text(encoding="utf8"))
    water = json.loads((d / "water.json").read_text(encoding="utf8"))
    objs = json.loads((d / "objects.json").read_text(encoding="utf8"))["objects"]

    # pvp zones: subtle red tint + border
    ov = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for z in feats["zones"]:
        if z["type"] == "pvp" and z.get("points"):
            pts = [(p[0] * ppm, p[1] * ppm) for p in z["points"]]
            od.polygon(pts, fill=(200, 40, 30, 34))
            od.line(pts + pts[:1], fill=(210, 50, 40, 150), width=max(2, round(ppm * 1.4)))
    # roads on top of the splat path, with a darker casing
    for r in feats["roads"]:
        pts = [(p[0] * ppm, p[1] * ppm) for p in r["samples"]]
        wpx = max(r["width"] * ppm * 0.9, 2.0)
        od.line(pts, fill=ROAD_EDGE + (200,), width=int(round(wpx + 2)), joint="curve")
    for r in feats["roads"]:
        pts = [(p[0] * ppm, p[1] * ppm) for p in r["samples"]]
        od.line(pts, fill=ROAD + (235,), width=int(round(max(r["width"] * ppm * 0.9, 2.0))), joint="curve")
    base = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")
    base.alpha_composite(ov)
    img = np.asarray(base.convert("RGB")).astype(np.float32)
    del ov, od, base

    # trees: soft canopies (average colour, density -> opacity) + dark centre dots
    wsum = np.zeros((n, n), np.float32)
    csum = np.zeros((n, n, 3), np.float32)
    dots = []
    for o in objs:
        if o["kind"] != "tree":
            continue
        x, z = int(o["pos"][0] * ppm), int(o["pos"][1] * ppm)
        if 0 <= x < n and 0 <= z < n:
            col = tree_color(o["id"])
            wsum[z, x] += 1
            csum[z, x] += col
            dots.append((x, z, col))
    sig = max(1.6, 2.6 * ppm)
    ws = blur(wsum, sig)
    cs = np.stack([blur(csum[..., c], sig) for c in range(3)], -1)
    area = 2 * np.pi * sig * sig
    cov = np.clip(ws * area * 0.55, 0, 0.88)[..., None]
    avg = cs / np.maximum(ws, 1e-9)[..., None]
    img = img * (1 - cov) + avg * 0.78 * cov
    del wsum, csum, ws, cs, cov, avg

    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")
    dr = ImageDraw.Draw(im)
    rd = max(1.0, 0.9 * ppm)
    for x, z, col in dots:
        dr.ellipse([x - rd, z - rd, x + rd, z + rd], fill=tuple(int(c * 0.72) for c in col) + (150,))

    # bridges (deck rectangle a-b) then buildings / walls
    for b in water.get("bridges", []):
        ax, az = b["a"]
        bx, bz = b["b"]
        ln = max(np.hypot(bx - ax, bz - az), 1e-6)
        nx, nz = -(bz - az) / ln * b["width"] / 2, (bx - ax) / ln * b["width"] / 2
        pts = [((ax + nx) * ppm, (az + nz) * ppm), ((bx + nx) * ppm, (bz + nz) * ppm),
               ((bx - nx) * ppm, (bz - nz) * ppm), ((ax - nx) * ppm, (az - nz) * ppm)]
        _poly(dr, pts, STONE + (255,), STONE_EDGE + (255,))
    for o in objs:
        if o["kind"] != "building" or o["id"] in SKIP_IDS or o["id"].startswith("bridge"):
            continue
        fill, edge = (STONE, STONE_EDGE) if o["id"] in STONE_IDS else (ROOF, ROOF_EDGE)
        for f in _footprint(o, ppm):
            if f[0] == "c":
                _, x, z, r = f
                dr.ellipse([x - r, z - r, x + r, z + r], fill=fill + (255,), outline=edge + (255,))
            else:
                sh = [(p[0] + 0.8 * ppm, p[1] + 0.8 * ppm) for p in f[1]]
                dr.polygon(sh, fill=(0, 0, 0, 70))
                dr.polygon([tuple(p) for p in f[1]], fill=fill + (255,), outline=edge + (255,))
    return im.convert("RGB")


def save(im, path, px):
    out = im if im.size[0] == px else im.resize((px, px), Image.LANCZOS)
    if str(path).endswith(".webp"):
        out.save(path, quality=92, method=4)
    else:
        out.save(path, optimize=True)
    print("map", path, out.size, Path(path).stat().st_size, "bytes")


def main(argv):
    d = Path(argv[0])
    opt = {a.split("=")[0]: a.split("=")[1] for a in argv[1:] if "=" in a}
    detail = int(opt.get("--detail", 0))
    size = int(opt.get("--size", 2048))
    im = render(d, size, detail)
    if detail:
        save(im, d / ("map_%d.webp" % detail), detail)
    save(im, d / ("map_%d.png" % size), size)


if __name__ == "__main__":
    main(sys.argv[1:])
