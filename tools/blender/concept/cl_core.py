"""Concept-render core (C-070): mesh builder, procedural dusk materials, terrain, render setup.
Throwaway concept tooling, nothing here is exported to the game. All units are metres."""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
HERO = os.path.join(ROOT, "client", "assets", "generated", "characters", "humanoid_base.glb")


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def lin(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (c[0], c[1], c[2], 1.0)


# ---------------------------------------------------------------- mesh builder
class MB:
    """One bmesh per material; build() makes one object per material."""

    def __init__(self, seed=1):
        self.bms = {}
        self.rng = random.Random(seed)

    def _bm(self, mat):
        if mat not in self.bms:
            bm = bmesh.new()
            bm.loops.layers.color.new("col")
            bm.loops.layers.uv.new("uv")
            self.bms[mat] = bm
        return self.bms[mat]

    def _tint(self, bm, first_face, jit, tint):
        col = bm.loops.layers.color["col"]
        bm.faces.ensure_lookup_table()
        k = 1.0 + self.rng.uniform(-jit, jit) if jit else 1.0
        t = tint or (1, 1, 1)
        for f in bm.faces[first_face:]:
            for l in f.loops:
                l[col] = (t[0] * k, t[1] * k, t[2] * k, 1)

    def quad(self, mat, p, jit=0.0, tint=None, uvs=None, uv_scale=1.0):
        bm = self._bm(mat)
        n0 = len(bm.faces)
        vs = [bm.verts.new(Vector(q)) for q in p]
        try:
            f = bm.faces.new(vs)
        except ValueError:
            return
        uv = bm.loops.layers.uv["uv"]
        a, b, d = Vector(p[0]), Vector(p[1]), Vector(p[-1])
        w, h = (b - a).length * uv_scale, (d - a).length * uv_scale
        if uvs is None:
            uvs = [(0, 0), (w, 0), (w, h), (0, h)] if len(p) == 4 else [(0, 0), (w, 0), (w / 2, h)]
        for l, u in zip(f.loops, uvs):
            l[uv].uv = u
        self._tint(bm, n0, jit, tint)

    def box(self, mat, c, s, yaw=0.0, basis=None, jit=0.0, tint=None, uv_scale=1.0, faces="all"):
        """Box centred at c, size s=(x,y,z) in local axes (yaw about Z, or basis Matrix3)."""
        m = basis if basis is not None else Matrix.Rotation(yaw, 3, "Z")
        c = Vector(c)
        hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2

        def P(i, j, k):
            return c + m @ Vector((i * hx, j * hy, k * hz))
        quads = {
            "-z": [P(-1, -1, -1), P(-1, 1, -1), P(1, 1, -1), P(1, -1, -1)],
            "+z": [P(-1, -1, 1), P(1, -1, 1), P(1, 1, 1), P(-1, 1, 1)],
            "-y": [P(-1, -1, -1), P(1, -1, -1), P(1, -1, 1), P(-1, -1, 1)],
            "+y": [P(1, 1, -1), P(-1, 1, -1), P(-1, 1, 1), P(1, 1, 1)],
            "-x": [P(-1, 1, -1), P(-1, -1, -1), P(-1, -1, 1), P(-1, 1, 1)],
            "+x": [P(1, -1, -1), P(1, 1, -1), P(1, 1, 1), P(1, -1, 1)],
        }
        k = 1.0 + self.rng.uniform(-jit, jit) if jit else 1.0
        t = tint or (1, 1, 1)
        tt = (t[0] * k, t[1] * k, t[2] * k)
        for name, q in quads.items():
            if faces == "all" or name in faces:
                self.quad(mat, q, tint=tt, uv_scale=uv_scale)

    def tube(self, mat, pts, radius, sides=10, rad_mod=None, cap0=True, cap1=True, tint=None,
             jit=0.0, up=None, uv_len=None):
        """Sweep a ring along a polyline. radius: float, list or f(i, t). rad_mod(i, ang)->factor."""
        bm = self._bm(mat)
        n0 = len(bm.faces)
        pts = [Vector(p) for p in pts]
        n = len(pts)
        rings = []
        T0 = (pts[1] - pts[0]).normalized()
        ref = Vector(up) if up is not None else (Vector((0, 0, 1)) if abs(T0.z) < 0.9 else Vector((1, 0, 0)))
        N = (ref - T0 * ref.dot(T0)).normalized()
        for i in range(n):
            if i == 0:
                T = T0
            elif i == n - 1:
                T = (pts[i] - pts[i - 1]).normalized()
            else:
                T = (pts[i + 1] - pts[i - 1]).normalized()
            N = (N - T * N.dot(T))
            N = N.normalized() if N.length > 1e-6 else Vector((1, 0, 0))
            B = T.cross(N)
            t = i / (n - 1)
            r = radius(i, t) if callable(radius) else (radius[i] if isinstance(radius, (list, tuple)) else radius)
            ring = []
            for k in range(sides):
                a = 2 * math.pi * k / sides
                rr = r * (rad_mod(i, a) if rad_mod else 1.0)
                ring.append(bm.verts.new(pts[i] + (N * math.cos(a) + B * math.sin(a)) * rr))
            rings.append(ring)
        for i in range(n - 1):
            for k in range(sides):
                k2 = (k + 1) % sides
                try:
                    bm.faces.new([rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]])
                except ValueError:
                    pass
        if cap0:
            try:
                bm.faces.new(rings[0][::-1])
            except ValueError:
                pass
        if cap1:
            try:
                bm.faces.new(rings[-1])
            except ValueError:
                pass
        self._tint(bm, n0, jit, tint)

    def blob(self, mat, c, r, sub=3, squash=1.0, amp=0.3, freq=1.0, seed=0, tint=None, jit=0.0, lump=0.0, lump_f=0.0):
        """Noise-displaced icosphere (leaf clumps, moss mounds)."""
        bm = self._bm(mat)
        n0 = len(bm.faces)
        tmp = bmesh.new()
        bmesh.ops.create_icosphere(tmp, subdivisions=sub, radius=1.0)
        off = Vector((seed * 13.1, seed * 7.7, seed * 3.3))
        c = Vector(c)
        vm = {}
        for v in tmp.verts:
            d = v.co.copy()
            p = d * freq * 2.0 + off
            k = 1.0 + amp * noise.noise(p)
            if lump:
                k += lump * (0.55 - noise.voronoi(d * lump_f + off)[0][0])
            q = d * (r * k)
            q.z *= squash
            vm[v.index] = bm.verts.new(c + q)
        for f in tmp.faces:
            try:
                bm.faces.new([vm[v.index] for v in f.verts])
            except ValueError:
                pass
        tmp.free()
        self._tint(bm, n0, jit, tint)

    def build(self, name, coll=None, loc=(0, 0, 0), rot=(0, 0, 0), smooth=True, mats=None):
        objs = []
        for mat, bm in self.bms.items():
            if not bm.faces:
                continue
            mesh = bpy.data.meshes.new(f"{name}_{mat}")
            bm.normal_update()
            bm.to_mesh(mesh)
            if smooth:
                for p in mesh.polygons:
                    p.use_smooth = True
            mesh.materials.append(MAT(mat))
            o = bpy.data.objects.new(f"{name}_{mat}", mesh)
            o.location = loc
            o.rotation_euler = rot
            (coll or bpy.context.scene.collection).objects.link(o)
            objs.append(o)
        return objs

    def free(self):
        for b in self.bms.values():
            b.free()
        self.bms = {}


def instance(objs, loc, rot=(0, 0, 0), scale=1.0, coll=None, name="inst"):
    """Linked duplicates (shared mesh data) of a list of objects."""
    out = []
    sc = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    for o in objs:
        d = bpy.data.objects.new(name, o.data)
        d.location = loc
        d.rotation_euler = rot
        d.scale = sc
        (coll or bpy.context.scene.collection).objects.link(d)
        out.append(d)
    return out


# ---------------------------------------------------------------- materials
_MATS = {}


def _new(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])
    return m, nt, bs


def _n(nt, kind, **kw):
    n = nt.nodes.new(kind)
    for k, v in kw.items():
        if k.startswith("i_"):
            n.inputs[k[2:].replace("_", " ")].default_value = v
        else:
            setattr(n, k, v)
    return n


def _ramp(nt, fac, stops):
    r = _n(nt, "ShaderNodeValToRGB")
    cr = r.color_ramp
    while len(cr.elements) > 2:
        cr.elements.remove(cr.elements[-1])
    cr.elements[0].position, cr.elements[0].color = stops[0][0], lin(stops[0][1])
    cr.elements[1].position, cr.elements[1].color = stops[1][0], lin(stops[1][1])
    for pos, col in stops[2:]:
        e = cr.elements.new(pos)
        e.color = lin(col)
    nt.links.new(fac, r.inputs["Fac"])
    return r.outputs["Color"]


def _mapr(nt, val, a, b, c=0.0, d=1.0):
    m = _n(nt, "ShaderNodeMapRange", i_From_Min=a, i_From_Max=b, i_To_Min=c, i_To_Max=d)
    nt.links.new(val, m.inputs["Value"])
    return m.outputs["Result"]


def _mix(nt, fac, a, b, blend="MIX"):
    m = _n(nt, "ShaderNodeMixRGB", blend_type=blend)
    if isinstance(fac, (int, float)):
        m.inputs["Fac"].default_value = fac
    else:
        nt.links.new(fac, m.inputs["Fac"])
    for i, x in ((1, a), (2, b)):
        if isinstance(x, tuple):
            m.inputs[i].default_value = x
        else:
            nt.links.new(x, m.inputs[i])
    return m.outputs["Color"]


def _noise(nt, coord, scale, detail=4.0, rough=0.5, mapping=None):
    n = _n(nt, "ShaderNodeTexNoise", i_Scale=scale, i_Detail=detail, i_Roughness=rough)
    src = coord
    if mapping:
        mp = _n(nt, "ShaderNodeMapping", i_Scale=mapping)
        nt.links.new(coord, mp.inputs["Vector"])
        src = mp.outputs["Vector"]
    nt.links.new(src, n.inputs["Vector"])
    return n.outputs["Fac"]


def _bump(nt, h, bs, strength=0.5, dist=0.05):
    b = _n(nt, "ShaderNodeBump", i_Strength=strength, i_Distance=dist)
    nt.links.new(h, b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], bs.inputs["Normal"])


def _tintcol(nt, color):
    a = _n(nt, "ShaderNodeAttribute", attribute_name="col", attribute_type="GEOMETRY")
    return _mix(nt, 1.0, color, a.outputs["Color"], "MULTIPLY")


def _setup(nt, bs, color, rough=0.9, tint=True):
    nt.links.new(_tintcol(nt, color) if tint else color, bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Specular IOR Level"].default_value = 0.15


def _moss(nt, bs, base, nrm_z_min=0.25, nrm_z_max=0.75, zlow=0.0, scale=1.2):
    """Mix moss over base colour: up-facing normals and low heights get mossy."""
    tc = _n(nt, "ShaderNodeTexCoord")
    geo = _n(nt, "ShaderNodeNewGeometry")
    sep = _n(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
    nz = sep.outputs["Z"]
    nz_n = _noise(nt, tc.outputs["Object"], scale * 0.35, 3, 0.6)
    s = _n(nt, "ShaderNodeMath", operation="ADD")
    nt.links.new(nz, s.inputs[0])
    m2 = _n(nt, "ShaderNodeMath", operation="MULTIPLY")
    m2.inputs[1].default_value = 0.55
    nt.links.new(nz_n, m2.inputs[0])
    nt.links.new(m2.outputs[0], s.inputs[1])
    f = _mapr(nt, s.outputs[0], nrm_z_min + 0.25, nrm_z_max + 0.3)
    mcol = _ramp(nt, _noise(nt, tc.outputs["Object"], scale * 3, 5, 0.6),
                 [(0.0, "#1b2f17"), (0.5, "#2c4a22"), (1.0, "#4d6b2c")])
    return _mix(nt, f, base, mcol), f


def _mat_bark(name, iso=False, moss_amt=1.0):
    m, nt, bs = _new(name)
    tc = _n(nt, "ShaderNodeTexCoord")
    ob = tc.outputs["Object"]
    mp = (2.6, 2.6, 0.35) if not iso else (1.4, 1.4, 1.0)
    streak = _noise(nt, ob, 1.0, 8, 0.65, mapping=mp)
    patch = _noise(nt, ob, 0.18, 3, 0.5)
    base = _ramp(nt, streak, [(0.28, "#17120f"), (0.5, "#3a2d23"), (0.72, "#5e4c3a")])
    warm = _mix(nt, _mapr(nt, patch, 0.35, 0.65), base, _mix(nt, 1.0, base, (0.9, 0.8, 0.75, 1), "MULTIPLY"))
    col, f = _moss(nt, bs, warm, 0.2 * (2 - moss_amt), 0.7 * (2 - moss_amt))
    _setup(nt, bs, col, 0.95)
    _bump(nt, streak, bs, 1.2, 0.12)
    return m


def _mat_leaf(name, d0="#16402c", d1="#0e2b24", l0="#285c36", l1="#3f7438", l2="#6f8a35"):
    m, nt, bs = _new(name)
    tc = _n(nt, "ShaderNodeTexCoord")
    vor = _n(nt, "ShaderNodeTexVoronoi", i_Scale=0.55)
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    sep = _n(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    g = _mapr(nt, sep.outputs["Z"], 0.1, 0.95)
    nz = _noise(nt, tc.outputs["Object"], 0.4, 4, 0.5)
    dark = _ramp(nt, vor.outputs["Distance"], [(0.0, d0), (0.55, d1), (1.0, "#07161a")])
    light = _ramp(nt, nz, [(0.2, l0), (0.6, l1), (0.9, l2)])
    col = _mix(nt, _mapr(nt, g, 0.35, 1.0, 0.0, 0.75), dark, light)
    _setup(nt, bs, col, 0.8)
    _bump(nt, vor.outputs["Distance"], bs, 0.9, 0.5)
    return m


def _mat_plank(name, c0="#3b2a1c", c1="#7a5a3a", scale=1.0, stripe=0.5):
    m, nt, bs = _new(name)
    tc = _n(nt, "ShaderNodeTexCoord")
    br = _n(nt, "ShaderNodeTexBrick", i_Scale=scale, i_Mortar_Size=0.015, i_Brick_Width=1.6,
            i_Row_Height=0.34, i_Color1=lin(c0), i_Color2=lin(c1), i_Mortar=lin("#100b08"), i_Bias=0.0,
            offset=0.4)
    nt.links.new(tc.outputs["UV"], br.inputs["Vector"])
    nz = _noise(nt, tc.outputs["UV"], 9, 4, 0.55, mapping=(1.0, 6.0, 1.0))
    col = _mix(nt, 0.35, br.outputs["Color"], _ramp(nt, nz, [(0.3, "#1c140e"), (0.7, "#6b5238")]), "MULTIPLY")
    _setup(nt, bs, col, 0.9)
    _bump(nt, nz, bs, 0.5, 0.03)
    return m


def _mat_shingle(name, c0, c1):
    m, nt, bs = _new(name)
    tc = _n(nt, "ShaderNodeTexCoord")
    br = _n(nt, "ShaderNodeTexBrick", i_Scale=1.0, i_Mortar_Size=0.03, i_Brick_Width=0.45,
            i_Row_Height=0.32, i_Color1=lin(c0), i_Color2=lin(c1), i_Mortar=lin("#0a0f16"), offset=0.5)
    nt.links.new(tc.outputs["UV"], br.inputs["Vector"])
    nz = _noise(nt, tc.outputs["UV"], 6, 3, 0.5)
    col = _mix(nt, 0.4, br.outputs["Color"], _ramp(nt, nz, [(0.3, "#9fb2c8"), (0.7, "#ffffff")]), "MULTIPLY")
    _setup(nt, bs, col, 0.75)
    _bump(nt, br.outputs["Color"], bs, 0.4, 0.04)
    return m


def _mat_flat(name, hex_, rough=0.85, metal=0.0, noise_amt=0.25, scale=8.0, tint=True):
    m, nt, bs = _new(name)
    tc = _n(nt, "ShaderNodeTexCoord")
    nz = _noise(nt, tc.outputs["Object"], scale, 4, 0.5)
    col = _mix(nt, noise_amt, lin(hex_), _mix(nt, 1.0, lin(hex_), (0.35, 0.35, 0.4, 1), "MULTIPLY"))
    col = _mix(nt, _mapr(nt, nz, 0.3, 0.7, 0.0, noise_amt), lin(hex_), _mix(nt, 1.0, lin(hex_), (0.45, 0.45, 0.5, 1), "MULTIPLY"))
    _setup(nt, bs, col, rough, tint)
    bs.inputs["Metallic"].default_value = metal
    return m


def _mat_glow(name, hex_, strength, mix_dark=0.0):
    m, nt, bs = _new(name)
    nt.links.new(_tintcol(nt, lin(hex_)), bs.inputs["Base Color"])
    bs.inputs["Emission Color"].default_value = lin(hex_)
    bs.inputs["Emission Strength"].default_value = strength
    bs.inputs["Roughness"].default_value = 0.6
    return m


def _mat_ground(name, c_dark, c_mid, c_light):
    m, nt, bs = _new(name)
    tc = _n(nt, "ShaderNodeTexCoord")
    ob = tc.outputs["Object"]
    big = _noise(nt, ob, 0.05, 3, 0.5)
    mid = _noise(nt, ob, 0.45, 5, 0.6)
    fine = _noise(nt, ob, 6.0, 5, 0.6)
    base = _ramp(nt, mid, [(0.3, c_dark), (0.55, c_mid), (0.8, c_light)])
    patch = _mix(nt, _mapr(nt, big, 0.4, 0.6), base, _mix(nt, 0.55, base, (0.55, 0.75, 0.5, 1), "MULTIPLY"))
    col = _mix(nt, 0.35, patch, _ramp(nt, fine, [(0.3, "#0d0c0a"), (0.7, "#ffffff")]), "MULTIPLY")
    _setup(nt, bs, col, 0.95, tint=False)
    _bump(nt, fine, bs, 0.5, 0.04)
    return m


def _mat_terrain(name):
    """Island terrain: forest floor on flats, rock on steep slopes, darker low."""
    m, nt, bs = _new(name)
    tc = _n(nt, "ShaderNodeTexCoord")
    ob = tc.outputs["Object"]
    geo = _n(nt, "ShaderNodeNewGeometry")
    sep = _n(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
    nz = sep.outputs["Z"]
    sp = _n(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], sp.inputs["Vector"])
    big = _noise(nt, ob, 0.012, 3, 0.5)
    mid = _noise(nt, ob, 0.12, 5, 0.55)
    fine = _noise(nt, ob, 1.5, 4, 0.55)
    floor = _ramp(nt, mid, [(0.3, "#1a2616"), (0.55, "#2a3a1f"), (0.8, "#3e4b26")])
    floor = _mix(nt, _mapr(nt, big, 0.35, 0.65), floor, _mix(nt, 0.6, floor, (0.7, 0.6, 0.55, 1), "MULTIPLY"))
    rock = _ramp(nt, _noise(nt, ob, 0.35, 6, 0.65, mapping=(1, 1, 0.3)),
                 [(0.25, "#1c1917"), (0.5, "#3a322a"), (0.8, "#5c5044")])
    steep = _mapr(nt, nz, 0.88, 0.62)
    col = _mix(nt, steep, floor, rock)
    col = _mix(nt, 0.3, col, _ramp(nt, fine, [(0.3, "#4d4d4d"), (0.7, "#ffffff")]), "MULTIPLY")
    _setup(nt, bs, col, 0.95, tint=False)
    _bump(nt, fine, bs, 0.6, 0.5)
    return m


def _mat_water(name, deep, shallow, emit=0.0):
    m, nt, bs = _new(name)
    tc = _n(nt, "ShaderNodeTexCoord")
    nz = _noise(nt, tc.outputs["Object"], 0.6, 4, 0.5, mapping=(1, 1, 1))
    col = _ramp(nt, nz, [(0.3, deep), (0.7, shallow)])
    nt.links.new(col, bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.4
    bs.inputs["Specular IOR Level"].default_value = 0.8
    if emit:
        nt.links.new(col, bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = emit
    _bump(nt, nz, bs, 0.15, 0.1)
    return m


def _mat_fern(name):
    m, nt, bs = _new(name)
    tc = _n(nt, "ShaderNodeTexCoord")
    sep = _n(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    g = _mapr(nt, sep.outputs["Z"], 0.0, 1.0)
    col = _ramp(nt, g, [(0.0, "#10281a"), (0.6, "#2a5a2c"), (1.0, "#5a8a3a")])
    _setup(nt, bs, col, 0.8)
    bs.inputs["Subsurface Weight"].default_value = 0.0
    return m


def MAT(name):
    if name in _MATS:
        return _MATS[name]
    b = {
        "bark": lambda: _mat_bark(name),
        "bark_iso": lambda: _mat_bark(name, True),
        "leaf": lambda: _mat_leaf(name),
        "leaf_b": lambda: _mat_leaf(name, "#1e3014", "#16240f", "#34502a", "#476a2c", "#74803a"),
        "leaf_c": lambda: _mat_leaf(name, "#14301f", "#0d2219", "#26503a", "#356a42", "#58884a"),
        "plank": lambda: _mat_plank(name),
        "plank_dark": lambda: _mat_plank(name, "#23170f", "#4a3524"),
        "beam": lambda: _mat_plank(name, "#2a1a10", "#523a26", scale=0.5),
        "shingle": lambda: _mat_shingle(name, "#16304a", "#26507a"),
        "shingle_g": lambda: _mat_shingle(name, "#2a3a2a", "#4a5a3a"),
        "plaster": lambda: _mat_flat(name, "#6f6452", 0.9),
        "cloth_blue": lambda: _mat_flat(name, "#2F5D8A", 0.9, noise_amt=0.4, scale=14),
        "cloth_red": lambda: _mat_flat(name, "#8a3a2c", 0.9, noise_amt=0.4, scale=14),
        "gold": lambda: _mat_flat(name, "#D9A441", 0.35, metal=0.8, noise_amt=0.2),
        "rope": lambda: _mat_flat(name, "#9a8658", 0.9, noise_amt=0.5, scale=40),
        "iron": lambda: _mat_flat(name, "#3a3d44", 0.5, metal=0.6),
        "rock": lambda: _mat_flat(name, "#6a5f55", 0.95, noise_amt=0.7, scale=1.6),
        "cut": lambda: _mat_flat(name, "#8a6a44", 0.8, noise_amt=0.6, scale=2),
        "moss": lambda: _mat_flat(name, "#35552a", 0.95, noise_amt=0.6, scale=6),
        "fern": lambda: _mat_fern(name),
        "dirt": lambda: _mat_ground(name, "#2a1d14", "#54402b", "#7a6040"),
        "ground": lambda: _mat_ground(name, "#17210f", "#2b3a1b", "#4a5e2a"),
        "litter": lambda: _mat_flat(name, "#5a3d20", 0.95, noise_amt=0.8, scale=3),
        "terrain": lambda: _mat_terrain(name),
        "sea": lambda: _mat_water(name, "#08182a", "#12384a"),
        "lake": lambda: _mat_water(name, "#0a2a36", "#1d5a62", 0.15),
        "falls": lambda: _mat_water(name, "#9ec8d0", "#e8f4f4", 0.5),
        "glow_amber": lambda: _mat_glow(name, "#FFB030", 14.0),
        "glow_warm": lambda: _mat_glow(name, "#FF9A3A", 9.0),
        "glow_pool": lambda: _mat_glow(name, "#FF9A3A", 1.1),
        "glow_window": lambda: _mat_glow(name, "#FFC060", 2.6),
        "glow_cyan": lambda: _mat_glow(name, "#5CF2DA", 9.0),
        "glow_violet": lambda: _mat_glow(name, "#B58CFF", 8.0),
        "glow_giant": lambda: _mat_glow(name, "#3a3478", 0.35),
        "glow_pink": lambda: _mat_glow(name, "#FF7ACB", 7.0),
        "shroom_stem": lambda: _mat_flat(name, "#bdb59a", 0.8),
        "shroom_red": lambda: _mat_flat(name, "#a63a30", 0.7),
    }[name]
    _MATS[name] = b()
    return _MATS[name]


# ---------------------------------------------------------------- noise helpers
def fbm(x, y, f=0.01, oct_=4, seed=0.0):
    v, a, tot = 0.0, 1.0, 0.0
    for _ in range(oct_):
        v += a * noise.noise(Vector((x * f + seed, y * f - seed * 0.7, seed * 0.3)))
        tot += a
        a *= 0.5
        f *= 2.0
    return v / tot


def smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- hero
def import_hero(loc, yaw=0.0, clip="idle", frame=1):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=HERO)
    new = [o for o in bpy.data.objects if o not in before]
    for o in list(new):
        if o.type == "MESH" and o.name.startswith("Icosphere"):
            bpy.data.objects.remove(o)
            new.remove(o)
    arm = next((o for o in new if o.type == "ARMATURE"), None)
    if arm:
        act = bpy.data.actions.get(clip)
        if act:
            arm.animation_data_create()
            arm.animation_data.action = act
        bpy.context.scene.frame_set(frame)
        arm.location = loc
        arm.rotation_euler = (0, 0, yaw)
    return arm, new


# ---------------------------------------------------------------- scene
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MATS.clear()
    s = bpy.context.scene
    s.unit_settings.system = "METRIC"


def world(top="#1c2a44", horizon="#4a3a52", low="#0c1018", strength=1.0, sky_dim=0.5):
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    f = _mapr(nt, sep.outputs["Z"], -0.15, 0.7)
    col = _ramp(nt, f, [(0.0, low), (0.3, horizon), (1.0, top)])
    nt.links.new(col, bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    bg2 = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(col, bg2.inputs["Color"])
    bg2.inputs["Strength"].default_value = strength * sky_dim
    lp = nt.nodes.new("ShaderNodeLightPath")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs["Fac"])
    nt.links.new(bg.outputs["Background"], mx.inputs[1])
    nt.links.new(bg2.outputs["Background"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])


def sun(rot_deg, color="#ffb890", energy=2.0, angle=3.0, name="sun", shadow=True):
    d = bpy.data.lights.new(name, "SUN")
    d.energy = energy
    d.color = lin(color)[:3]
    d.angle = math.radians(angle)
    d.use_shadow = shadow
    if name == "rim":
        d.specular_factor = 0.0
    o = bpy.data.objects.new(name, d)
    o.rotation_euler = [math.radians(a) for a in rot_deg]
    bpy.context.scene.collection.objects.link(o)
    return o


def point(loc, color="#ffa550", watts=300, radius=0.3, shadow=False, name="pt"):
    d = bpy.data.lights.new(name, "POINT")
    d.energy = watts
    d.color = lin(color)[:3]
    d.shadow_soft_size = radius
    d.use_shadow = shadow
    o = bpy.data.objects.new(name, d)
    o.location = loc
    bpy.context.scene.collection.objects.link(o)
    return o


def spot(loc, target, color="#ffa550", watts=2000, size=70, blend=0.6, radius=0.5, shadow=False, name="spot"):
    d = bpy.data.lights.new(name, "SPOT")
    d.energy = watts
    d.color = lin(color)[:3]
    d.spot_size = math.radians(size)
    d.spot_blend = blend
    d.shadow_soft_size = radius
    d.use_shadow = shadow
    o = bpy.data.objects.new(name, d)
    o.location = loc
    v = Vector(target) - Vector(loc)
    o.rotation_euler = v.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    return o


def camera(loc, target, lens=35, clip=(0.1, 4000), roll=0.0):
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.clip_start, cd.clip_end = clip
    o = bpy.data.objects.new("cam", cd)
    o.location = loc
    v = Vector(target) - Vector(loc)
    o.rotation_euler = v.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    bpy.context.scene.camera = o
    return o


def setup_render(out, w=1920, h=1080, samples=48, exposure=0.0, glare=0.6, look="None", contrast=0):
    s = bpy.context.scene
    s.render.engine = "BLENDER_EEVEE_NEXT"
    s.render.resolution_x, s.render.resolution_y = w, h
    s.render.resolution_percentage = 100
    s.render.filepath = out
    s.render.image_settings.file_format = "PNG"
    ev = s.eevee
    ev.taa_render_samples = samples
    ev.use_raytracing = False
    ev.use_shadows = True
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = look
    s.view_settings.exposure = exposure
    s.render.film_transparent = False
    if glare > 0:
        s.use_nodes = True
        nt = s.node_tree
        nt.nodes.clear()
        rl = nt.nodes.new("CompositorNodeRLayers")
        gl = nt.nodes.new("CompositorNodeGlare")
        gl.glare_type = "FOG_GLOW"
        gl.quality = "MEDIUM"
        gl.threshold = 1.2
        gl.size = 7
        gl.mix = glare - 1.0
        cm = nt.nodes.new("CompositorNodeComposite")
        nt.links.new(rl.outputs["Image"], gl.inputs["Image"])
        nt.links.new(gl.outputs["Image"], cm.inputs["Image"])


def render():
    bpy.ops.render.render(write_still=True)
