"""Hero-fitted armor toolkit: measures the hero GLB, builds fitted shells / plates, transfers body weights
and exports one skinned armor GLB (designs live in hae/armor_sets.py).

Hero GLB (re-measured on every build): env HERO_GLB, else tools/blender/out_tmp/humanoid_base.glb (WIP
hero), else the committed client/assets/generated/characters/humanoid_base.glb. It is copied before import.

Fitting: rays are cast from a limb / torso / head axis outward against the body faces of one zone (faces
whose dominant bone is in the zone), the farthest hit within rmax is the body surface. Plates use a
dilated + blurred radius field (smooth, never inside the body); cloth stays closer to the measurement.
Weights: every vertex takes the barycentric bone weights of the nearest body face of its zone (what a
nearest-face-interpolated Data Transfer does), max 4, normalized; `rigid` blends a part towards its
average weights so plates stay stiff. Explicit weight functions override (tabard, cloak).
Cloak (chest GLBs): object "Cloak" skinned to its own armature "CloakRig" (bones Cloak_0..Cloak_3,
root at the upper back), authored in character model space; client follows UpperChest.
"""
import math
import os
import shutil
import tempfile
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc

from hae import common as c
from hae import humanoid as h

REPO = Path(__file__).resolve().parents[3]
HERO_WIP = REPO / "tools" / "blender" / "out_tmp" / "humanoid_base.glb"
HERO_COMMITTED = REPO / "client" / "assets" / "generated" / "characters" / "humanoid_base.glb"
DEFORM = {b[0] for b in h.BONES if b[4]}
TORSO = {"Hips", "Spine", "Chest", "UpperChest", "Neck", "LeftShoulder", "RightShoulder"}
SIDE = {"L": "Left", "R": "Right"}
CLOAK_BONES = 4
SKULL_TOP = 1.834


def hero_glb() -> Path:
    env = os.environ.get("HERO_GLB")
    if env:
        return Path(env)
    return HERO_WIP if HERO_WIP.exists() else HERO_COMMITTED


def zone_bones(zone: str) -> set:
    out = set()
    for z in zone.split("+"):
        name, _, sd = z.partition("_")
        s = SIDE.get(sd, "")
        out |= {
            "torso": TORSO, "hips": {"Hips", "Spine"}, "neck": {"Neck", "UpperChest"}, "head": {"Head"},
            "arm": {f"{s}UpperArm", f"{s}LowerArm"}, "upperarm": {f"{s}UpperArm", f"{s}Shoulder"},
            "forearm": {f"{s}LowerArm"}, "hand": {f"{s}Hand"}, "thigh": {f"{s}UpperLeg"},
            "leg": {f"{s}UpperLeg", f"{s}LowerLeg"}, "shin": {f"{s}LowerLeg"}, "foot": {f"{s}Foot", f"{s}Toes"},
            "legs": {"LeftUpperLeg", "RightUpperLeg"}, "all": DEFORM,
        }[name]
    return out


class Hero:
    """Rest-pose body samples of the hero GLB (all imported data is removed again)."""

    def __init__(self, path=None):
        src = Path(path or hero_glb())
        tmp = Path(tempfile.mkdtemp()) / "hero.glb"
        shutil.copy2(src, tmp)
        self.path = src
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(tmp))
        new = [o for o in bpy.data.objects if o not in before]
        arm = next(o for o in new if o.type == "ARMATURE")
        arm.data.pose_position = "REST"
        bpy.context.view_layer.update()
        self.bones = {b.name: (arm.matrix_world @ b.head_local, arm.matrix_world @ b.tail_local) for b in arm.data.bones}
        meshes = [o for o in new if o.type == "MESH" and o.vertex_groups]
        self.has_hair = any(o.name.lower().startswith("hair") for o in meshes)
        dg = bpy.context.evaluated_depsgraph_get()
        self.co, self.polys, self.w, self.top, self.hair = [], [], [], [], []
        for o in meshes:
            is_hair = o.name.lower().startswith("hair")
            names = {g.index: g.name for g in o.vertex_groups}
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            base = len(self.co)
            self.co += [ev.matrix_world @ v.co for v in me.vertices]
            for v in o.data.vertices:
                d = {names[g.group]: g.weight for g in v.groups if g.weight > 1e-4 and names[g.group] in DEFORM}
                self.w.append(d)
                self.top.append(max(d, key=d.get) if d else "Hips")
                self.hair.append(is_hair)
            self.polys += [tuple(base + i for i in p.vertices) for p in me.polygons]
            ev.to_mesh_clear()
        for o in new:
            bpy.data.objects.remove(o, do_unlink=True)
        for coll in (bpy.data.actions, bpy.data.meshes, bpy.data.armatures, bpy.data.materials, bpy.data.images):
            for d in list(coll):
                if d.users == 0 or coll is bpy.data.actions:
                    coll.remove(d)
        shutil.rmtree(tmp.parent, ignore_errors=True)
        self._bvh, self._sel = {}, {}
        print(f"[hae] hero={src.name} verts={len(self.co)} hair_node={self.has_hair}")

    def head(self, bone):
        return Vector(self.bones[bone][0])

    def bvh(self, zone):
        if zone not in self._bvh:
            bones = zone_bones(zone)
            sel = [i for i, p in enumerate(self.polys)
                   if any(self.top[v] in bones and not self.hair[v] for v in p)]
            self._sel[zone] = sel
            self._bvh[zone] = BVHTree.FromPolygons(self.co, [self.polys[i] for i in sel])
        return self._bvh[zone]

    def far(self, zone, o, d, rmax, gap=0.03):
        """Distance to the outermost body hit along the ray o + d*s (s <= rmax) before an empty gap longer
        than `gap` (the next separate body part); None = miss."""
        t = self.bvh(zone)
        d = Vector(d).normalized()
        p, s, best = Vector(o), 0.0, None
        for _ in range(16):
            loc, _n, _i, dist = t.ray_cast(p, d, rmax - s)
            if loc is None or (best is not None and dist > gap):
                break
            s += dist + 1e-4
            best = s
            p = loc + d * 1e-4
        return best

    def nearest(self, zone, p):
        return self.bvh(zone).find_nearest(Vector(p))

    def weights(self, zone, p):
        loc, _n, i, _d = self.nearest(zone, p)
        if loc is None:
            return {"Hips": 1.0}
        poly = self.polys[self._sel[zone][i]]
        acc = {}
        for v, k in zip(poly, poly_3d_calc([self.co[v] for v in poly], loc)):
            for b, x in self.w[v].items():
                acc[b] = acc.get(b, 0.0) + x * k
        return norm4(acc)

    def extent(self, zone, axis):
        """(min, max) of body vertex coordinate `axis` (0..2) in a zone."""
        bones = zone_bones(zone)
        vals = [self.co[i][axis] for i in range(len(self.co)) if self.top[i] in bones and not self.hair[i]]
        return min(vals), max(vals)


def norm4(acc):
    top = sorted(((b, x) for b, x in acc.items() if x > 1e-4), key=lambda kv: -kv[1])[:4]
    s = sum(x for _, x in top) or 1.0
    return {b: x / s for b, x in top}


def blend_w(a, b, k):
    acc = {n: a.get(n, 0.0) * (1 - k) for n in a}
    for n, x in b.items():
        acc[n] = acc.get(n, 0.0) + x * k
    return norm4(acc)


# ------------------------------------------------------------------ axes and radius fields

def frame(d, front=(0, -1, 0), mirror=False):
    """(axis, front, side) unit vectors; theta 0 = front, +90 deg = side (+X, or -X when mirrored)."""
    d = Vector(d).normalized()
    f = Vector(front)
    f = f - d * d.dot(f)
    if f.length < 1e-4:
        f = Vector((0, 0, 1)) - d * d.z
    f.normalize()
    s = d.cross(f)
    return d, f, (-s if mirror else s)


class Axis:
    """Polyline axis with arc-length parameter t in 0..1 and smoothed directions at the joints."""

    def __init__(self, pts, front=(0, -1, 0), mirror=False, blend=0.06):
        self.p = [Vector(q) for q in pts]
        self.seg = [(b - a).length for a, b in zip(self.p, self.p[1:])]
        self.L = sum(self.seg)
        self.front, self.mirror, self.blend = Vector(front), mirror, blend

    def at(self, t):
        s = max(0.0, min(1.0, t)) * self.L
        for i, ln in enumerate(self.seg):
            if s <= ln + 1e-9 or i == len(self.seg) - 1:
                k = s / ln if ln else 0.0
                return self.p[i].lerp(self.p[i + 1], min(k, 1.0)), self.dir(t)
            s -= ln
        return self.p[-1], self.dir(t)

    def _segdir(self, s):
        for i, ln in enumerate(self.seg):
            if s <= ln or i == len(self.seg) - 1:
                return (self.p[i + 1] - self.p[i]).normalized()
            s -= ln

    def dir(self, t):
        s = max(0.0, min(1.0, t)) * self.L
        b = self.blend * self.L
        d = self._segdir(max(0.0, s - b)) + self._segdir(s) * 2 + self._segdir(min(self.L, s + b))
        return d.normalized()

    def frame(self, t):
        return frame(self.dir(t), self.front, self.mirror)


def fill(R):
    """Replace None entries of a 2D radius list by row / column interpolation (rows wrap in theta)."""
    rows, cols = len(R), len(R[0])
    for i in range(rows):
        ok = [j for j in range(cols) if R[i][j] is not None]
        if not ok:
            continue
        for j in range(cols):
            if R[i][j] is None:
                R[i][j] = min(((abs(j - k), R[i][k]) for k in ok))[1]
    for j in range(cols):
        ok = [i for i in range(rows) if R[i][j] is not None]
        for i in range(rows):
            if R[i][j] is None:
                R[i][j] = min(((abs(i - k), R[k][j]) for k in ok))[1] if ok else 0.05
    return R


def smooth(R, di=1, dj=1, passes=2, wrap=True):
    """Plate field: max-filter (di rows, dj columns) then box blur, so plates are smooth and never sink."""
    rows, cols = len(R), len(R[0])

    def get(i, j):
        i = min(max(i, 0), rows - 1)
        j = j % cols if wrap else min(max(j, 0), cols - 1)
        return R[i][j]
    R = [[max(get(i + a, j + b) for a in range(-di, di + 1) for b in range(-dj, dj + 1)) for j in range(cols)]
         for i in range(rows)]
    for _ in range(passes):
        R = [[(get(i, j) * 4 + get(i - 1, j) + get(i + 1, j) + get(i, j - 1) + get(i, j + 1)) / 8 for j in range(cols)]
             for i in range(rows)]
    return R


def radial_field(hero, zone, axis, ts, thetas, rmax=0.35, inset=0.0):
    """Measured body radius R[t][theta] around an Axis."""
    R = []
    for t in ts:
        p, _ = axis.at(t)
        d, f, s = axis.frame(t)
        row = []
        for th in thetas:
            v = f * math.cos(th) + s * math.sin(th)
            r = hero.far(zone, p - v * inset, v, rmax + inset)
            row.append(None if r is None else r - inset)
        R.append(row)
    return fill(R)


def grid_points(axis, ts, thetas, R, off):
    """Points axis(t) + dir(theta) * (R + off(t, theta)); off may be a number or callable(i, j, t, th)."""
    P, ctr = [], []
    for i, t in enumerate(ts):
        p, _ = axis.at(t)
        d, f, s = axis.frame(t)
        row = []
        for j, th in enumerate(thetas):
            v = f * math.cos(th) + s * math.sin(th)
            o = off(i, j, t, th) if callable(off) else off
            row.append(p + v * (R[i][j] + o))
        P.append(row)
        ctr.append(p)
    return P, ctr


def lin(a, b, n):
    return [a + (b - a) * k / (n - 1) for k in range(n)]


def gauss(x, w):
    return math.exp(-(x / w) ** 2)


# ------------------------------------------------------------------ mesh primitives (no bone weights; see part())

def wv(mb, pos, col):
    v = mb.bm.verts.new(Vector(pos))
    mb.colors[v] = c.rgba(col) if isinstance(col, str) else col
    return v


def face(mb, verts, hint):
    """New face oriented so its normal agrees with `hint` (outward direction)."""
    f = mb.bm.faces.new(verts)
    f.normal_update()
    if f.normal.dot(hint) < 0:
        f.normal_flip()
    return f


def surface(mb, P, C, wrap=False, thick=0.0, lip=None, ctr=None, inner_col=None, cap=(False, False)):
    """Grid surface P[row][col] (Vectors) with colours C (hex grid, row list or single hex). thick > 0 adds an
    inner layer offset along -normal and closing walls (a slab); lip=k keeps only k inner rows at each row
    end (open tubes). ctr[row] = axis point used to orient normals outward. cap closes row ends with a fan."""
    rows, cols = len(P), len(P[0])
    if ctr is None:
        ctr = [sum(r, Vector()) / len(r) for r in P]
    col = (lambda i, j: C) if isinstance(C, str) else (
        (lambda i, j: C[i]) if isinstance(C[0], str) else (lambda i, j: C[i][j]))
    N = []
    for i in range(rows):
        row = []
        for j in range(cols):
            a = P[min(i + 1, rows - 1)][j] - P[max(i - 1, 0)][j]
            jn, jp = ((j + 1) % cols, (j - 1) % cols) if wrap else (min(j + 1, cols - 1), max(j - 1, 0))
            b = P[i][jn] - P[i][jp]
            n = a.cross(b)
            if n.length < 1e-9:
                n = P[i][j] - ctr[i]
            n.normalize()
            if n.dot(P[i][j] - ctr[i]) < 0:
                n = -n
            row.append(n)
        N.append(row)
    O = [[wv(mb, P[i][j], col(i, j)) for j in range(cols)] for i in range(rows)]
    jr = range(cols) if wrap else range(cols - 1)
    for i in range(rows - 1):
        for j in jr:
            k = (j + 1) % cols
            face(mb, (O[i][j], O[i][k], O[i + 1][k], O[i + 1][j]), N[i][j] + N[i + 1][k])
    for end, i in ((cap[0], 0), (cap[1], rows - 1)):
        if end:
            pole = wv(mb, sum(P[i], Vector()) / cols, col(i, 0))
            d = (sum(P[i], Vector()) / cols - sum(P[1 if i == 0 else rows - 2], Vector()) / cols)
            for j in jr:
                face(mb, (O[i][j], O[i][(j + 1) % cols], pole), d)
    if thick <= 0:
        return O
    icol = inner_col or None
    keep = [i for i in range(rows) if lip is None or i < lip or i >= rows - lip]
    I = {i: [wv(mb, P[i][j] - N[i][j] * thick, icol or col(i, j)) for j in range(cols)] for i in keep}
    for i in range(rows - 1):
        if i in I and i + 1 in I:
            for j in jr:
                k = (j + 1) % cols
                face(mb, (I[i][j], I[i][k], I[i + 1][k], I[i + 1][j]), -(N[i][j] + N[i + 1][k]))
    mid = sum((p for r in P for p in r), Vector()) / (rows * cols)
    for i, nb in ((0, 1), (rows - 1, rows - 2)):
        if cap[0 if i == 0 else 1]:
            continue
        for j in jr:
            k = (j + 1) % cols
            hint = (P[i][j] - P[nb][j]) if rows > 1 else (P[i][j] - mid)
            face(mb, (O[i][j], O[i][k], I[i][k], I[i][j]), hint)
    if not wrap:
        for j, nb in ((0, 1), (cols - 1, cols - 2)):
            for i in range(rows - 1):
                if i in I and i + 1 in I:
                    face(mb, (O[i][j], O[i + 1][j], I[i + 1][j], I[i][j]), P[i][j] - P[i][nb])
    return O


def sweep(mb, path, radii, n, col, up=None, closed=False):
    """Elliptic tube along a polyline (rx along `up` x tangent ... ry across); radii (rx, ry) per point or one.
    Open ends are capped; closed=True makes a ring."""
    path = [Vector(p) for p in path]
    m = len(path)
    radii = radii if isinstance(radii, list) else [radii] * m
    cols = col if isinstance(col, list) else [col] * m
    rows = []
    for i, p in enumerate(path):
        if closed:
            d = (path[(i + 1) % m] - path[(i - 1) % m]).normalized()
        else:
            d = (path[min(i + 1, m - 1)] - path[max(i - 1, 0)]).normalized()
        ref = Vector(up) if up is not None else (Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((0, 1, 0)))
        u = (ref - d * d.dot(ref))
        u = u.normalized() if u.length > 1e-6 else d.orthogonal().normalized()
        v = d.cross(u)
        rx, ry = radii[i]
        rows.append([p + u * (rx * math.cos(2 * math.pi * k / n)) + v * (ry * math.sin(2 * math.pi * k / n))
                     for k in range(n)])
    P = rows + ([rows[0]] if closed else [])
    O = [[wv(mb, q, cols[min(i, m - 1)]) for q in r] for i, r in enumerate(P)]
    if closed:
        O[-1] = O[0]
    for i in range(len(O) - 1):
        for k in range(n):
            q = (k + 1) % n
            ctr = (path[i % m] + path[(i + 1) % m]) / 2
            face(mb, (O[i][k], O[i][q], O[i + 1][q], O[i + 1][k]), (P[i][k] + P[i + 1][q]) / 2 - ctr)
    if not closed:
        for i, nb in ((0, 1), (m - 1, m - 2)):
            pole = wv(mb, path[i], cols[i])
            for k in range(n):
                face(mb, (O[i][k], O[i][(k + 1) % n], pole), path[i] - path[nb])


def ell(mb, ctr, r, n, rings, col, axis=None):
    """Ellipsoid; axis = (u, v, w) local unit vectors (default world XYZ)."""
    u, v, w = (Vector(a) for a in (axis or ((1, 0, 0), (0, 1, 0), (0, 0, 1))))
    ctr = Vector(ctr)
    P = []
    for k in range(1, rings):
        a = math.pi * k / rings
        P.append([ctr + u * (r[0] * math.sin(a) * math.cos(2 * math.pi * j / n)) + v * (
            r[1] * math.sin(a) * math.sin(2 * math.pi * j / n)) - w * (r[2] * math.cos(a)) for j in range(n)])
    O = [[wv(mb, q, col) for q in row] for row in P]
    for i in range(len(O) - 1):
        for j in range(n):
            q = (j + 1) % n
            face(mb, (O[i][j], O[i][q], O[i + 1][q], O[i + 1][j]), P[i][j] - ctr)
    for row, pos in ((O[0], ctr - w * r[2]), (O[-1], ctr + w * r[2])):
        pole = wv(mb, pos, col)
        for j in range(n):
            face(mb, (row[j], row[(j + 1) % n], pole), pos - ctr)


def stud(mb, p, nrm, r, col, n=5):
    """Rivet / stud: low dome on a surface point with normal nrm."""
    nrm = Vector(nrm).normalized()
    u = nrm.orthogonal().normalized()
    v = nrm.cross(u)
    ell(mb, Vector(p) + nrm * (r * 0.15), (r, r, r * 0.55), n, 2, col, (u, v, nrm))


def prism(mb, pts, origin, ex, ey, thick, col, bulge=0.0):
    """Flat plate from an outline in the (ex, ey) plane, extruded +-thick/2 along ex x ey; bulge raises the
    outer face centre (pillowed plate)."""
    o, ex, ey = Vector(origin), Vector(ex).normalized(), Vector(ey).normalized()
    ez = ex.cross(ey).normalized()
    cx = sum(x for x, _ in pts) / len(pts)
    cy = sum(y for _, y in pts) / len(pts)
    ctr = o + ex * cx + ey * cy
    top = [wv(mb, o + ex * x + ey * y + ez * (thick / 2), col) for x, y in pts]
    bot = [wv(mb, o + ex * x + ey * y - ez * (thick / 2), col) for x, y in pts]
    if bulge:
        mid = wv(mb, ctr + ez * (thick / 2 + bulge), col)
        for i in range(len(pts)):
            face(mb, (top[i], top[(i + 1) % len(pts)], mid), ez)
    else:
        face(mb, top, ez)
    face(mb, bot, -ez)
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        face(mb, (top[i], bot[i], bot[j], top[j]), (top[i].co + top[j].co) / 2 - ctr)


def bar(mb, a, b, w, col, nrm=None):
    """Thin flat strip a->b lying on a surface with normal nrm (stitch line, rune stroke, engraving)."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    nrm = Vector(nrm) if nrm is not None else d.orthogonal()
    sweep(mb, [a, b], (w * 0.5, w), 4, col, up=nrm)


GLYPHS = [
    (((0, 0), (0, 1)), ((0, .55), (.5, .95))),
    (((0, 0), (0, 1)), ((0, 1), (.5, .7)), ((.5, .7), (0, .4))),
    (((0, 0), (.5, 1)), ((.5, 0), (0, 1))),
    (((.25, 0), (.25, 1)), ((0, .75), (.5, .35))),
    (((0, 0), (0, 1)), ((.5, 0), (.5, 1)), ((0, .65), (.5, .35))),
    (((.25, 0), (.25, 1)), ((.25, .5), (0, .8)), ((.25, .5), (.5, .8))),
]


def rune(mb, origin, ex, ey, glyph, hgt, w, col):
    o, ex, ey = Vector(origin), Vector(ex), Vector(ey)
    nrm = ex.cross(ey)
    for (x0, y0), (x1, y1) in GLYPHS[glyph % len(GLYPHS)]:
        bar(mb, o + ex * ((x0 - .25) * hgt) + ey * ((y0 - .5) * hgt), o + ex * ((x1 - .25) * hgt) + ey * ((y1 - .5) * hgt),
            w, col, nrm)


def on_surface(P, i, j):
    """(point, normal, tangent_row, tangent_col) of grid vertex i, j (Vectors, normal by cross product)."""
    rows, cols = len(P), len(P[0])
    a = P[min(i + 1, rows - 1)][j] - P[max(i - 1, 0)][j]
    b = P[i][(j + 1) % cols] - P[i][(j - 1) % cols]
    return P[i][j], a.cross(b).normalized(), a.normalized(), b.normalized()


# ------------------------------------------------------------------ parts, weights, build

class Builder(c.MeshBuilder):
    """MeshBuilder whose vertices carry a part context: weight zone, rigidity or an explicit weight fn."""

    def __init__(self, hero):
        super().__init__()
        self.hero = hero
        self.ctx = {"zone": "all", "rigid": 0.0, "wfun": None, "id": 0}
        self.part_of = {}
        self.parts = [dict(self.ctx)]
        self.stats = []

    def _close(self):
        for v in self.bm.verts:
            if v not in self.part_of:
                self.part_of[v] = self.ctx["id"]

    def part(self, zone="all", rigid=0.0, wfun=None):
        self._close()
        if os.environ.get("HAE_PARTS"):
            import inspect
            caller = inspect.stack()[1].function
            self.stats.append((caller, len(self.bm.faces)))
        self.ctx = {"zone": zone, "rigid": rigid, "wfun": wfun, "id": len(self.parts)}
        self.parts.append(dict(self.ctx))


def make_object(mb, name):
    """Mesh object with colours and transferred / explicit weights (vertex groups)."""
    mb._close()
    bm = mb.bm
    bm.verts.index_update()
    col = bm.loops.layers.float_color.new("Col")
    for f in bm.faces:
        for lp in f.loops:
            lp[col] = mb.colors.get(lp.vert, c.rgba("#808080"))
    W = {}
    by_part = {}
    for v in bm.verts:
        pc = mb.parts[mb.part_of.get(v, 0)]
        w = pc["wfun"](v.co) if pc["wfun"] else mb.hero.weights(pc["zone"], v.co)
        W[v.index] = w
        by_part.setdefault(pc["id"], []).append(v.index)
    for pid, idx in by_part.items():
        k = mb.parts[pid]["rigid"]
        if k > 0 and not mb.parts[pid]["wfun"]:
            acc = {}
            for i in idx:
                for b, x in W[i].items():
                    acc[b] = acc.get(b, 0.0) + x / len(idx)
            avg = norm4(acc)
            for i in idx:
                W[i] = blend_w(W[i], avg, k)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    groups = {}
    for i, w in W.items():
        for b, x in w.items():
            if b not in groups:
                groups[b] = obj.vertex_groups.new(name=b)
            groups[b].add([i], x, "REPLACE")
    return obj


def glow_map(obj, size, strength):
    """Rune-only emissive: corner attribute Glow = vertex colour where it is exactly a glow-palette colour,
    baked to <name>_emissive and wired as emission."""
    keys = [c.rgba(k) for k in c.GLOW_KEYS]
    src = obj.data.color_attributes["Col"]
    glow = obj.data.color_attributes.new("Glow", "FLOAT_COLOR", "CORNER")
    hit_any = False
    for i, d in enumerate(src.data):
        hit = next((k for k in keys if all(abs(a - b) < 2e-3 for a, b in zip(d.color[:3], k[:3]))), None)
        glow.data[i].color = hit if hit else (0.0, 0.0, 0.0, 1.0)
        hit_any |= hit is not None
    if not hit_any:
        return
    nt = obj.active_material.node_tree
    out, bsdf = nt.nodes["Material Output"], nt.nodes["Principled BSDF"]
    surf = out.inputs["Surface"].links[0].from_socket
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "Glow"
    emit = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(attr.outputs["Color"], emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    img = bpy.data.images.new(f"{obj.name}_emissive", size, size)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    c._bake_pass(obj, nt, tex, "EMIT", size)
    nt.links.new(surf, out.inputs["Surface"])
    nt.nodes.remove(attr)
    nt.nodes.remove(emit)
    img.pack()
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = strength


def cloak_chain(top, bottom, n=CLOAK_BONES):
    top, bottom = Vector(top), Vector(bottom)
    return [(f"Cloak_{i}", f"Cloak_{i - 1}" if i else None, top.lerp(bottom, i / n), top.lerp(bottom, (i + 1) / n), True)
            for i in range(n)]


def cloak_weights(chain):
    """Weight fn along the cloak chain: smooth blend between the two nearest bones (root rows pinned)."""
    heads = [Vector(b[2]) for b in chain] + [Vector(chain[-1][3])]
    zs = [p.z for p in heads]

    names = [b[0] for b in chain]
    n = len(names)

    def wfun(co):
        z = co.z
        if z >= zs[0] - 0.03:
            return {names[0]: 1.0}
        for i in range(n):
            if zs[i] >= z >= zs[i + 1] or i == n - 1:
                k = min(1.0, max(0.0, (zs[i] - z) / (zs[i] - zs[i + 1])))
                if k < 0.5:
                    return norm4({names[i]: 0.5 + k, names[i - 1]: 0.5 - k}) if i else {names[0]: 1.0}
                return norm4({names[i]: 1.5 - k, names[i + 1]: k - 0.5}) if i + 1 < n else {names[i]: 1.0}
        return {names[-1]: 1.0}
    return wfun


def build(name, slot, design, tex_size, wear, glow=0.0, size_override=None):
    """Measure the hero, run design(mb, hero) -> optional cloak chain, then bake and export the GLB."""
    c.reset_scene()
    bpy.context.scene.frame_start = 0
    tex_size = int(os.environ.get("HAE_ARMOR_TEX", tex_size))
    hero = Hero()
    mb = Builder(hero)
    mb.bevel_boxes = False
    chain = design(mb, hero)
    if mb.stats:
        marks = mb.stats + [("end", len(mb.bm.faces))]
        tri = lambda a, b: sum(len(f.verts) - 2 for f in list(mb.bm.faces)[a:b])
        mb.bm.faces.ensure_lookup_table()
        acc = {}
        for (n, a), (_, b) in zip(marks, marks[1:]):
            acc[n] = acc.get(n, 0) + tri(a, b)
        print("[hae] parts " + " ".join(f"{k}={v}" for k, v in acc.items()))
    obj = make_object(mb, name)
    obj.data.materials.append(c.painted_vertex_material(f"mat_{name}", noise_scale=9.0))
    c.finalize(obj)
    c.smart_uv(obj)
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    c.bake_albedo(obj, tex_size, wear=wear, edge_wear=0.55, pbr="full")
    if glow:
        glow_map(obj, tex_size, glow)
    for a in ("Col", "Glow"):
        if a in obj.data.color_attributes:
            obj.data.color_attributes.remove(obj.data.color_attributes[a])
    c.STATE.update(pbr=True, wind=False)
    rig = h.make_rig()
    cloak_tris = 0
    if chain:
        cloak = _split_cloak(obj, [b[0] for b in chain])
        cloak_tris = sum(len(p.vertices) - 2 for p in cloak.data.polygons)
        crig = c.make_armature("CloakRig", chain)
        crig.data.display_type = "STICK"
        c.bind_mesh(cloak, crig)
    c.bind_mesh(obj, rig)
    bpy.context.view_layer.objects.active = rig
    print(f"[hae] tris={tris} cloak_tris={cloak_tris} tex={tex_size} glow={glow}")
    c.export_glb(c.parse_out())


def _split_cloak(obj, bones):
    """Separate the vertices weighted to the cloak chain into object 'Cloak' (same material / texture)."""
    gi = {obj.vertex_groups[b].index for b in bones if b in obj.vertex_groups}
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="VERT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    me = obj.data
    sel = [any(g.group in gi and g.weight > 0.01 for g in v.groups) for v in me.vertices]
    for v in me.vertices:
        v.select = sel[v.index]
    for e in me.edges:
        e.select = all(sel[i] for i in e.vertices)
    for p in me.polygons:
        p.select = all(sel[i] for i in p.vertices)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.separate(type="SELECTED")
    bpy.ops.object.mode_set(mode="OBJECT")
    cloak = next(o for o in bpy.context.selected_objects if o is not obj)
    cloak.name = cloak.data.name = "Cloak"
    for g in list(cloak.vertex_groups):
        if g.name not in bones:
            cloak.vertex_groups.remove(g)
    for g in list(obj.vertex_groups):
        if g.name in bones:
            obj.vertex_groups.remove(g)
    return cloak
