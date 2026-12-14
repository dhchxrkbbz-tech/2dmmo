"""Forest kit core (C-071a): geometry soup, swept tubes with conformal bark UVs, leaf cards, glTF export.
Z up in Blender, ground at z=0. Textures are not baked into the GLBs: materials carry only a name
(forest_bark_furrow, forest_bark_plate, forest_leaf, forest_plant, forest_glow, forest_moss) and the Godot loader
(client/shaders/forest_kit.gd) assigns the shader materials. Vertex colour Col: R = baked AO / tint, G = moss mask,
B = variation, A = glow (glow material) or 1."""
import json
import math
import os
import random
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise

from hae import common as c

TILE = 2.6
ROOT = Path(__file__).resolve().parents[3]
META_DIR = ROOT / "docs" / "art_review" / "forest" / "data"


def sstep(x, a, b):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def nz(x, y=0.0, z=0.0, s=1.0):
    return noise.noise(Vector((x * s, y * s, z * s)))


def wrap(a):
    return (a + math.pi) % math.tau - math.pi


class Soup:
    """Geometry accumulator for one material: per-vertex position / uv / colour, optional custom normals."""

    def __init__(self, material):
        self.material = material
        self.v, self.uv, self.col, self.nrm, self.f = [], [], [], [], []

    def vert(self, p, uv, col=(1, 0, 0, 1), n=None):
        self.v.append((p[0], p[1], p[2]))
        self.uv.append(uv)
        self.col.append(col)
        self.nrm.append(n)
        return len(self.v) - 1

    def face(self, *idx):
        self.f.append(tuple(idx))

    def build(self, name, keep_custom=False):
        me = bpy.data.meshes.new(name)
        if not self.v:
            return None
        me.from_pydata(self.v, [], self.f)
        me.update()
        li = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", li)
        uvl = me.uv_layers.new(name="UVMap")
        uvl.data.foreach_set("uv", np.asarray(self.uv, np.float32)[li].ravel())
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        ca.data.foreach_set("color", np.asarray(self.col, np.float32).ravel())
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        P = np.asarray(self.v, np.float64)
        if all(n is not None for n in self.nrm):
            N = np.asarray(self.nrm, np.float64)
        else:
            N = vertex_normals(P, self.f)
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        me.normals_split_custom_set_from_vertices([tuple(n) for n in N])
        mat = bpy.data.materials.get(self.material) or bpy.data.materials.new(self.material)
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def vertex_normals(P, faces):
    """Area-weighted normals merged over coincident positions (hides UV-seam duplicates)."""
    key = np.round(P * 1000).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    acc = np.zeros((inv.max() + 1, 3))
    for f in faces:
        if len(f) == 4:
            a, b, cc, d = (P[i] for i in f)
            n = np.cross(cc - a, d - b)
        else:
            a, b, cc = (P[i] for i in f)
            n = np.cross(b - a, cc - a)
        for i in f:
            acc[inv[i]] += n
    return acc[inv]


def frames(P):
    T = [(P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized() for i in range(len(P))]
    ref = Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0))
    u = T[0].cross(ref).normalized()
    out = []
    for i in range(len(P)):
        u = (u - T[i] * u.dot(T[i])).normalized()
        out.append((T[i], u, T[i].cross(u)))
    return out


def tube(soup, pts, radii, n, lobe=None, col=None, k=None, cap="round", v0=0.0, tile=TILE, vmin=0.0, theta0=0.0):
    """Sweep a ring of n vertices (plus a duplicated seam column) along pts.
    lobe(i, theta) -> radial factor; col(pos, radial, i, theta) -> rgba. UV u = k*theta/2pi, v accumulates arc length
    scaled by the local circumference so the texture keeps its aspect (conformal). Returns ring index lists."""
    P = [Vector(p) for p in pts]
    F = frames(P)
    if k is None:
        k = max(3, int(round(math.tau * max(radii[:max(2, len(radii) // 3)]) / tile)))
    rings = []
    V = v0
    for i, p in enumerate(P):
        T, u, v = F[i]
        ls = [lobe(i, math.tau * j / n + theta0) if lobe else 1.0 for j in range(n)]
        reff = max(radii[i] * (sum(ls) / n), 0.05)
        if i:
            V += (p - P[i - 1]).length * max(k / (math.tau * reff), vmin)
        ring = []
        for j in range(n + 1):
            th = math.tau * j / n + theta0
            L = ls[j % n]
            rad = u * math.cos(th) + v * math.sin(th)
            pos = p + rad * radii[i] * L
            cc = col(pos, rad, i, th) if col else (1, 0, 0, 1)
            ring.append(soup.vert(pos, (k * j / n, V), cc))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for j in range(n):
            soup.face(a[j], a[j + 1], b[j + 1], b[j])
    if cap == "round":
        T = F[-1][0]
        pole = soup.vert(P[-1] + T * radii[-1] * 0.55, (0, V + 0.2), soup.col[rings[-1][0]])
        for j in range(n):
            soup.face(rings[-1][j], rings[-1][j + 1], pole)
    return rings


# ------------------------------------------------------------------ leaf cards

LEAF_CELLS = {
    "cluster": [(i * 512, 0, 512, 512) for i in range(4)],
    "dense": [(0, 512, 512, 512), (512, 512, 512, 512), (0, 1536, 512, 512)],
    "mass": [(0, 1024, 512, 512), (512, 1024, 512, 512)],
    "fringe": [(512 + i * 512, 1536, 512, 512) for i in range(3)],
    "strand": [(1024 + (i % 4) * 256, 512 + (i // 4) * 512, 256, 512) for i in range(8)],
}


def cell_uv(cell, atlas=2048):
    x, y, w, h = cell
    return x / atlas, 1 - (y + h) / atlas, (x + w) / atlas, 1 - y / atlas


def card(soup, centre, normal, size, cell, rng, col, clump=None, aspect=1.0, flat_n=None, spin=None, bend=0.0):
    """One quad. normal = card plane normal; clump = (centre) for outward custom normals."""
    n = Vector(normal).normalized()
    ref = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
    a = n.cross(ref).normalized()
    b = n.cross(a)
    s = rng.uniform(0, math.tau) if spin is None else spin
    a, b = a * math.cos(s) + b * math.sin(s), b * math.cos(s) - a * math.sin(s)
    u0, v0, u1, v1 = cell_uv(cell)
    corners = [(-1, -1, u0, v0), (1, -1, u1, v0), (1, 1, u1, v1), (-1, 1, u0, v1)]
    if rng.random() < 0.5:
        corners = [(x, y, u1 + u0 - uu, vv) for x, y, uu, vv in corners]
    idx = []
    for x, y, uu, vv in corners:
        p = centre + a * x * size * 0.5 + b * y * size * 0.5 * aspect
        if bend:
            p = p + n * bend * size * (x * x + y * y) * 0.25
        if clump is not None:
            nn = (p - clump).normalized() * 0.8 + n * 0.0
        else:
            nn = flat_n if flat_n is not None else n
        idx.append(soup.vert(p, (uu, vv), col, tuple(nn)))
    soup.face(*idx)


# ------------------------------------------------------------------ export


def write_meta(name, data):
    META_DIR.mkdir(parents=True, exist_ok=True)
    (META_DIR / f"{name}.json").write_text(json.dumps(data, indent=1))


def to_y_up(p):
    return [round(p[0], 2), round(p[2], 2), round(-p[1], 2)]


def clear_scene():
    c.reset_scene()
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)


def export_objects(objs, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_apply=False,
                              use_selection=True, export_animations=False, export_tangents=True,
                              export_vertex_color="NAME", export_vertex_color_name="Col",
                              export_all_vertex_colors=False, export_image_format="NONE")


def tri_total(objs):
    return sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs if o)


def out_path():
    return c.parse_out()
