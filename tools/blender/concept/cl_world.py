"""Terrain patches, forest scatter, roads and undergrowth for the concept renders."""
import math
import random

import bmesh
import bpy
from mathutils import Vector, noise

from cl_core import MB, MAT, instance, fbm, smooth
from cl_tree import (fern_variant, flower_variant, make_tree, moss_mound_variant, mushroom_variant)


def terrain_patch(name, cx, cy, size, res, hfn, mat="ground", shade_smooth=True):
    n = int(size / res)
    bm = bmesh.new()
    grid = []
    for j in range(n + 1):
        row = []
        for i in range(n + 1):
            x = cx - size / 2 + i * res
            y = cy - size / 2 + j * res
            row.append(bm.verts.new((x, y, hfn(x, y))))
        grid.append(row)
    for j in range(n):
        for i in range(n):
            bm.faces.new([grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]])
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = shade_smooth
    mesh.materials.append(MAT(mat))
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    return o


def forest_variants(n, seed, Hrange=(62, 98), Drange=(6.5, 13.5), leaf_sub=2, canopy_z=(0.58, 0.98), crown=0.3, leaf_scale=1.0, kids=7, sides=None, mats=("leaf",)):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        H = rng.uniform(*Hrange)
        D = rng.uniform(*Drange) * (0.75 + 0.25 * (H - Hrange[0]) / (Hrange[1] - Hrange[0]))
        T = make_tree(f"v{seed}_{i}", H, D, seed * 31 + i, n_roots=rng.randint(5, 8), n_limbs=6, leaf_sub=leaf_sub,
                      arches=rng.randint(0, 2), crown=crown, vines=6, canopy_z=canopy_z, leaf_scale=leaf_scale, kids=kids, sides=sides, leaf_mat=mats[i % len(mats)])
        for o in T.objs:
            o.hide_render = True
            if "leaf" in o.name:
                o.visible_shadow = False
        out.append(T)
    return out


def scatter_forest(variants, hfn, rng, rmax, keep, spacing=(42, 78), cx=0.0, cy=0.0, tries=4000, cull=None):
    """Dart-throwing placement; keep(x, y)->bool for allowed spots. Returns the placed (x, y, r)."""
    placed = []
    for _ in range(tries):
        r = rmax * math.sqrt(rng.random())
        a = rng.uniform(0, 6.283)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        if not keep(x, y):
            continue
        sp = rng.uniform(*spacing)
        if any((x - px) ** 2 + (y - py) ** 2 < max(sp, ps) ** 2 for px, py, ps in placed):
            continue
        placed.append((x, y, sp))
    objs = []
    for x, y, sp in placed:
        if cull and not cull(x, y):
            continue
        v = rng.choice(variants)
        s = rng.uniform(0.88, 1.12)
        objs += instance(v.objs, (x, y, hfn(x, y) - 0.2), (0, 0, rng.uniform(0, 6.28)), (s, s, s), name="tree")
    return placed, objs


def catmull(pts, per=8):
    out = []
    P = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(per):
            t = k / per
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 +
                                    (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in range(len(p1))))
    out.append(tuple(pts[-1]))
    return out


def ribbon(name, pts2, width, hfn, mat, lift=0.05, edge_noise=0.5, seed=0, per=6, wfn=None):
    """Smooth ribbon draped on terrain (roads, streams)."""
    sm = catmull([tuple(p) for p in pts2], per)
    bm = bmesh.new()
    rows = []
    n = len(sm)
    for i, (x, y) in enumerate(sm):
        a = Vector(sm[min(i + 1, n - 1)]) - Vector(sm[max(i - 1, 0)])
        d = a.normalized() if a.length > 1e-6 else Vector((1, 0))
        nx, ny = -d.y, d.x
        w = (wfn(i / n) if wfn else width) / 2
        row = []
        for s in (-1, -0.33, 0.33, 1):
            ww = w * (1 + edge_noise * 0.25 * noise.noise(Vector((i * 0.12, s * 3 + seed, 1.7))) if abs(s) == 1 else 1)
            px, py = x + nx * ww * s, y + ny * ww * s
            row.append(bm.verts.new((px, py, hfn(px, py) + lift)))
        rows.append(row)
    for i in range(n - 1):
        for k in range(3):
            bm.faces.new([rows[i][k], rows[i][k + 1], rows[i + 1][k + 1], rows[i + 1][k]])
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.materials.append(MAT(mat))
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    return o, sm


class Undergrowth:
    def __init__(self, seed=1):
        self.rng = random.Random(seed)
        self.ferns = [fern_variant(f"fern{i}", seed + i, size=1.0 + 0.2 * i) for i in range(3)]
        self.shrooms = [mushroom_variant(f"mush{i}", seed + 10 + i, g, 1.0)
                        for i, g in enumerate(("glow_cyan", "glow_violet", "glow_cyan"))]
        self.flowers = [flower_variant(f"fl{i}", seed + 20 + i, g) for i, g in enumerate(("glow_pink", "glow_amber", "glow_violet"))]
        self.mounds = [moss_mound_variant(f"mm{i}", seed + 30 + i, 1.0) for i in range(3)]
        self.giant = mushroom_variant("giant", seed + 40, giant=True, scale=1.0)
        self.lights = []
        self._all()

    def _all(self):
        for v in self.ferns + self.shrooms + self.flowers + self.mounds + [self.giant]:
            for o in v:
                o.hide_render = True

    def scatter(self, cx, cy, rad, hfn, n_fern, n_shroom, n_flower, n_mound, keep=lambda x, y: True, giants=0,
                near=None, glow_lights=0, fern_size=(0.8, 1.5)):
        rng = self.rng

        def pos():
            for _ in range(30):
                a = rng.uniform(0, 6.28)
                r = rad * math.sqrt(rng.random())
                x, y = cx + r * math.cos(a), cy + r * math.sin(a)
                if keep(x, y):
                    return x, y
            return None
        objs = []
        for _ in range(n_fern):
            p = pos()
            if p:
                s = rng.uniform(*fern_size)
                objs += instance(rng.choice(self.ferns), (p[0], p[1], hfn(*p) - 0.03), (0, 0, rng.uniform(0, 6.28)), s, name="fern")
        for _ in range(n_shroom):
            p = pos()
            if p:
                s = rng.uniform(0.8, 1.8)
                objs += instance(rng.choice(self.shrooms), (p[0], p[1], hfn(*p)), (0, 0, rng.uniform(0, 6.28)), s, name="mush")
        for _ in range(n_flower):
            p = pos()
            if p:
                objs += instance(rng.choice(self.flowers), (p[0], p[1], hfn(*p)), (0, 0, rng.uniform(0, 6.28)), rng.uniform(0.8, 1.4), name="flw")
        for _ in range(n_mound):
            p = pos()
            if p:
                s = rng.uniform(0.6, 2.2)
                objs += instance(rng.choice(self.mounds), (p[0], p[1], hfn(*p) - 0.05), (0, 0, rng.uniform(0, 6.28)), (s, s * rng.uniform(0.8, 1.3), s), name="mound")
        for _ in range(giants):
            p = pos()
            if p:
                s = rng.uniform(0.5, 1.1)
                objs += instance(self.giant, (p[0], p[1], hfn(*p) - 0.1), (0, 0, rng.uniform(0, 6.28)), s, name="giantm")
        return objs
