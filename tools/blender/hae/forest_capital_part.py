"""Capital part file for forest_isle: the recorded concept helper calls (forest_capital.py) -> walkable deck surfaces and
colliders in `tools/worldgen/parts/forest_isle/capital.json` (site-local metres: origin = trunk base of the main tree, x = Blender x,
z = -Blender y, y up).

    python tools/blender/hae/forest_capital_part.py <record.json> [<out part json>]

Surfaces are `poly` (arc decks, plaza, pads: edges split every 1.25-2 m) and `mesh` (spiral ramp, bridges). Every border edge is a
rail unless another walkable surface of about the same height lies directly outside it (then it is a link / open edge), so decks
that overlap or abut (ramp -> level connector, street -> plaza, bridge -> deck) are open exactly where they meet.
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "tools" / "worldgen" / "parts" / "forest_isle" / "capital.json"
FLATTEN = {"radius": 72.0, "blend": 25.0}
EDGE_STEP = 1.25
MAX_ARC_INTERVALS = 8
LINK_DY = 0.5
SKIP_ABOVE = 90.0
BIG_LIGHT = 400


def r2(v):
    return round(float(v), 2)


def P(x, y, z):
    """Blender (x, y, z up) -> site-local (x, height, z)."""
    return (x, z, -y)


def plane(p):
    x0, y0, z0 = p[0]
    for i in range(1, len(p)):
        for j in range(i + 1, len(p)):
            ux, uy, uz = p[i][0] - x0, p[i][1] - y0, p[i][2] - z0
            vx, vy, vz = p[j][0] - x0, p[j][1] - y0, p[j][2] - z0
            ny = uz * vx - ux * vz
            if abs(ny) > 1e-9:
                return y0, -(uy * vz - uz * vy) / ny, -(ux * vy - uy * vx) / ny, x0, z0
    return None


def inside(px, pz, xz):
    ins, j = False, len(xz) - 1
    for i in range(len(xz)):
        ax, az = xz[j]
        bx, bz = xz[i]
        if (az > pz) != (bz > pz) and px < (bx - ax) * (pz - az) / (bz - az) + ax:
            ins = not ins
        j = i
    return ins


class Index:
    """Footprints of every surface piece (polygon outline + height plane), 4 m grid."""

    def __init__(self):
        self.cells = {}

    def add(self, sid, pts):
        pl = plane(pts)
        if pl is None:
            return
        xz = [(p[0], p[2]) for p in pts]
        x0, x1 = min(p[0] for p in xz), max(p[0] for p in xz)
        z0, z1 = min(p[1] for p in xz), max(p[1] for p in xz)
        for i in range(math.floor(x0 / 4), math.floor(x1 / 4) + 1):
            for j in range(math.floor(z0 / 4), math.floor(z1 / 4) + 1):
                self.cells.setdefault((i, j), []).append((sid, xz, pl))

    def cover(self, x, z, y, ignore):
        for sid, xz, pl in self.cells.get((math.floor(x / 4), math.floor(z / 4)), ()):
            if sid == ignore or not inside(x, z, xz):
                continue
            h = pl[0] + pl[1] * (x - pl[3]) + pl[2] * (z - pl[4])
            if abs(h - y) <= LINK_DY:
                return sid
        return None


def edge_link(index, a, b, ccw, ignore):
    """Id of the surface directly outside the edge a->b (3D points), or None."""
    dx, dz = b[0] - a[0], b[2] - a[2]
    n = math.hypot(dx, dz)
    if n < 1e-9:
        return None
    nx, nz = (dz / n, -dx / n) if ccw else (-dz / n, dx / n)
    for f in (0.5, 0.15, 0.85):
        x, z, y = a[0] + dx * f + nx * 0.2, a[2] + dz * f + nz * 0.2, a[1] + (b[1] - a[1]) * f
        s = index.cover(x, z, y, ignore)
        if s:
            return s
    return None


def area(xz):
    return 0.5 * sum(xz[i][0] * xz[(i + 1) % len(xz)][1] - xz[(i + 1) % len(xz)][0] * xz[i][1] for i in range(len(xz)))


# ------------------------------------------------------------------ surfaces
def arc_polys(sid, a, steps=EDGE_STEP):
    """Annular sector as polys of <= 8 angular intervals. Returns [(id, pts, cut_edges)] where cut_edges = {edge index: neighbour id}."""
    cx, cy = a["c"]
    rin, rout, a0, a1, y = a["r_in"], a["r_out"], a["a0"], a["a1"], a["top"]
    rm = (rin + rout) / 2
    na = max(1, math.ceil(abs(a1 - a0) * rm / steps))
    nr = max(1, math.ceil((rout - rin) / 2.0))
    chunks = [(i, min(i + MAX_ARC_INTERVALS, na)) for i in range(0, na, MAX_ARC_INTERVALS)]
    out = []
    for k, (i0, i1) in enumerate(chunks):
        def pt(i, r):
            ang = a0 + (a1 - a0) * i / na
            return P(cx + math.cos(ang) * r, cy + math.sin(ang) * r, y)
        pts, cut = [], {}
        for i in range(i0, i1 + 1):
            pts.append(pt(i, rout))
        last = k == len(chunks) - 1
        if last:
            for j in range(1, nr):
                pts.append(pt(i1, rout - (rout - rin) * j / nr))
        else:
            cut[len(pts) - 1] = f"{sid}_{k + 1}"
        for i in range(i1, i0 - 1, -1):
            pts.append(pt(i, rin))
        if k == 0:
            for j in range(nr - 1, 0, -1):
                pts.append(pt(i0, rout - (rout - rin) * j / nr))
        else:
            cut[len(pts) - 1] = f"{sid}_{k - 1}"
        out.append((f"{sid}_{k}" if len(chunks) > 1 else sid, pts, cut))
    return out


def disc_poly(c, R, y, n=32):
    rr = R / math.cos(math.pi / n)
    return [P(c[0] + math.cos(2 * math.pi * i / n) * rr, c[1] + math.sin(2 * math.pi * i / n) * rr, y) for i in range(n)]


def rect_poly(c, yaw, pw, pd, y, step=2.0):
    m = (math.cos(yaw), math.sin(yaw))
    corners = [(-pw / 2, -pd / 2), (pw / 2, -pd / 2), (pw / 2, pd / 2), (-pw / 2, pd / 2)]
    pts = []
    for i in range(4):
        (ax, ay), (bx, by) = corners[i], corners[(i + 1) % 4]
        n = max(1, math.ceil(math.hypot(bx - ax, by - ay) / step))
        for k in range(n):
            lx, ly = ax + (bx - ax) * k / n, ay + (by - ay) * k / n
            pts.append(P(c[0] + m[0] * lx - m[1] * ly, c[1] + m[1] * lx + m[0] * ly, y))
    return pts


def bridge_mesh(b):
    p0, p1, W, sag = b["p0"], b["p1"], b["width"], b["sag"]
    L = math.dist(p0, p1)
    n = max(8, int(L / 1.2))
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    dl = math.hypot(dx, dy)
    sx, sy = -dy / dl, dx / dl

    def deck(t):
        return (p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t, p0[2] + (p1[2] - p0[2]) * t - sag * 4 * t * (1 - t) + 0.07)
    tris = []
    prev = None
    for i in range(n + 1):
        d = deck(i / n)
        row = (P(d[0] - sx * W / 2, d[1] - sy * W / 2, d[2]), P(d[0] + sx * W / 2, d[1] + sy * W / 2, d[2]))
        if prev:
            tris.append([prev[0], prev[1], row[1]])
            tris.append([prev[0], row[1], row[0]])
        prev = row
    return tris


def ramp_meshes(rp, max_turn=4.9):
    """The spiral ramp as meshes of < 280 degrees each: a surface that passes over itself in plan hides its lower turn
    (a point reports only a surface's highest piece)."""
    w = rp["width"]
    rows = []
    for x, y, z, a, R, cx, cy in rp["pts"]:
        top = z + rp["plank_top"]
        rows.append((P(cx + math.cos(a) * (R - w / 2), cy + math.sin(a) * (R - w / 2), top), P(cx + math.cos(a) * (R + w / 2), cy + math.sin(a) * (R + w / 2), top), a))
    chunks, start = [], 0
    for i in range(1, len(rows)):
        if abs(rows[i][2] - rows[start][2]) >= max_turn or i == len(rows) - 1:
            chunks.append(rows[start:i + 1])
            start = i
    out = []
    for ch in chunks:
        tris = []
        for prev, row in zip(ch, ch[1:]):
            tris.append([prev[0], prev[1], row[1]])
            tris.append([prev[0], row[1], row[0]])
        out.append(tris)
    return out


def border_edges(tris):
    def key(p, q):
        a, b = (round(p[0] * 100), round(p[2] * 100)), (round(q[0] * 100), round(q[2] * 100))
        return (min(a, b), max(a, b))
    count = {}
    for t in tris:
        for e in range(3):
            k = key(t[e], t[(e + 1) % 3])
            count[k] = count.get(k, 0) + 1
    return [(ti, e) for ti, t in enumerate(tris) for e in range(3) if count[key(t[e], t[(e + 1) % 3])] == 1]


# ------------------------------------------------------------------ colliders
def box(lx, ly, sx, sy, y0, y1):
    return {"shape": "box", "size": [r2(sx), r2(sy)], "offset": [r2(lx), r2(-ly)], "solid": True, "y0": r2(y0), "y1": r2(y1)}


def circle(r, y0, y1):
    return {"shape": "circle", "r": r2(r), "solid": True, "y0": r2(y0), "y1": r2(y1)}


def col_obj(name, x, y, z0, yaw, shapes):
    return {"id": name, "kind": "decor", "pos": [r2(x), r2(-y)], "y": 0.0, "yaw": r2(yaw), "scale": 1.0, "collision": shapes, "vis": False}


def house_obj(h):
    cx, cy, cz = h["c"]
    w, d, top, dx = h["w"], h["d"], h["top"], h["dx"]
    if not h["open"]:
        return col_obj("capital_wall", cx, cy, cz, h["yaw"], [box(0, 0, w + 0.3, d + 0.3, cz, cz + top)])
    t = 0.3
    y0, y1 = cz, cz + top
    s = [box(0, d / 2 - 0.15, w, t, y0, y1), box(-(w / 2 - 0.15), 0, t, d, y0, y1), box(w / 2 - 0.15, 0, t, d, y0, y1)]
    for a, b in ((-w / 2, dx - 0.7), (dx + 0.7, w / 2)):
        if b - a > 0.05:
            s.append(box((a + b) / 2, -(d / 2 - 0.15), b - a, t, y0, y1))
    return col_obj("capital_wall", cx, cy, cz, h["yaw"], s)


def hall_obj(h):
    cx, cy, cz = h["c"]
    L, W, wh = h["L"], h["W"], h["wall_h"]
    hl, hw, gate = L / 2, W / 2, 5.4
    y0, y1 = cz, cz + wh
    s = [box(0, hw - 0.05, L, 0.5, y0, y1), box(0, -(hw - 0.05), L, 0.5, y0, y1), box(-hl + 0.2, 0, 0.5, W, y0, y1)]
    side = (W - gate) / 2
    for sy in (-1, 1):
        s.append(box(hl - 0.2, sy * (gate / 2 + side / 2), 0.5, side, y0, y1))
        s.append(box(hl, sy * (gate / 2 + 0.3), 0.7, 0.7, y0, y1))
        for xx in (hl + 0.4, hl + 5.5 - 0.4):
            s.append(box(xx, sy * (gate + 2.6) / 2, 0.55, 0.55, y0, y0 + 5.9))
        for i in range(9):
            s.append(box(-hl + L * i / 8, sy * 3.4, 0.6, 0.6, y0, y1))
    for sy in (-0.5, 0.5):
        s.append(box(-1.0, sy * 3.4, L * 0.62, 2.8, y0 + 0.0, y0 + 0.95))
    s.append(box(-hl + 1.3, 0, 2.6, W * 0.62, y0, y0 + 0.77))
    return col_obj("capital_wall", cx, cy, cz, h["yaw"], s)


def tree_objs(t):
    out = []
    px, py = t.get("pos", (0.0, 0.0))
    for z0, z1, cx, cy, r in t["bands"]:
        out.append(col_obj("capital_trunk_col", cx, cy, z0, 0.0, [circle(r, z0, z1)]))
    for cx, cy, r, top in t["lobes"]:
        out.append(col_obj("capital_trunk_col", cx, cy, 0.0, 0.0, [circle(r, 0.0, top)]))
    return out


def plaza_objs(p):
    cx, cy = p["c"]
    z = p["z"]
    out = [col_obj("capital_wall", cx, cy, z, 0.0, [circle(1.7, z + 0.16, z + 0.9), circle(0.9, z + 0.16, z + 7.5)])]
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        yaw = a + math.pi / 2
        sx, sy = cx + math.cos(a) * 8.2, cy + math.sin(a) * 8.2
        px, py = sx + math.cos(yaw) * 0 - math.sin(yaw) * -0.9, sy + math.sin(yaw) * 0 + math.cos(yaw) * -0.9
        out.append(col_obj("capital_wall", px, py, z, yaw, [box(0, 0, 3.4, 0.9, z + 0.1, z + 1.3)]))
    return out


def _arc_rail(rec, sid, p, q, rails):
    a = rec["arcs"][int(sid.split("_")[1])]
    cx, cy = a["c"]
    rp, rq = math.hypot(p[0] - cx, -p[2] - cy), math.hypot(q[0] - cx, -q[2] - cy)
    if abs(rp - rq) < 0.3:
        r = (rp + rq) / 2
        if (abs(r - a["r_out"]) < 0.3 and a["rail_out"]) or (abs(r - a["r_in"]) < 0.3 and a["rail_in"]):
            return
    rails.append((p[0], -p[2], p[1], q[0], -q[2], q[1]))


def build(record, rails=None):
    """The part file dict. `rails`, when a list is given, receives the Blender-space (x, y, z, x, y, z) of every rail edge of an arc
    deck that has no visual railing in the concept (arc ends, edges without rail_in / rail_out), so the model can draw them."""
    rec = record
    surfs, index, tri_open = [], Index(), {}

    def add_poly(sid, pts, cut=None):
        s = {"id": sid, "kind": "poly", "pts": [list(p) for p in pts], "edges": ["rail"] * len(pts), "mat": "wood", "draw": False}
        for e, nb in (cut or {}).items():
            s["edges"][e] = {"link": nb}
        surfs.append(s)
        index.add(sid, pts)

    def add_mesh(sid, tris):
        surfs.append({"id": sid, "kind": "mesh", "tris": [[list(p) for p in t] for t in tris], "mat": "wood", "draw": False})
        for t in tris:
            index.add(sid, t)

    for i, a in enumerate(rec["arcs"]):
        for sid, pts, cut in arc_polys(f"arc_{i}", a):
            add_poly(sid, pts, cut)
    pl = rec["plaza"]
    add_poly("plaza", disc_poly(pl["c"], pl["R"], pl["top"]))
    skipped = []
    for i, p in enumerate(rec["pads"]):
        if p["c"][2] > SKIP_ABOVE:
            skipped.append(f"pad_{i}")
            continue
        add_poly(f"pad_{i}", rect_poly(p["c"], p["yaw"], p["pw"], p["pd"], p["c"][2] + 0.1))
    for i, b in enumerate(rec["bridges"]):
        if abs(b["p1"][2] - b["p0"][2]) > SKIP_ABOVE / 2:
            skipped.append(f"bridge_{i}")
            continue
        add_mesh(f"bridge_{i}", bridge_mesh(b))
    for i, tris in enumerate(ramp_meshes(rec["ramp"])):
        add_mesh(f"ramp_{i}", tris)

    for s in surfs:
        if s["kind"] == "poly":
            xz = [(p[0], p[2]) for p in s["pts"]]
            ccw = area(xz) > 0
            n = len(s["pts"])
            for e in range(n):
                if s["edges"][e] == "rail":
                    nb = edge_link(index, s["pts"][e], s["pts"][(e + 1) % n], ccw, s["id"])
                    if nb:
                        s["edges"][e] = {"link": nb}
                    elif rails is not None and s["id"].startswith("arc_"):
                        _arc_rail(rec, s["id"], s["pts"][e], s["pts"][(e + 1) % n], rails)
        else:
            opened = []
            for ti, e in border_edges(s["tris"]):
                t = s["tris"][ti]
                a, b = t[e], t[(e + 1) % 3]
                xz = [(p[0], p[2]) for p in t]
                if max(a[1], b[1]) < 0.45 or edge_link(index, a, b, area(xz) > 0, s["id"]):
                    opened.append([ti, e])
            s["open"] = opened

    def rd(p):
        return [r2(v) for v in p]
    for s in surfs:
        if "pts" in s:
            s["pts"] = [rd(p) for p in s["pts"]]
        else:
            s["tris"] = [[rd(p) for p in t] for t in s["tris"]]

    objs = []
    for g in rec["glbs"]:
        objs.append({"id": g["id"], "kind": "decor", "pos": [r2(g["pos"][0]), r2(-g["pos"][1])], "y": 0.0, "yaw": 0.0, "scale": 1.0, "collision": None})
    for t in rec["trees"]:
        objs += tree_objs(t)
    for h in rec["houses"]:
        if h["c"][2] < SKIP_ABOVE:
            objs.append(house_obj(h))
    for rh in rec["rounds"]:
        objs.append(col_obj("capital_wall", rh["c"][0], rh["c"][1], rh["c"][2], 0.0, [circle(rh["r"] + 0.2, rh["c"][2], rh["c"][2] + rh["h"])]))
    for h in rec["halls"]:
        objs.append(hall_obj(h))
    objs += plaza_objs(pl)
    for x, y, z, watts in rec["lights"]:
        if z < SKIP_ABOVE:
            objs.append({"id": "capital_lamp_big" if watts >= BIG_LIGHT else "capital_lamp", "kind": "decor", "pos": [r2(x), r2(-y)], "y": r2(z),
                         "yaw": 0.0, "scale": 1.0, "collision": None, "vis": False})
    return {"site": "capital", "flatten": FLATTEN, "objects": objs, "surfaces": surfs}, skipped


def main():
    rec = json.loads(Path(sys.argv[1]).read_text())
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else OUT
    part, skipped = build(rec)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(part, separators=(",", ":")))
    kinds = {}
    for s in part["surfaces"]:
        kinds[s["kind"]] = kinds.get(s["kind"], 0) + 1
    print(f"[hae] wrote {out}: {len(part['objects'])} objects, {len(part['surfaces'])} surfaces {kinds}, skipped {skipped}")


if __name__ == "__main__":
    main()
