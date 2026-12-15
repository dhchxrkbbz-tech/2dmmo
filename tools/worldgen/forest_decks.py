"""forest_isle decks: kit strips (roots, logs) placed in the world, the tree-camp placeholder platforms and the merge of
the per-site part files (`parts/forest_isle/*.json`).

Placement convention (shared/world/README.md): `yaw` 0 = model front +z, local +x after yaw = (cos yaw, -sin yaw), local +z =
(sin yaw, cos yaw); the object `y` is the model's ground plane (local y 0). Part files are in site-local metres: origin at the
site centre on the ground, yaw 0, y above that ground; `merge_part` shifts every y (also collider `y0`/`y1`/`profile`) by the
site's ground height and every xz by the site centre.
"""
import json
import math
import re
from pathlib import Path

import numpy as np

BODY_CLEAR = 0.35  # a log/root body collider ends this far below the walkable strip above it (the walker's body starts +0.3)
TREE_PROFILE_TOP = 52.0


def r2(v):
    return round(float(v), 2)


def load_kit(path):
    """forest_kit.json -> {prop id (without `prop_`): item}; strips as float arrays [x, y, z]."""
    kit = json.loads(Path(path).read_text(encoding="utf8"))
    out = {}
    for t in kit["trees"]:
        out[t["name"][5:]] = {"kind": "tree", **t}
    for w in kit["walkables"]:
        s = w["walk"][0]
        out[w["name"][5:]] = {"kind": w["kind"], "strip": np.array(s["pts"], float), "width": s["width"],
                              "body": np.array(w["body"], float), "length": w["length"]}
    for g in kit["glow_giants"]:
        out[g["name"][5:]] = {"kind": "shroom", **g}
    return out


def tree_object(kit, tid, x, z, ground, yaw, scale, src="proc"):
    """A giant tree: round profile collider (PROTOCOL 3.1) over the trunk height, absolute y."""
    prof = [[r2(ground + y * scale), r2(r * scale)] for y, r in kit[tid]["profile"]]
    return {"id": tid, "kind": "tree", "pos": [r2(x), r2(z)], "y": r2(ground), "yaw": r2(yaw), "scale": r2(scale),
            "collision": {"shape": "circle", "r": prof[0][1], "solid": True, "profile": prof, "y0": r2(ground),
                          "y1": r2(ground + TREE_PROFILE_TOP * scale)}, "src": src}


def strip_reach(item):
    s = item["strip"]
    return float(s[:, 0].min()), float(s[:, 0].max())


def place_strip(item, prop, pid, pos, yaw, y_obj):
    """(object, surface) of a kit root/log placed at `pos` with `yaw`, model ground y = y_obj. The strip becomes a deck surface
    (open sides and ends); the body samples become circle colliders below it (absolute y range, ending BODY_CLEAR under the
    lowest strip point over the circle's footprint, so that a walker on the strip is not pushed)."""
    c, s = math.cos(yaw), math.sin(yaw)

    def world(lx, lz):
        return pos[0] + lx * c + lz * s, pos[1] - lx * s + lz * c

    st = item["strip"]
    pts = [[r2(world(p[0], p[2])[0]), r2(y_obj + p[1]), r2(world(p[0], p[2])[1])] for p in st]
    surf = {"id": pid, "kind": "strip", "pts": pts, "width": item["width"], "sides": ["open", "open"],
            "ends": ["open", "open"], "mat": "bark"}
    order = np.argsort(st[:, 0])
    cols = []
    for lx, ly, lz, br in item["body"]:
        span = np.linspace(max(lx - br, float(st[order[0], 0])), min(lx + br, float(st[order[-1], 0])), 9)
        under = float(np.interp(span, st[order, 0], st[order, 1]).min())  # the lowest deck point over the whole circle
        top = y_obj + min(ly + br, under - BODY_CLEAR)
        low = y_obj + ly - br
        if top - low < 0.2:
            continue
        wx, wz = world(lx, lz)
        cols.append((wx, wz, br, low, top))
    obj = {"id": prop, "kind": "decor", "pos": [r2(pos[0]), r2(pos[1])], "y": r2(y_obj), "yaw": r2(yaw), "scale": 1.0,
           "collision": [{"shape": "circle", "r": r2(br), "solid": True, "y0": r2(lo), "y1": r2(hi), "_at": [r2(wx), r2(wz)]}
                         for wx, wz, br, lo, hi in cols], "src": "layout"}
    return obj, surf


def flatten_colliders(obj):
    """Body colliders of a placed root/log live in the one object it belongs to, but the server reads one position per
    object: split into one object per collider (same id, `collision` null for the visual one)."""
    out = []
    shapes = obj["collision"]
    vis = dict(obj, collision=None)
    out.append(vis)
    for sh in shapes:
        at = sh.pop("_at")
        out.append({"id": obj["id"], "kind": "decor", "pos": at, "y": obj["y"], "yaw": 0.0, "scale": 1.0, "collision": sh,
                    "src": "collider"})
    return out


def treecamp(kit, site, ground, deck_h, direction, ground_fn, uid):
    """Placeholder tree-camp: an octagonal platform (radius 26 m, `deck_h` above the ground) around one giant tree
    (giant_tree_02, 13 m off the centre) and a 3 m wide ramp (<= 23 deg) from the ground. Returns (tree object, surfaces)."""
    ux, uz = direction
    nx, nz = -uz, ux
    y = ground + deck_h
    R = 26.0
    ang = [-math.pi / 8 + k * math.pi / 4 for k in range(8)]
    ring = [(site[0] + R * (math.cos(a) * ux - math.sin(a) * uz), site[1] + R * (math.cos(a) * uz + math.sin(a) * ux)) for a in ang]
    # edge 0 faces the ramp: notch it into 3 edges, the middle one (3 m) is the link
    a0, a1 = ring[0], ring[1]
    pts = [a0]
    # unit vector along the edge a0 -> a1 and its midpoint
    ex, ez = a1[0] - a0[0], a1[1] - a0[1]
    el = math.hypot(ex, ez)
    ex, ez = ex / el, ez / el
    mx, mz = (a0[0] + a1[0]) / 2, (a0[1] + a1[1]) / 2
    n1 = (mx - 1.5 * ex, mz - 1.5 * ez)
    n2 = (mx + 1.5 * ex, mz + 1.5 * ez)
    pts += [n1, n2, a1] + ring[2:]
    edges = ["rail", {"link": f"{uid}_ramp"}, "rail"] + ["rail"] * 7
    plat = {"id": f"{uid}_deck", "kind": "poly", "pts": [[r2(p[0]), r2(y), r2(p[1])] for p in pts], "edges": edges,
            "mat": "wood"}
    # ramp: from the notch outwards along the edge normal
    out = (mx - site[0], mz - site[1])
    ol = math.hypot(*out)
    out = (out[0] / ol, out[1] / ol)
    length = 40.0
    for _ in range(30):
        foot = (mx + out[0] * length, mz + out[1] * length)
        y0 = ground_fn(*foot) + 0.2
        if math.degrees(math.atan2(y - y0, length)) <= 23.0:
            break
        length += 2.0
    n = 12
    rp = []
    for i in range(n + 1):
        t = i / n
        px, pz = mx + out[0] * length * (1 - t), mz + out[1] * length * (1 - t)
        ry = y0 + (y - y0) * t
        rp.append([r2(px), r2(max(ry, ground_fn(px, pz) + 0.1) if t < 0.85 else ry), r2(pz)])
    ramp = {"id": f"{uid}_ramp", "kind": "strip", "pts": rp, "width": 3.0, "sides": ["rail", "rail"],
            "ends": ["open", {"link": f"{uid}_deck"}], "mat": "wood"}
    tx, tz = site[0] - ux * 13.0, site[1] - uz * 13.0
    return (tx, tz), [plat, ramp], foot


def load_parts(folder):
    """Every `<folder>/*.json` as {"site", "objects", "surfaces", "flatten"} (missing folder = none), sorted by file name."""
    folder = Path(folder)
    out = []
    for f in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        d = json.loads(f.read_text(encoding="utf8"))
        if not isinstance(d.get("site"), str):
            raise ValueError(f"{f}: 'site' id missing")
        d["_file"] = f.name
        out.append(d)
    return out


def _ident(s):
    return re.sub(r"[^a-z0-9_]", "_", s.lower())


def _shift_col(sh, gy):
    sh = dict(sh)
    for k in ("y0", "y1"):
        if k in sh:
            sh[k] = r2(sh[k] + gy)
    if "profile" in sh:
        sh["profile"] = [[r2(y + gy), r] for y, r in sh["profile"]]
    return sh


def merge_part(part, centre, ground):
    """World objects and surfaces of one part file (site-local -> world)."""
    cx, cz = centre
    site = _ident(part["site"])
    objs, surfs = [], []
    for o in part.get("objects", ()):
        o = dict(o)
        o["pos"] = [r2(o["pos"][0] + cx), r2(o["pos"][1] + cz)]
        o["y"] = r2(o.get("y", 0.0) + ground)
        col = o.get("collision")
        if col:
            o["collision"] = [_shift_col(c, ground) for c in col] if isinstance(col, list) else _shift_col(col, ground)
        o.setdefault("kind", "decor")
        o.setdefault("yaw", 0.0)
        o.setdefault("scale", 1.0)
        o["src"] = "part"
        objs.append(o)

    def link(e):
        return {"link": f"{site}_{_ident(e['link'])}"} if isinstance(e, dict) else e

    def pt(p):
        return [r2(p[0] + cx), r2(p[1] + ground), r2(p[2] + cz)]

    for s in part.get("surfaces", ()):
        s = dict(s)
        s["id"] = f"{site}_{_ident(s['id'])}"
        if "pts" in s:
            s["pts"] = [pt(p) for p in s["pts"]]
        if "tris" in s:
            s["tris"] = [[pt(p) for p in t] for t in s["tris"]]
        for k in ("edges", "sides", "ends"):
            if k in s:
                s[k] = [link(e) for e in s[k]]
        surfs.append(s)
    return objs, surfs
