"""Capital tree city for forest_isle (C-071): the approved concept builder (tools/blender/concept/cl_capital.py) run with
game materials, every walkable helper call recorded, and the geometry split into streamable GLBs.

    blender -b --factory-startup -P tools/blender/hae/forest_capital.py -- --out <props dir> --record <record.json>

Single source of truth: the concept helpers (arc_deck, bridge, spiral_ramp, plaza, house2, great_hall, round_house) are wrapped,
not copied. The wrappers append to RECORD (written as JSON, consumed by forest_capital_part.py -> parts/forest_isle/capital.json)
and make open-door houses hollow. Blender is Z up; the glTF export maps (x, y, z) to world (x, z, -y). The site origin is the
trunk base of the main tree. Satellite GLBs are exported with their own trunk base as origin (their position is in the record).
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

HERE = Path(__file__).resolve().parent
BLENDER_DIR = HERE.parent
sys.path.insert(0, str(BLENDER_DIR / "concept"))
sys.path.insert(0, str(BLENDER_DIR))

import cl_core  # noqa: E402
from hae import common as hc  # noqa: E402
from hae import forest_core as fc  # noqa: E402

TILE = 2.6
SEED = 7
LEAF_SUB = 2
KIDS = 5
SAT_AT = 17.0  # geometry within this distance of a satellite trunk belongs to the satellite GLB
BANDS = (14.0, 28.0, 44.0, 60.0)
LEAF_CELL = fc.cell_uv(fc.LEAF_CELLS["mass"][0])

class Guard(list):
    """Record list that ignores appends while a dropped pad is being built (the geometry goes into a throw-away builder)."""
    cap = None

    def append(self, v):
        if not (Guard.cap and Guard.cap.STATE["drop"]):
            super().append(v)


RECORD = {"ramp": None, "arcs": Guard(), "bridges": Guard(), "plaza": None, "pads": [], "houses": Guard(), "rounds": Guard(),
          "halls": Guard(), "lights": Guard(), "trees": [], "glbs": []}
DROP_PADS = (0, 4, 5)  # limb pad at 99 m, and two pads 2 m above the L4 street that no bridge reaches
LAND_MARGIN = 1.3
_ctx = {"plaza": False}
ROOFS = ("shingle", "shingle_a", "shingle_b", "shingle_c", "shingle_d", "shingle_e", "shingle_g")
TEXTURED = {"capital_wood": 0, "capital_plaster": 1, "capital_roof": 2, "capital_metal": 0}
UV_TILE = 2.0

#  concept material -> (final material, colour hex, emission strength or 0)
MATS = {
    "plank": ("capital_wood", "#6a4a30", 0), "plank_dark": ("capital_wood", "#33231a", 0), "beam": ("capital_wood", "#3e2a1a", 0),
    "cut": ("capital_wood", "#8a6a44", 0), "litter": ("capital_wood", "#5a3d20", 0), "rope": ("capital_wood", "#9a8658", 0),
    "moss": ("capital_wood", "#35552a", 0), "fern": ("capital_wood", "#2f5a28", 0),
    "plaster": ("capital_plaster", "#7a6e58", 0), "rock": ("capital_plaster", "#6a5f55", 0),
    "shingle": ("capital_roof", "#3a4650", 0), "shingle_g": ("capital_roof", "#3c4c32", 0),
    "shingle_a": ("capital_roof", "#34414c", 0), "shingle_b": ("capital_roof", "#46525c", 0),
    "shingle_c": ("capital_roof", "#3a4a34", 0), "shingle_d": ("capital_roof", "#4a4c40", 0),
    "shingle_e": ("capital_roof", "#2e3a44", 0),
    "cloth_blue": ("capital_cloth", "#2F5D8A", 0), "cloth_red": ("capital_cloth", "#8a3a2c", 0),
    "gold": ("capital_metal", "#D9A441", 0), "iron": ("capital_metal", "#3a3d44", 0),
    "glow_amber": ("capital_glow", "#FFB030", 1.0), "glow_warm": ("capital_glow", "#FF9A3A", 0.65),
    "glow_window": ("capital_glow", "#FFC060", 0.3), "glow_pool": ("capital_glow", "#FF9A3A", 0.08),
    "glow_cyan": ("capital_glow", "#5CF2DA", 0.65), "glow_violet": ("capital_glow", "#B58CFF", 0.6),
    "glow_pink": ("capital_glow", "#FF7ACB", 0.5), "glow_giant": ("capital_glow", "#3a3478", 0.03),
    "bark": ("forest_bark_furrow", None, 0), "bark_iso": ("forest_bark_furrow", None, 0),
    "leaf": ("forest_shell", None, 0), "leaf_b": ("forest_shell", None, 0), "leaf_c": ("forest_shell", None, 0),
}


def lin(h):
    return np.array(cl_core.lin(h), np.float32)


class GameMB(cl_core.MB):
    """Concept mesh builder + UVs for bark / leaf, and a box filter (hollow houses)."""
    skip = None

    def box(self, mat, c, s, *a, **k):
        if self.skip is not None and self.skip(mat, c, s):
            return
        super().box(mat, c, s, *a, **k)

    def tube(self, mat, pts, radius, sides=10, rad_mod=None, cap0=True, cap1=True, tint=None, jit=0.0, up=None, uv_len=None):
        bm = self._bm(mat)
        n0 = len(bm.faces)
        super().tube(mat, pts, radius, sides, rad_mod, cap0, cap1, tint, jit, up, uv_len)
        if not (mat.startswith("bark") or mat == "moss"):
            return
        n = len(pts)
        if len(bm.faces) - n0 < (n - 1) * sides:
            return
        uv = bm.loops.layers.uv["uv"]
        P = [Vector(p) for p in pts]
        s = [0.0]
        for i in range(1, n):
            s.append(s[-1] + (P[i] - P[i - 1]).length)
        cu = []
        for i in range(n):
            r = radius(i, i / (n - 1)) if callable(radius) else (radius[i] if isinstance(radius, (list, tuple)) else radius)
            cu.append(2 * math.pi * r / TILE / sides)
        bm.faces.ensure_lookup_table()
        idx = n0
        for i in range(n - 1):
            v0, v1 = s[i] / TILE, s[i + 1] / TILE
            for k in range(sides):
                f = bm.faces[idx]
                idx += 1
                for lp, (kk, ii, vv) in zip(f.loops, ((k, i, v0), (k + 1, i, v0), (k + 1, i + 1, v1), (k, i + 1, v1))):
                    lp[uv].uv = (kk * cu[ii], vv)

    def blob(self, mat, c, r, sub=3, squash=1.0, amp=0.3, freq=1.0, seed=0, tint=None, jit=0.0, lump=0.0, lump_f=0.0):
        """Concept blob + spherical UVs into the 'mass' leaf atlas cell (one cell per blob, like the game canopy shells)."""
        bm = self._bm(mat)
        n0 = len(bm.faces)
        tmp = bmesh.new()
        bmesh.ops.create_icosphere(tmp, subdivisions=sub, radius=1.0)
        off = Vector((seed * 13.1, seed * 7.7, seed * 3.3))
        c = Vector(c)
        uv = bm.loops.layers.uv["uv"]
        vm = {}
        for v in tmp.verts:
            d = v.co.copy()
            p = d * freq * 2.0 + off
            k = 1.0 + amp * noise.noise(p)
            if lump:
                k += lump * (0.55 - noise.voronoi(d * lump_f + off)[0][0])
            q = d * (r * k)
            q.z *= squash
            vm[v.index] = (bm.verts.new(c + q), d)
        u0, v0, u1, v1 = LEAF_CELL
        for f in tmp.faces:
            try:
                nf = bm.faces.new([vm[v.index][0] for v in f.verts])
            except ValueError:
                continue
            us = []
            for v in f.verts:
                d = vm[v.index][1]
                us.append(math.atan2(d.y, d.x) / (2 * math.pi))
            for j in range(1, len(us)):
                while us[j] - us[0] > 0.5:
                    us[j] -= 1.0
                while us[j] - us[0] < -0.5:
                    us[j] += 1.0
            for j, (lp, v) in enumerate(zip(nf.loops, f.verts)):
                d = vm[v.index][1]
                lp[uv].uv = (u0 + (0.1 + 0.8 * (us[j] + 0.5)) * (u1 - u0), v0 + (0.1 + 0.8 * (d.z * 0.5 + 0.5)) * (v1 - v0))
        tmp.free()
        self._tint(bm, n0, jit, tint)


def game_puff(mb, rng, c, r, sub=3, kids=7, mat="leaf"):
    """cl_tree.puff with the same random draws, but kid blobs one subdivision lower (game triangle budget)."""
    mb.blob(mat, c, r, sub=sub, squash=0.6, amp=0.3, freq=0.9, seed=rng.random() * 50, lump=0.5, lump_f=2.4)
    for _ in range(kids):
        a = rng.uniform(0, 6.28)
        e = rng.uniform(-0.1, 1.2)
        p = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e) * 0.6)) * r * 0.85
        mb.blob(mat, c + p, r * rng.uniform(0.28, 0.45), sub=max(1, sub - 1), squash=0.7, amp=0.3, freq=1.0,
                seed=rng.random() * 50, lump=0.5, lump_f=2.4)


def plain_material(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    return m


# ------------------------------------------------------------------ recording wrappers
def v3(v):
    return [round(float(v[0]), 3), round(float(v[1]), 3), round(float(v[2]), 3)]


def install(K, cap):
    orig = {n: getattr(K, n) for n in ("arc_deck", "bridge", "spiral_ramp", "plaza", "house2", "round_house", "great_hall", "add_light")}

    def arc_deck(mb, c, r_in, r_out, a0, a1, z, thick=0.2, rng=None, rail_out=True, rail_in=False, lights=True):
        if not _ctx["plaza"]:
            RECORD["arcs"].append({"c": [round(c.x, 3), round(c.y, 3)], "r_in": round(r_in, 3), "r_out": round(r_out, 3),
                                   "a0": round(a0, 4), "a1": round(a1, 4), "z": round(z, 3), "top": round(z + thick / 2, 3),
                                   "rail_out": bool(rail_out), "rail_in": bool(rail_in)})
        return orig["arc_deck"](mb, c, r_in, r_out, a0, a1, z, thick, rng, rail_out, rail_in, lights)

    def bridge(mb, p0, p1, width=2.4, sag=1.2, tower_h=3.4, mid_h=1.15, rng=None):
        p0, p1 = Vector(p0), Vector(p1)
        rise = abs(p1.z - p0.z)
        if 0.0 < rise < 10.0:
            flat = Vector((p1.x - p0.x, p1.y - p0.y, 0.0))
            sag = 0.0
            if rise / flat.length > 0.45:
                p1 = p0 + flat.normalized() * (rise / 0.45) + Vector((0.0, 0.0, p1.z - p0.z))
        RECORD["bridges"].append({"p0": v3(p0), "p1": v3(p1), "width": width, "sag": round(sag, 3)})
        return orig["bridge"](mb, p0, p1, width, sag, tower_h, mid_h, rng)

    def spiral_ramp(mb, c_fn, R_fn, z0, z1, slope=1 / 6, width=3.4, a0=0.0, rng=None, rail=True, post_every=3.0, brace_to=None, direction=1):
        pts = orig["spiral_ramp"](mb, c_fn, R_fn, z0, z1, slope, width, a0, rng, rail, post_every, brace_to, direction)
        sl = math.atan(slope)
        steps = int(math.ceil((z0 - 0.2) / (0.9 * math.sin(sl))))
        zf = z0 - steps * 0.9 * math.sin(sl)
        af = a0
        for i in range(steps):
            z = zf + i * 0.9 * math.sin(sl)
            af -= direction * 0.9 * math.cos(sl) / (R_fn(z) + width / 2)
        foot = orig["spiral_ramp"](mb, c_fn, R_fn, zf, z0 - 0.45 * 0.9 * math.sin(sl), slope, width, af, rng, rail, post_every, None, direction)
        a_, b_ = foot[-1][0], pts[0][0]
        mb.box("plank", (a_ + b_) / 2, ((b_ - a_).length + 0.02, width, 0.16), basis=K.basis(a_, b_), jit=0.28)
        full = foot + pts
        RECORD["ramp"] = {"width": width, "pts": [[round(p.x, 3), round(p.y, 3), round(p.z, 3), round(a, 5), round(R, 3), round(c.x, 3), round(c.y, 3)]
                                                  for p, a, R, c in full], "plank_top": 0.08}
        return pts

    def plaza(mb, c, z, R=12.5, rng=None, rail_gap=None, lit=True):
        RECORD["plaza"] = {"c": [round(c.x, 3), round(c.y, 3)], "z": round(z, 3), "R": R, "top": round(z + 0.16, 3)}
        _ctx["plaza"] = True
        try:
            return orig["plaza"](mb, c, z, R, rng, rail_gap, lit)
        finally:
            _ctx["plaza"] = False

    def great_hall(mb, c, yaw, L=22.0, Wd=11.0, wall_h=5.5, lit=True, rng=None):
        RECORD["halls"].append({"c": v3(c), "yaw": round(yaw, 5), "L": L, "W": Wd, "wall_h": wall_h})
        return orig["great_hall"](mb, c, yaw, L, Wd, wall_h, lit, rng)

    def round_house(mb, c, r, h=3.4, rng=None, lit=True):
        RECORD["rounds"].append({"c": v3(c), "r": round(r, 3), "h": h})
        return orig["round_house"](mb, c, r, h, rng, lit)

    def add_light(p, color="#ff9a45", watts=120, radius=0.25):
        RECORD["lights"].append([round(p[0], 2), round(p[1], 2), round(p[2], 2), round(float(watts))])

    def house2(mb, c, yaw, w=8.0, d=6.6, h=3.3, floors=1, rng=None, open_door=0.0, lit=True, roof_mat="shingle", door_x=None):
        r_ = rng or random
        if door_x is None:
            st = r_.getstate()
            pre = r_.random()
            r_.setstate(st)
            dx = -w * 0.2 if pre < 0.5 else w * 0.2
        else:
            dx = door_x
        cv = Vector(c)
        if roof_mat == "shingle":
            roof_mat = ROOFS[int(abs(math.sin(cv.x * 12.9898 + cv.y * 78.233)) * 43758.5453) % len(ROOFS)]
        m = Matrix.Rotation(yaw, 3, "Z")
        opened = open_door > 0
        mb.skip = _hollow_filter(cv, m, w, d, h, dx) if opened else None
        try:
            top = orig["house2"](mb, c, yaw, w, d, h, floors, rng, open_door, lit, roof_mat, door_x)
        finally:
            mb.skip = None
        if opened:
            _hollow_walls(K, mb, cv, m, w, d, h, dx)
        RECORD["houses"].append({"c": v3(cv), "yaw": round(yaw, 5), "w": w, "d": d, "h": h, "floors": floors, "open": opened,
                                 "dx": round(dx, 3), "top": round(top, 3)})
        return top

    for n, f in (("arc_deck", arc_deck), ("bridge", bridge), ("spiral_ramp", spiral_ramp), ("plaza", plaza), ("house2", house2),
                 ("round_house", round_house), ("great_hall", great_hall), ("add_light", add_light)):
        setattr(K, n, f)


def merge_rails(rails):
    """Chains of collinear unit edges -> [(start, end)] runs."""
    ends = {}
    for r in rails:
        ends.setdefault((round(r[0], 2), round(r[1], 2), round(r[2], 2)), []).append(r)
    used, out = set(), []
    for i, r in enumerate(rails):
        if i in used:
            continue
        used.add(i)
        a, b = Vector(r[:3]), Vector(r[3:])
        d = (b - a).normalized()
        grown = True
        while grown:
            grown = False
            for j, s in enumerate(rails):
                if j in used:
                    continue
                s0, s1 = Vector(s[:3]), Vector(s[3:])
                if (s0 - b).length < 0.02 and (s1 - s0).normalized().dot(d) > 0.999:
                    b, grown = s1, True
                elif (s1 - b).length < 0.02 and (s0 - s1).normalized().dot(d) > 0.999:
                    b, grown = s0, True
                elif (s1 - a).length < 0.02 and (s1 - s0).normalized().dot(d) > 0.999:
                    a, grown = s0, True
                elif (s0 - a).length < 0.02 and (s0 - s1).normalized().dot(d) > 0.999:
                    a, grown = s1, True
                if grown:
                    used.add(j)
                    break
        out.append((tuple(a), tuple(b)))
    return out


def landing_free(e, c, tgt, tier):
    """A bridge may start at e (platform outer edge, centre c) only when the strip from e toward the trunk and the whole span to
    tgt are free of buildings, and the span leaves the platform outward."""
    d = Vector((c.x - e.x, c.y - e.y, 0.0)).normalized()
    sp = Vector((tgt.x - e.x, tgt.y - e.y, 0.0))
    if tier == 2 and sp.length > 1e-6 and sp.normalized().dot(-d) < 0.25:
        return False
    if sp.length > 1e-6 and tgt.xy.length > 1e-6 and (-sp.normalized()).dot(-Vector((tgt.x, tgt.y, 0.0)).normalized()) < (0.55 if tier == 2 else 0.3):
        return False
    pts = [Vector((e.x, e.y, 0.0)) + d * (1.4 * k) for k in range(13)]
    pts += [Vector((e.x, e.y, 0.0)) + sp * (i / max(2, int(sp.length / 1.5))) for i in range(1, max(2, int(sp.length / 1.5)))]
    r_e = math.hypot(e.x - c.x, e.y - c.y)
    for q in pts[13:]:
        if math.hypot(q.x - e.x, q.y - e.y) > 3.0 and math.hypot(q.x - c.x, q.y - c.y) < r_e + 1.5:
            return False
    for q in pts:
        for h in RECORD["houses"]:
            if abs(h["c"][2] - e.z) > 3.0:
                continue
            lx, ly = _local(q, h["c"], h["yaw"])
            if abs(lx) < h["w"] / 2 + LAND_MARGIN and abs(ly) < h["d"] / 2 + LAND_MARGIN:
                return False
        for h in RECORD["halls"]:
            if abs(h["c"][2] - e.z) > 3.0:
                continue
            lx, ly = _local(q, h["c"], h["yaw"])
            if abs(lx) < h["L"] / 2 + LAND_MARGIN and abs(ly) < h["W"] / 2 + LAND_MARGIN:
                return False
        for h in RECORD["rounds"]:
            if abs(h["c"][2] - e.z) <= 3.0 and math.hypot(q.x - h["c"][0], q.y - h["c"][1]) < h["r"] + LAND_MARGIN:
                return False
    return True


def _local(q, c, yaw):
    dx, dy = q.x - c[0], q.y - c[1]
    return dx * math.cos(yaw) + dy * math.sin(yaw), -dx * math.sin(yaw) + dy * math.cos(yaw)


def _hollow_filter(c, m, w, d, h, dx):
    inv = m.inverted()

    def skip(mat, cc, s):
        if mat == "plaster" and abs(s[0] - (w - 0.2)) < 1e-4 and abs(s[1] - (d - 0.2)) < 1e-4 and abs(s[2] - h) < 1e-4:
            return True
        if mat == "glow_window" and abs(s[0] - 1.4) < 1e-4 and abs(s[2] - 2.4) < 1e-4:
            return True
        if mat == "beam":
            lc = inv @ (Vector(cc) - c)
            if abs(lc.y + d / 2 + 0.02) < 1e-3 and abs(s[0] - w) < 1e-4 and abs(s[1] - 0.2) < 1e-4:
                return True
            if abs(lc.y + d / 2) < 1e-3 and abs(s[0] - 0.16) < 1e-4 and abs(lc.x - dx) < 1.0 and lc.z < h:
                return True
        return False
    return skip


def _hollow_walls(K, mb, c, m, w, d, h, dx):
    """Plaster shell with the doorway cut out (door 1.4 x 2.4 m at dx on the front face), floor and ceiling."""
    def W(x, y, z):
        return c + m @ Vector((x, y, z))
    t = 0.3
    yf = -(d / 2 - t / 2)
    mb.box("plaster", W(0, d / 2 - t / 2, h / 2), (w - 0.2, t, h), basis=m, jit=0.08)
    for sx in (-1, 1):
        mb.box("plaster", W(sx * (w / 2 - t / 2), 0, h / 2), (t, d - 0.2, h), basis=m, jit=0.08)
    x0, x1 = -(w / 2 - 0.1), (w / 2 - 0.1)
    for a, b in ((x0, dx - 0.7), (dx + 0.7, x1)):
        if b - a > 0.05:
            mb.box("plaster", W((a + b) / 2, yf, h / 2), (b - a, t, h), basis=m, jit=0.08)
            mb.box("beam", W((a + b) / 2, -d / 2 - 0.02, h * 0.5), (b - a, 0.2, 0.15), basis=m)
    mb.box("plaster", W(dx, yf, 2.4 + (h - 2.4) / 2), (1.4, t, h - 2.4), basis=m, jit=0.08)
    mb.box("plank_dark", W(0, 0, 0.03), (w - 0.5, d - 0.5, 0.06), basis=m, jit=0.2)
    mb.box("plank_dark", W(0, 0, h - 0.06), (w - 0.3, d - 0.3, 0.12), basis=m, jit=0.1)
    mb.box("beam", W(0, 0, h - 0.2), (0.22, d - 0.3, 0.22), basis=m)
    K.lantern(mb, W(0, 0, h - 0.7), light=False, size=0.8)


# ------------------------------------------------------------------ mesh arrays and export
def read(obj):
    me = obj.data
    V, L, P = len(me.vertices), len(me.loops), len(me.polygons)
    co = np.empty(V * 3, np.float32)
    me.vertices.foreach_get("co", co)
    lv = np.empty(L, np.int32)
    me.loops.foreach_get("vertex_index", lv)
    ps = np.empty(P, np.int32)
    pt = np.empty(P, np.int32)
    me.polygons.foreach_get("loop_start", ps)
    me.polygons.foreach_get("loop_total", pt)
    cen = np.empty(P * 3, np.float32)
    me.polygons.foreach_get("center", cen)
    uv = np.empty(L * 2, np.float32)
    me.uv_layers["uv"].data.foreach_get("uv", uv)
    col = np.empty(L * 4, np.float32)
    me.color_attributes["col"].data.foreach_get("color", col)
    cn = np.empty(L * 3, np.float32)
    me.corner_normals.foreach_get("vector", cn)
    return {"co": co.reshape(-1, 3), "lv": lv, "ps": ps, "pt": pt, "cen": cen.reshape(-1, 3), "uv": uv.reshape(-1, 2),
            "col": col.reshape(-1, 4), "cn": cn.reshape(-1, 3), "mat": me.materials[0].name}


def hash3(p):
    return (np.sin(p[:, 0] * 12.9898 + p[:, 1] * 78.233 + p[:, 2] * 37.719) * 43758.5453) % 1.0


def recolor(src, final, hex_, emit, pos):
    """New per-loop colour for one source mesh. Bark: R = AO, G = moss, B = variation (forest_bark.gdshader); shell: R = value,
    G = hue; everything else: base colour x the concept tint jitter (emission strength folded into the colour)."""
    col, nz = src["col"].copy(), src["cn"][:, 2]
    h = hash3(pos)
    if final == "forest_bark_furrow":
        up = np.clip(nz, 0, 1)
        z = np.clip(pos[:, 2], 0, None)
        col[:, 0] = 0.72 + 0.28 * np.clip(nz * 0.5 + 0.5, 0, 1)
        col[:, 1] = np.clip(0.34 + 0.4 * up + 0.3 * np.exp(-z / 14.0) - 0.12 * (1 - h), 0, 1)
        col[:, 2] = h
        col[:, 3] = 1.0
    elif final == "forest_shell":
        col[:, 0] = np.clip(0.5 + 0.4 * np.clip(nz * 0.5 + 0.5, 0, 1) + 0.12 * (h - 0.5), 0, 1)
        col[:, 1] = np.clip(0.2 + 0.5 * h, 0, 1)
        col[:, 2] = 0.5
        col[:, 3] = 1.0
    else:
        base = lin(hex_) * (emit if emit else 1.0)
        col[:, :3] = np.clip(col[:, :3], 0, 1.4) * base[:3]
        col[:, 3] = 1.0
    return col


def metric_uv(p0, p1, p2, tot, pos_loop, final):
    """World-scale UVs (UV_TILE m per texture tile). Wood and metal: u along the longest edge (grain along the board / beam);
    plaster and roof: u horizontal, v up the wall / slope. Each polygon gets a hashed offset so tiles do not repeat visibly."""
    e1, e2 = p1 - p0, p2 - p1
    n = np.cross(e1, e2)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    if final in ("capital_plaster", "capital_roof"):
        u = np.cross(np.array([0, 0, 1.0], np.float32), n)
        flat = np.linalg.norm(u, axis=1) < 1e-3
        u[flat] = (1.0, 0.0, 0.0)
    else:
        long1 = (e1 ** 2).sum(1) >= (e2 ** 2).sum(1)
        u = np.where(long1[:, None], e1, e2)
    u /= np.maximum(np.linalg.norm(u, axis=1, keepdims=True), 1e-9)
    v = np.cross(n, u)
    ru, rv = np.repeat(u, tot, 0), np.repeat(v, tot, 0)
    rp = np.repeat(p0, tot, 0)
    off = np.repeat(hash3(p0), tot)
    d = pos_loop - rp
    return np.stack([(d * ru).sum(1) / UV_TILE + off * 7.31, (d * rv).sum(1) / UV_TILE + off * 3.77], 1).astype(np.float32)


def group_arrays(sources, label_fn, shift, acc):
    """{(label, final material): arrays} from the source meshes, polygons split by label_fn(centres) -> labels."""
    for src in sources:
        final, hex_, emit = MATS[src["mat"]]
        labels = label_fn(src["cen"], final)
        for lab in np.unique(labels):
            sel = np.nonzero(labels == lab)[0]
            tot = src["pt"][sel]
            st = src["ps"][sel]
            nloop = int(tot.sum())
            off = np.repeat(np.cumsum(tot) - tot, tot)
            li = np.arange(nloop) - off + np.repeat(st, tot)
            used, inv = np.unique(src["lv"][li], return_inverse=True)
            co = src["co"][used] - np.asarray(shift(lab), np.float32)
            pos_loop = src["co"][src["lv"][li]]
            col = recolor({"col": src["col"][li], "cn": src["cn"][li]}, final, hex_, emit, pos_loop)
            uv_loop = src["uv"][li]
            if final in TEXTURED:
                uv_loop = metric_uv(src["co"][src["lv"][st]], src["co"][src["lv"][st + 1]], src["co"][src["lv"][st + 2]], tot,
                                    pos_loop, final)
            a = acc.setdefault((lab, final), {"co": [], "lv": [], "pt": [], "uv": [], "col": [], "n": 0})
            a["co"].append(co)
            a["lv"].append(inv.astype(np.int32) + a["n"])
            a["n"] += len(used)
            a["pt"].append(tot)
            a["uv"].append(uv_loop)
            a["col"].append(col)
    return acc


def make_objects(acc, label, name_prefix):
    objs = []
    tris = 0
    for (lab, final), a in acc.items():
        if lab != label:
            continue
        co = np.concatenate(a["co"])
        lv = np.concatenate(a["lv"])
        pt = np.concatenate(a["pt"]).astype(np.int32)
        ps = (np.cumsum(pt) - pt).astype(np.int32)
        me = bpy.data.meshes.new(f"{name_prefix}_{final}")
        me.vertices.add(len(co))
        me.loops.add(len(lv))
        me.polygons.add(len(pt))
        me.vertices.foreach_set("co", co.ravel())
        me.loops.foreach_set("vertex_index", lv)
        me.polygons.foreach_set("loop_start", ps)
        me.polygons.foreach_set("loop_total", pt)
        me.polygons.foreach_set("use_smooth", np.ones(len(pt), bool))
        me.update(calc_edges=True)
        uvl = me.uv_layers.new(name="UVMap")
        uvl.data.foreach_set("uv", np.concatenate(a["uv"]).ravel())
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        ca.data.foreach_set("color", np.concatenate(a["col"]).ravel())
        me.materials.append(plain_material(final))
        if int(pt.max()) > 4:
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
            bm.to_mesh(me)
            bm.free()
        o = bpy.data.objects.new(f"{name_prefix}_{final}", me)
        bpy.context.scene.collection.objects.link(o)
        objs.append(o)
        tris += int(np.maximum(pt - 2, 0).sum())
    return objs, tris


SAT_LOD0 = {"forest_bark_furrow": 0.22, "forest_shell": 0.36, "capital_wood": 0.34}
SAT_LOD1_DROP = ("capital_cloth", "capital_roof", "capital_plaster")
SAT_LOD1 = {"forest_bark_furrow": 0.05, "forest_shell": 0.14, "capital_wood": 0.06, "capital_metal": 0.2}


def decimate(objs, ratios):
    """Collapse-decimate each object by the ratio of its material (a satellite tree is only seen from far away); returns the triangle count."""
    dg = bpy.context.evaluated_depsgraph_get()
    tris = 0
    for o in objs:
        r = ratios.get(o.data.materials[0].name, 1.0)
        if r < 1.0:
            m = o.modifiers.new("dec", "DECIMATE")
            m.ratio = r
            m.use_collapse_triangulate = True
            dg.update()
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
            old = o.data
            o.modifiers.remove(m)
            o.data = me
            me.name = old.name
            bpy.data.meshes.remove(old)
        tris += sum(len(p.vertices) - 2 for p in o.data.polygons)
    return tris


def export(objs, path, tangents):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_yup=True, export_apply=False, use_selection=True,
                              export_animations=False, export_tangents=tangents, export_vertex_color="NAME",
                              export_vertex_color_name="Col", export_all_vertex_colors=False, export_image_format="NONE")
    for o in objs:
        me = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(me)


def tree_record(T, loc, name, root_w=0.2):
    bands, z = [], -0.5
    while z < T.H:
        z1 = min(z + 4.0, T.H)
        zm = (z + z1) / 2
        a = T.ax(zm)
        e = math.exp(-max(zm, 0) / T.hf * 1.25)
        bands.append([round(z, 2), round(z1, 2), round(loc.x + a.x, 2), round(loc.y + a.y, 2), round(T.rt(max(z, 0)) * (1 + 0.3 * e) * 1.06, 2)])
        z = z1
    r0 = T.rt(0)
    lobes = []
    for ang in T.root_ang:
        for k in (1.7, 2.4, 3.1):
            dist = r0 * k
            lobes.append([round(loc.x + math.cos(ang) * dist, 2), round(loc.y + math.sin(ang) * dist, 2), round(max(1.2, 0.2 * dist), 2),
                          round(max(1.2, 4.2 - 0.11 * dist), 2)])
    return {"name": name, "H": T.H, "bands": bands, "lobes": lobes}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--record", required=True)
    ap.add_argument("--no-export", action="store_true")
    ap.add_argument("--only-sat", action="store_true", help="export only the satellite GLBs (and their _lod1 variants)")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    hc.reset_scene()
    cl_core.MB = GameMB
    cl_core.MAT = plain_material
    import cl_tree
    import cl_city as K
    import cl_capital as cap
    cl_tree.puff = game_puff
    cl_tree.MB = GameMB
    cap.MB = GameMB
    make_tree = cap.make_tree
    cap.make_tree = lambda *args, **kw: make_tree(*args, **{**kw, "kids": KIDS})
    install(K, cap)
    cap.PAD_HOUSE_X = 0.9

    def ring_station(mb, c, z, r_in, r_out, rng, houses=2, lit=True):
        """cl_capital.ring_station with the houses turned 100 degrees away from the bridge to the capital (the concept puts a
        house across the whole ring where the bridge lands)."""
        a_dir = math.atan2(-c.y, -c.x)
        K.arc_deck(mb, c, r_in, r_out, a_dir + math.pi + 0.05, a_dir + 3 * math.pi - 0.05, z, rng=rng)
        for k in range(houses):
            a = a_dir + (1.75 if k == 0 else -1.75) + rng.uniform(-0.1, 0.1)
            rho = r_out - 0.25 - 1.9
            K.house2(mb, (c.x + math.cos(a) * rho, c.y + math.sin(a) * rho, z + 0.1), a - math.pi / 2, 6.4, 3.8, 3.1, 1, rng, open_door=0.8, lit=lit)
        for a in (0.0, 2.1, 4.2):
            K.lamp_post(mb, (c.x + math.cos(a) * (r_out - 0.6), c.y + math.sin(a) * (r_out - 0.6), z + 0.1), watts=100)
    cap.ring_station = ring_station
    Guard.cap = cap
    cap.PAD_DROP = lambda i: i in DROP_PADS
    cap.BRIDGE_OK = lambda e, c, tgt, tier: tier == 0 or landing_free(e, c, tgt, tier)
    cap.PAD_HOOK = lambda pc, yaw, pw, pd: RECORD["pads"].append({"c": v3(pc), "yaw": round(yaw, 5), "pw": pw, "pd": pd})
    roads = [math.radians(v) for v in (-86.0, -25.5, 159.0)]
    cap.GROUND_KEEPOUT = lambda x, y: any(abs(math.atan2(math.sin(math.atan2(y, x) - r), math.cos(math.atan2(y, x) - r))) < 0.2 for r in roads)

    T, objs, mb, pts, arcs_info, sats, info = cap.build_capital((0.0, 0.0, 0.0), seed=SEED, leaf_sub=LEAF_SUB)
    loc = Vector((0.0, 0.0, 0.0))
    RECORD["trees"].append(tree_record(T, loc, "main"))
    sat_pos = []
    for i, (S, sp) in enumerate(sats):
        RECORD["trees"].append(dict(tree_record(S, sp, f"sat{i + 1}"), pos=[round(sp.x, 3), round(sp.y, 3)]))
        sat_pos.append(np.array([sp.x, sp.y], np.float32))

    from hae import forest_capital_part as part
    rails = []
    part.build(json.loads(json.dumps(RECORD)), rails)
    erm = GameMB(SEED + 5)
    for ra, rb in merge_rails(rails):
        K.rail_run(erm, Vector(ra), Vector(rb))
    objs = list(objs) + erm.build("endrails")
    print(f"[hae] {len(rails)} rail edges without a concept railing -> {len(merge_rails(rails))} drawn runs")

    city = [read(o) for o in objs]
    main_src = [read(o) for o in T.objs]
    sat_src = [[read(o) for o in S.objs] for S, _ in sats]

    def city_label(cen, final):
        lab = np.full(len(cen), "", dtype=object)
        done = np.zeros(len(cen), bool)
        for i, sp in enumerate(sat_pos):
            near = (np.hypot(cen[:, 0] - sp[0], cen[:, 1] - sp[1]) < SAT_AT) & ~done
            lab[near] = f"sat{i + 1}"
            done |= near
        band = np.digitize(cen[:, 2], BANDS)
        sector = np.clip(((np.arctan2(cen[:, 1], cen[:, 0]) + math.pi) / (math.pi / 2)).astype(int), 0, 3)
        for b in range(5):
            for s in range(4):
                m = ~done & (band == b) & (sector == s)
                lab[m] = f"c{b}{s}"
        return lab

    def shift_city(lab):
        return (sat_pos[int(lab[3]) - 1][0], sat_pos[int(lab[3]) - 1][1], 0.0) if lab.startswith("sat") else (0.0, 0.0, 0.0)

    acc = {}
    group_arrays(city, city_label, shift_city, acc)
    for i, ssrc in enumerate(sat_src):
        group_arrays(ssrc, lambda cen, f, i=i: np.full(len(cen), f"sat{i + 1}", dtype=object),
                     lambda lab, i=i: (sat_pos[i][0], sat_pos[i][1], 0.0), acc)
    group_arrays(main_src, lambda cen, f: np.full(len(cen), "canopy" if f == "forest_shell" else "trunk", dtype=object),
                 lambda lab: (0.0, 0.0, 0.0), acc)
    total = 0
    for lab in sorted({lab for lab, _ in acc}):
        gid = f"capital_{lab}"
        objs_g, tris = make_objects(acc, lab, gid)
        if not objs_g:
            continue
        if lab.startswith("sat"):
            tris = decimate(objs_g, SAT_LOD0)
            if not a.no_export:
                lod_objs, lod_tris = make_objects(acc, lab, gid + "_lod1")
                for o in [o for o in lod_objs if o.data.materials[0].name in SAT_LOD1_DROP]:
                    lod_objs.remove(o)
                    bpy.data.objects.remove(o)
                lod_tris = decimate(lod_objs, SAT_LOD1)
                export(lod_objs, out / f"prop_{gid}_lod1.glb", tangents=True)
                print(f"[hae] {gid}_lod1 tris {lod_tris}")
        elif a.only_sat:
            for o in objs_g:
                bpy.data.objects.remove(o)
            continue
        if not a.no_export:
            export(objs_g, out / f"prop_{gid}.glb", tangents=True)
        else:
            for o in objs_g:
                bpy.data.objects.remove(o)
        pos = [0.0, 0.0]
        if lab.startswith("sat"):
            sp = sat_pos[int(lab[3:]) - 1]
            pos = [round(float(sp[0]), 3), round(float(sp[1]), 3)]
        RECORD["glbs"].append({"id": gid, "pos": pos, "tris": tris})
        total += tris
        print(f"[hae] {gid} tris {tris}")
    print(f"[hae] capital total tris {total}")
    Path(a.record).write_text(json.dumps(RECORD))


main()
