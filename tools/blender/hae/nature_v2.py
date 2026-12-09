"""Nature kit v2 core: continuous swept limbs, procedural detail materials (bark / birch / rock / basalt / char / ash)
baked through c.bake_albedo with an extra height pass folded into the normal + AO maps, and alpha-masked leaf cards
with numpy-painted leaf / needle atlases (albedo + normal + ORM). Trees live here; ground cover in nature_ground.py,
rocks / cliffs / water / ember props in nature_rocks.py. Z up, ground at z=0, footprint centred on the origin.
Foliage GLBs keep the Wind colour attribute contract (ART_GUIDE 4e): R sway, G phase, B leaf mask."""
import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector

from hae import common as c

B = [(0, "x")]


def srgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


def lin(h):
    return c.rgba(h)


def mixc(a, b, t):
    a = a if isinstance(a, tuple) else lin(a)
    b = b if isinstance(b, tuple) else lin(b)
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3)) + (1.0,)


# ---------------------------------------------------------------- swept limbs


def sweep(mb, pts, radii, n, cols, lobes=None, tag=(0.0, 0.0), cap=True):
    """Continuous tube through pts (parallel-transport frames), radius per point, colour (hex or rgba) per point.
    lobes(t, theta) -> radius factor (root flares, gnarls). Open at the start, rounded pole at the end if cap."""
    P = [Vector(p) for p in pts]
    m = len(P)
    T = [(P[min(i + 1, m - 1)] - P[max(i - 1, 0)]).normalized() for i in range(m)]
    ref = Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0))
    u = T[0].cross(ref).normalized()
    rings = []
    for i, p in enumerate(P):
        u = (u - T[i] * u.dot(T[i])).normalized()
        v = T[i].cross(u)
        col = cols[i] if isinstance(cols, (list, tuple)) and not isinstance(cols[0], float) else cols
        col = lin(col) if isinstance(col, str) else col
        t = i / (m - 1)
        ring = []
        for k in range(n):
            th = 2 * math.pi * k / n
            r = radii[i] * (lobes(t, th) if lobes else 1.0)
            vert = mb.bm.verts.new(p + (u * math.cos(th) + v * math.sin(th)) * r)
            mb.colors[vert] = col
            mb.wtag[vert] = tag
            ring.append(vert)
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        mb._bridge(a, b, n)
    if cap:
        pole = mb.bm.verts.new(P[-1] + T[-1] * radii[-1] * 0.6)
        mb.colors[pole] = mb.colors[rings[-1][0]]
        mb.wtag[pole] = tag
        mb._bridge(rings[-1], [pole], n)


def curve(p0, p1, bend, k, rng=None, wob=0.0):
    """k+1 points from p0 to p1 bowed by vector `bend` (max at the middle) plus optional random wobble."""
    p0, p1, bend = Vector(p0), Vector(p1), Vector(bend)
    out = []
    for i in range(k + 1):
        t = i / k
        q = p0.lerp(p1, t) + bend * (4 * t * (1 - t))
        if rng and 0 < i < k:
            q += Vector((rng.uniform(-wob, wob), rng.uniform(-wob, wob), rng.uniform(-wob, wob) * .5))
        out.append(q)
    return out


def taper(r0, r1, k, power=1.0):
    return [r0 + (r1 - r0) * (i / k) ** power for i in range(k + 1)]


def flare(amount=0.35, height=0.18, count=5, phase=0.0):
    """Root-flare lobes near the base of a trunk."""
    def f(t, th):
        if t > height:
            return 1.0
        w = (1 - t / height) ** 2
        return 1.0 + amount * w * max(0.0, math.cos(count * th + phase)) ** 2 + 0.12 * w
    return f


def gnarl(amount=0.08, freq=3, phase=0.0):
    def f(t, th):
        return 1.0 + amount * math.sin(freq * th + phase + t * 9.0) * math.sin(t * 13.0 + phase)
    return f


# ---------------------------------------------------------------- detail materials


class _G:
    def __init__(self, nt):
        self.nt = nt
        self.obj = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]

    def node(self, kind, **kw):
        nd = self.nt.nodes.new(kind)
        for k, v in kw.items():
            setattr(nd, k, v)
        return nd

    def link(self, a, b):
        self.nt.links.new(a, b)

    def map(self, scale, vec=None):
        m = self.node("ShaderNodeMapping")
        m.inputs["Scale"].default_value = scale
        self.link(vec or self.obj, m.inputs["Vector"])
        return m.outputs["Vector"]

    def noise(self, vec, scale, detail=4.0, rough=0.55, out="Fac"):
        nz = self.node("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = scale
        nz.inputs["Detail"].default_value = detail
        nz.inputs["Roughness"].default_value = rough
        self.link(vec, nz.inputs["Vector"])
        return nz.outputs[out]

    def edge(self, vec, scale, rnd=1.0):
        v = self.node("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
        v.inputs["Scale"].default_value = scale
        v.inputs["Randomness"].default_value = rnd
        self.link(vec, v.inputs["Vector"])
        return v.outputs["Distance"]

    def warp(self, vec, scale, amt):
        nz = self.noise(vec, scale, 2.0, 0.5, "Color")
        sub = self.node("ShaderNodeVectorMath", operation="MULTIPLY_ADD")
        self.link(nz, sub.inputs[0])
        sub.inputs[1].default_value = (amt, amt, amt)
        self.link(vec, sub.inputs[2])
        return sub.outputs["Vector"]

    def math(self, op, a, b=0.0, clamp=False):
        m = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, x in enumerate((a, b)):
            if isinstance(x, (int, float)):
                m.inputs[i].default_value = x
            else:
                self.link(x, m.inputs[i])
        return m.outputs[0]

    def step(self, x, e0, e1, lo=0.0, hi=1.0):
        r = self.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        self.link(x, r.inputs["Value"])
        r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = e0, e1
        r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = lo, hi
        return r.outputs["Result"]

    def lerp(self, x, lo, hi):
        """lo + (hi - lo) * x"""
        return self.math("ADD", self.math("MULTIPLY", x, hi - lo), lo)

    def mix(self, fac, a, b):
        m = self.node("ShaderNodeMix", data_type="RGBA", blend_type="MIX")
        for i, x in ((0, fac), (6, a), (7, b)):
            if isinstance(x, tuple):
                m.inputs[i].default_value = x
            elif isinstance(x, (int, float)):
                m.inputs[i].default_value = x
            else:
                self.link(x, m.inputs[i])
        return m.outputs[2]

    def scale_col(self, col, f):
        v = self.node("ShaderNodeVectorMath", operation="SCALE")
        self.link(col, v.inputs[0])
        self.link(f, v.inputs["Scale"])
        return v.outputs["Vector"]

    def z(self):
        s = self.node("ShaderNodeSeparateXYZ")
        self.link(self.obj, s.inputs[0])
        return s.outputs["Z"]

    def up(self):
        g = self.node("ShaderNodeNewGeometry")
        s = self.node("ShaderNodeSeparateXYZ")
        self.link(g.outputs["Normal"], s.inputs[0])
        return s.outputs["Z"]


GLOW_RED, GLOW_AMBER = lin("glow_red"), lin("glow_amber")


def detail_material(name, kind, k=1.0):
    """Vertex colour (Col) x procedural surface detail; node HAE_H outputs a height value (baked separately)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.9
    g = _G(nt)
    vc = g.node("ShaderNodeVertexColor", layer_name="Col").outputs["Color"]
    if kind in ("bark", "char"):
        vec = g.warp(g.map((3.2 * k, 3.2 * k, 0.55 * k)), 2.0, 0.35)
        e = g.edge(vec, 1.0, 0.9)
        fiss = g.step(e, 0.0, 0.16, 1.0, 0.0)
        n1 = g.noise(g.map((5 * k, 5 * k, 1.2 * k)), 1.0, 6.0, 0.6)
        n2 = g.noise(g.obj, 28 * k, 2.0)
        f = g.math("MULTIPLY", g.lerp(fiss, 1.0, 0.42), g.lerp(n1, 0.78, 1.2))
        f = g.math("MULTIPLY", f, g.lerp(n2, 0.88, 1.1))
        col = g.scale_col(vc, f)
        h = g.math("ADD", g.math("MULTIPLY", fiss, -0.8), g.math("ADD", g.math("MULTIPLY", n1, 0.35), g.math("MULTIPLY", n2, 0.15)))
        if kind == "char":
            region = g.step(g.noise(g.obj, 0.9, 2.0), 0.56, 0.6)
            deep = g.step(e, 0.0, 0.05, 1.0, 0.0)
            glow = g.math("MULTIPLY", deep, region)
            col = g.mix(g.step(glow, 0.45, 0.5), col, GLOW_RED)
            core = g.math("MULTIPLY", g.step(e, 0.0, 0.022, 1.0, 0.0), region)
            col = g.mix(g.step(core, 0.45, 0.5), col, GLOW_AMBER)
    elif kind == "birch":
        n_m = g.noise(g.map((2.6 * k, 2.6 * k, 26 * k)), 1.0, 3.0, 0.5)
        marks = g.step(n_m, 0.56, 0.62)
        big = g.step(g.noise(g.map((1.1 * k, 1.1 * k, 2.4 * k)), 1.0, 3.0), 0.64, 0.7)
        peel = g.noise(g.map((4 * k, 4 * k, 9 * k)), 1.0, 5.0)
        base = g.scale_col(vc, g.lerp(peel, 0.86, 1.08))
        col = g.mix(g.math("MAXIMUM", g.math("MULTIPLY", marks, 0.85), g.math("MULTIPLY", big, 0.9)), base,
                    lin("#2B2723"))
        h = g.math("ADD", g.math("MULTIPLY", marks, -0.6), g.math("MULTIPLY", peel, 0.3))
    elif kind in ("rock", "basalt", "snow"):
        vec = g.warp(g.obj, 1.3 * k, 0.25)
        e = g.edge(g.map((0.5 * k, 0.5 * k, 0.7 * k), vec), 1.0, 1.0)
        crack = g.step(e, 0.0, 0.025 if kind != "basalt" else 0.04, 1.0, 0.0)
        crack = g.math("MULTIPLY", crack, g.step(g.noise(g.obj, 2.2 * k, 2.0), 0.35, 0.6))
        e2 = g.edge(g.map((2.4 * k, 2.4 * k, 3.0 * k), vec), 1.0, 1.0)
        crack2 = g.step(e2, 0.0, 0.02, 0.4, 0.0)
        crack2 = g.math("MULTIPLY", crack2, g.step(g.noise(g.obj, 3.1 * k, 2.0), 0.45, 0.65))
        strat = g.math("SINE", g.math("ADD", g.math("MULTIPLY", g.z(), 7.0 * k), g.math("MULTIPLY", g.noise(g.obj, 1.2 * k), 4.0)))
        strat = g.step(strat, -0.4, 0.9)
        blot = g.noise(g.obj, 1.4 * k, 3.0)
        grit = g.noise(g.obj, 38 * k, 2.0, 0.6)
        f = g.lerp(blot, 0.8, 1.18)
        f = g.math("MULTIPLY", f, g.lerp(strat, 0.92, 1.06))
        f = g.math("MULTIPLY", f, g.lerp(grit, 0.86, 1.12))
        f = g.math("MULTIPLY", f, g.lerp(g.math("MAXIMUM", crack, crack2), 1.0, 0.5))
        if kind == "snow":
            bw = g.node("ShaderNodeRGBToBW")
            g.link(vc, bw.inputs[0])
            snow = g.step(bw.outputs[0], 0.45, 0.6)
            f_snow = g.lerp(grit, 0.95, 1.03)
            f = g.math("ADD", f, g.math("MULTIPLY", snow, g.math("SUBTRACT", f_snow, f)))
        col = g.scale_col(vc, f)
        if kind == "rock":
            lich = g.math("MULTIPLY", g.step(g.noise(g.obj, 2.6 * k, 4.0), 0.6, 0.66), g.step(g.up(), 0.1, 0.6))
            col = g.mix(g.math("MULTIPLY", lich, 0.3), col, lin("#7E8460"))
        if kind == "basalt":
            region = g.step(g.noise(g.obj, 0.7 * k, 2.0), 0.5, 0.54)
            deep = g.math("MULTIPLY", g.step(e, 0.0, 0.03, 1.0, 0.0), region)
            col = g.mix(g.step(deep, 0.45, 0.5), col, GLOW_RED)
            core = g.math("MULTIPLY", g.step(e, 0.0, 0.012, 1.0, 0.0), region)
            col = g.mix(g.step(core, 0.45, 0.5), col, GLOW_AMBER)
        h = g.math("ADD", g.math("MULTIPLY", g.math("MAXIMUM", crack, crack2), -1.0),
                   g.math("ADD", g.math("MULTIPLY", blot, 0.3), g.math("ADD", g.math("MULTIPLY", strat, 0.25),
                                                                         g.math("MULTIPLY", grit, 0.2))))
    elif kind == "ash":
        n1 = g.noise(g.obj, 3.0 * k, 6.0, 0.6)
        n2 = g.noise(g.obj, 22 * k, 2.0)
        f = g.math("MULTIPLY", g.lerp(n1, 0.75, 1.2), g.lerp(n2, 0.85, 1.1))
        col = g.scale_col(vc, f)
        spots = g.step(g.noise(g.obj, 3.0 * k, 2.0), 0.66, 0.68)
        col = g.mix(spots, col, GLOW_RED)
        core = g.step(g.noise(g.obj, 3.0 * k, 2.0), 0.7, 0.72)
        col = g.mix(core, col, GLOW_AMBER)
        h = g.math("ADD", g.math("MULTIPLY", n1, 0.6), g.math("MULTIPLY", n2, 0.3))
    else:
        n1 = g.noise(g.obj, 6 * k, 5.0)
        col = g.scale_col(vc, g.lerp(n1, 0.85, 1.12))
        h = n1
    if kind in ("basalt", "char", "ash"):
        sep = g.node("ShaderNodeSeparateColor")
        g.link(vc, sep.inputs["Color"])
        col = g.mix(g.step(sep.outputs["Red"], 0.45, 0.55), col, vc)
    g.link(col, bsdf.inputs["Base Color"])
    hn = g.math("ADD", h, 0.0)
    hn.node.name = "HAE_H"
    return mat


# ---------------------------------------------------------------- bake + finish


def _px(img):
    return c._pixels(img)


def _height_pass(obj, size):
    """Bake the material's HAE_H output into a float array (size x size)."""
    nt = obj.active_material.node_tree
    out = nt.nodes["Material Output"]
    surface = out.inputs["Surface"].links[0].from_socket
    tex = nt.nodes.new("ShaderNodeTexImage")
    img = c._data_image("tmp_h", size)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 2
    scene.render.bake.margin = 6
    scene.render.bake.margin_type = "EXTEND"
    h = nt.nodes["HAE_H"].outputs[0]
    c._emit_bake(obj, nt, out, tex, img, [h, h, h])
    a = _px(img)[:, 0].reshape(size, size).copy()
    nt.links.new(surface, out.inputs["Surface"])
    for nd in [nd for nd in nt.nodes if nd.bl_idname in ("ShaderNodeCombineColor", "ShaderNodeEmission")] + [tex]:
        nt.nodes.remove(nd)
    bpy.data.images.remove(img)
    return a


def _fold_height(obj, hmap, strength, cavity):
    """Add the height map's gradient to the baked normal map and its cavities to the ORM occlusion."""
    size = hmap.shape[0]
    h = c._blur(hmap.astype(np.float32), 1)
    lo, hi = np.percentile(h, (2, 98))
    h = (h - lo) / max(hi - lo, 1e-5)
    nimg = bpy.data.images.get(f"{obj.name}_normal")
    if nimg is not None and nimg.size[0] == size:
        px = _px(nimg).reshape(size, size, 4)
        nv = px[..., :3] * 2 - 1
        gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
        gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
        nv[..., 0] -= gx * strength * size / 512
        nv[..., 1] -= gy * strength * size / 512
        nv /= np.linalg.norm(nv, axis=-1, keepdims=True)
        px[..., :3] = nv * 0.5 + 0.5
        nimg.pixels.foreach_set(px.ravel())
        nimg.pack()
    oimg = bpy.data.images.get(f"{obj.name}_orm")
    if oimg is not None and cavity:
        s = oimg.size[0]
        hh = h if s == size else h.reshape(s, size // s, s, size // s).mean((1, 3))
        cav = np.clip((c._blur(hh, 3) - hh) * 3.0, 0, 1)
        px = _px(oimg).reshape(s, s, 4)
        px[..., 0] *= 1 - cavity * cav
        oimg.pixels.foreach_set(px.ravel())
        oimg.pack()


def wind_attr(obj, power, base, z1, leaf=None, phase=None):
    """(Re)write the Wind attribute with a shared crown height z1 (bark and leaves sway together)."""
    me = obj.data
    a = me.color_attributes.get("Wind") or me.color_attributes.new("Wind", "FLOAT_COLOR", "CORNER")
    old = [tuple(d.color) for d in a.data] if a.domain == "CORNER" else None
    for li, loop in enumerate(me.loops):
        z = me.vertices[loop.vertex_index].co.z
        r = max(0.0, min(1.0, (z - base) / max(z1 - base, 1e-3))) ** power
        g = phase[loop.vertex_index] if phase else (old[li][1] if old else 0.0)
        b = leaf[loop.vertex_index] if leaf else (old[li][2] if old else 0.0)
        a.data[li].color = (r, g, b, 1.0)
    me.color_attributes.active_color = a


def bake_static(mb, name, size, kind, wear, pbr="full", wind=None, emissive=False, decimate=None, hstrength=2.5,
                cavity=0.35, k=1.0, proxy=True):
    """MeshBuilder -> baked single-material object (not exported). kind selects the detail material."""
    obj = mb.to_object(name, skinned=False, wind=wind)
    obj.data.materials.append(detail_material(f"mat_{name}", kind, k))
    c.finalize(obj)
    if decimate and len(obj.data.polygons) > decimate:
        md = obj.modifiers.new("dec", "DECIMATE")
        md.ratio = decimate / sum(len(p.vertices) - 2 for p in obj.data.polygons)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier="dec")
        bpy.ops.object.shade_smooth_by_angle(angle=0.87)
    if proxy and mb.proxy_idx:
        c.proxy_normals(obj, mb.proxy_idx)
    c.smart_uv(obj)
    hmap = _height_pass(obj, size)
    c.bake_albedo(obj, size, wear=wear, pbr=pbr, emissive=emissive)
    _fold_height(obj, hmap, hstrength if pbr == "full" else 0.0, cavity)
    obj.data.color_attributes.remove(obj.data.color_attributes["Col"])
    if wind:
        obj.data.color_attributes.active_color = obj.data.color_attributes["Wind"]
    return obj


def export(pbr=True, wind=False):
    c.STATE.update(pbr=pbr, wind=wind)
    print(f"[hae] tris={c.tri_count()} pbr={pbr} wind={wind}")
    c.export_glb(c.parse_out())


# ---------------------------------------------------------------- leaf atlases (numpy painting, sRGB space)


def _seg_dist(xx, yy, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    t = np.clip(((xx - ax) * dx + (yy - ay) * dy) / max(dx * dx + dy * dy, 1e-6), 0, 1)
    return np.hypot(xx - ax - t * dx, yy - ay - t * dy), t


class Canvas:
    """RGBA albedo + normal + occlusion, painted back to front. Array rows = V (upwards), columns = U."""

    def __init__(self, size):
        self.s = size
        self.col = np.zeros((size, size, 3), np.float32)
        self.a = np.zeros((size, size), np.float32)
        self.n = np.zeros((size, size, 3), np.float32)
        self.n[..., 2] = 1
        self.ao = np.ones((size, size), np.float32)

    def _win(self, x, y, r):
        s = self.s
        x0, x1 = max(0, int(x - r)), min(s, int(x + r) + 1)
        y0, y1 = max(0, int(y - r)), min(s, int(y + r) + 1)
        if x0 >= x1 or y0 >= y1:
            return None
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        return (slice(y0, y1), slice(x0, x1)), xx + 0.5, yy + 0.5

    def _put(self, sl, alpha, col, nrm, occ=None):
        al = alpha[..., None]
        self.col[sl] = self.col[sl] * (1 - al) + col * al
        self.n[sl] = self.n[sl] * (1 - al) + nrm * al
        self.a[sl] = np.maximum(self.a[sl], alpha)
        if occ is not None:
            self.ao[sl] = self.ao[sl] * (1 - alpha) + occ * alpha

    def stroke(self, p0, p1, r0, r1, col, shade=1.0):
        """Tapered twig / stem / needle segment."""
        w = self._win((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / 2 + max(r0, r1) + 2)
        if w is None:
            return
        sl, xx, yy = w
        d, t = _seg_dist(xx, yy, p0, p1)
        r = r0 + (r1 - r0) * t
        alpha = np.clip(r - d + 0.5, 0, 1)
        if not alpha.any():
            return
        across = np.clip(d / np.maximum(r, 0.5), 0, 1)
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        ln = max(math.hypot(dx, dy), 1e-5)
        sx, sy = -dy / ln, dx / ln
        sgn = np.sign((xx - p0[0]) * sx + (yy - p0[1]) * sy)
        nrm = np.stack([sx * sgn * across * 0.8, sy * sgn * across * 0.8, np.sqrt(np.clip(1 - (across * 0.8) ** 2, 0, 1))], -1)
        cc = np.asarray(col, np.float32) * shade * (1.0 - 0.25 * across)[..., None]
        self._put(sl, alpha, cc, nrm, 0.9)

    def leaf(self, x, y, ang, L, W, col, shade=1.0, rng=None, pow_=0.75, tipcurl=0.0, vein=0.12, serr=0.0, lobes=0):
        """Ovate leaf from base (x, y) along ang: lit/shadow halves along the midrib, rim darkening, side veins;
        lobes > 0 cuts rounded oak-like lobes into the margin."""
        w = self._win(x + math.cos(ang) * L / 2, y + math.sin(ang) * L / 2, L / 2 + W + 2)
        if w is None:
            return
        sl, xx, yy = w
        ca, sa = math.cos(ang), math.sin(ang)
        dx, dy = xx - x, yy - y
        u = (dx * ca + dy * sa) / L
        v0 = (-dx * sa + dy * ca)
        v0 = v0 - tipcurl * L * np.clip(u, 0, 1) ** 2
        v = v0 / W
        uc = np.clip(u, 0, 1)
        prof = np.where((u > 0) & (u < 1), np.sin(np.pi * uc ** pow_), 0.0)
        if serr:
            prof = prof * (1 - serr * (0.5 + 0.5 * np.sin(uc * 40)))
        if lobes:
            prof = prof * (0.58 + 0.42 * np.abs(np.cos((uc * 0.92 + 0.04) * lobes * np.pi)) ** 0.6)
        alpha = np.clip((prof - np.abs(v)) * W / 1.1, 0, 1)
        if not alpha.any():
            return
        rel = np.clip(np.abs(v) / np.maximum(prof, 1e-3), 0, 1)
        side = np.where(v > 0, 1.08, 0.88)
        mid = np.exp(-(v0 / 1.2) ** 2) * (u < 0.92)
        veins = np.clip(np.sin((u * 1.0 - np.abs(v) * 0.35) * 30.0), 0, 1) ** 8 * (rel < 0.85) * vein
        tone = (0.82 + 0.26 * uc) * side * (1 - 0.22 * rel ** 3) * (1 + vein * 1.2 * mid + veins)
        cc = np.asarray(col, np.float32)[None, None, :] * (tone * shade)[..., None]
        nu = (uc - 0.45) * 0.5
        nv = np.sign(v) * (0.25 + 0.35 * rel)
        nx, ny = nu * ca - nv * sa, nu * sa + nv * ca
        nrm = np.stack([nx, ny, np.ones_like(nx)], -1)
        nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
        self._put(sl, alpha, cc, nrm, 0.75 + 0.25 * shade)

    def dot(self, x, y, r, col, shade=1.0, hl=0.35):
        """Berry / blossom centre: shaded sphere with a highlight."""
        w = self._win(x, y, r + 2)
        if w is None:
            return
        sl, xx, yy = w
        dx, dy = (xx - x) / r, (yy - y) / r
        d2 = dx * dx + dy * dy
        alpha = np.clip((1 - np.sqrt(d2)) * r / 1.1, 0, 1)
        nz = np.sqrt(np.clip(1 - d2, 0, 1))
        lit = np.clip(0.55 + 0.45 * (-dx * 0.5 + dy * 0.6 + nz * 0.6), 0, 1.2)
        spec = np.exp(-((dx + 0.35) ** 2 + (dy - 0.4) ** 2) / 0.03) * hl
        cc = np.asarray(col, np.float32) * (lit * shade)[..., None] + spec[..., None]
        self._put(sl, alpha, cc, np.stack([dx * 0.7, dy * 0.7, nz + 0.3], -1), 0.9)

    def petal_flower(self, x, y, r, col, centre, petals=5, rng=None, shade=1.0):
        rot = rng.uniform(0, 6.28) if rng else 0.0
        for i in range(petals):
            a = rot + 6.2832 * i / petals
            self.leaf(x, y, a, r, r * 0.42, col * np.float32(rng.uniform(0.92, 1.05) if rng else 1), shade, pow_=0.55,
                      vein=0.05)
        self.dot(x, y, r * 0.28, centre, shade, 0.1)

    def finish(self, bleed=True):
        """Bleed leaf colour into transparent texels (clean mips) and return albedo / normal / ORM arrays."""
        col = self.col.copy()
        if bleed:
            acc, w = col * self.a[..., None], self.a.copy()
            for r in (2, 6, 16, 40):
                bc = np.stack([c._blur(acc[..., i], r) for i in range(3)], -1)
                bw = c._blur(w, r)[..., None]
                fill = bc / np.maximum(bw, 1e-5)
                hole = (self.a < 0.5)[..., None] & (bw > 1e-4)
                col = np.where(hole & (w[..., None] < 0.5), fill, col)
                w = np.maximum(w, (bw[..., 0] > 1e-4).astype(np.float32) * 0.5)
                acc = col * w[..., None]
        alb = np.concatenate([np.clip(col, 0, 1), self.a[..., None]], -1)
        nrm = np.concatenate([self.n * 0.5 + 0.5, np.ones_like(self.a)[..., None]], -1)
        return alb, nrm, self.ao


def atlas(style, seed, size=1024):
    """2 x 2 cells (cell 0/1 sunlit variants, 2/3 shaded variants) of a twig spray in the given style.
    Card UV v = 0 is the twig base (attach end)."""
    rng = random.Random(seed)
    cv = Canvas(size)
    S = size // 2
    pal = [srgb(h) for h in STYLE[style]["leaf"]]
    st = STYLE[style]
    for ci in range(4):
        ox, oy = (ci % 2) * S, (ci // 2) * S
        shaded = ci >= 2
        tint = np.array(st.get("shade_tint", (0.6, 0.62, 0.68)), np.float32) if shaded else np.ones(3, np.float32)
        _spray(cv, rng, ox, oy, S, st, [p * tint for p in pal], shaded)
    return cv.finish()


def _spray(cv, rng, ox, oy, S, st, pal, shaded):
    form = st["form"]
    bark = srgb(st.get("twig", "#4A3A2A")) * (0.7 if shaded else 1.0)
    m = 0.06 * S
    if form == "needles":
        _needle_spray(cv, rng, ox, oy, S, st, pal, bark, shaded)
        return
    if form == "frond":
        _frond(cv, rng, ox, oy, S, st, pal, shaded)
        return
    if form == "flowers":
        _flower_stalks(cv, rng, ox, oy, S, st, pal, shaded)
        return
    if form == "grain":
        _grain_stalks(cv, rng, ox, oy, S, st, pal, shaded)
        return
    if form == "crop_leaf":
        _crop_leaf(cv, rng, ox, oy, S, st, pal, shaded)
        return
    if form == "strand":
        x = ox + S * 0.5
        segs = [(x + rng.uniform(-6, 6), oy + S * k / 6) for k in range(7)]
        for p0, p1 in zip(segs, segs[1:]):
            cv.stroke((p0[0], p0[1]), (p1[0], p1[1]), 3.5, 2.5, bark)
        L0 = st["L"] * S
        for k in range(st["count"]):
            t = rng.uniform(0.02, 0.97)
            yy = oy + S * t
            xx = x + rng.uniform(-4, 4)
            side = rng.choice((-1, 1))
            ang = math.pi / 2 + side * rng.uniform(0.25, 0.7)
            L = L0 * rng.uniform(0.75, 1.15) * (1 - 0.35 * t)
            cv.leaf(xx, yy, ang, L, L * st["W"], rng.choice(pal), rng.uniform(0.72, 1.05), pow_=0.9,
                    tipcurl=side * 0.08, vein=0.06)
        return
    # broadleaf twig spray: main twig from the bottom centre, side twigs, leaves along all twigs
    base = (ox + S * 0.5 + rng.uniform(-S * .05, S * .05), oy + m * 0.4)
    tip = (ox + S * 0.5 + rng.uniform(-S * .12, S * .12), oy + S * 0.78)
    twigs = [(base, tip, 5.0, 2.0)]
    for _ in range(st.get("forks", 6)):
        t = rng.uniform(0.2, 0.75)
        p = (base[0] + (tip[0] - base[0]) * t, base[1] + (tip[1] - base[1]) * t)
        side = rng.choice((-1, 1))
        ang = math.pi / 2 + side * rng.uniform(0.8, 1.45)
        ln = S * rng.uniform(0.3, 0.44)
        q = (p[0] + math.cos(ang) * ln, p[1] + math.sin(ang) * ln)
        q = (min(max(q[0], ox + m), ox + S - m), min(max(q[1], oy + m), oy + S - m))
        twigs.append((p, q, 3.2, 1.4))
    for p0, p1, r0, r1 in twigs:
        cv.stroke(p0, p1, r0, r1, bark)
    leaves = []
    L0 = st["L"] * S
    cx, cy = ox + S * 0.5, oy + S * 0.52
    lens = [math.hypot(q[0] - p[0], q[1] - p[1]) for p, q, _, _ in twigs]
    for k in range(st["count"] * 3):
        if k % 2:
            rr, aa = math.sqrt(rng.random()) * S * 0.36, rng.uniform(0, 6.2832)
            x, y = cx + math.cos(aa) * rr, cy + math.sin(aa) * rr * 1.05
            ta = math.pi / 2
        else:
            i = rng.choices(range(len(twigs)), weights=lens)[0]
            p0, p1 = twigs[i][0], twigs[i][1]
            t = rng.uniform(0.15, 1.0)
            x, y = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t
            ta = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        ra = math.atan2(y - cy, x - cx) if math.hypot(x - cx, y - cy) > S * 0.06 else ta
        dv = (math.cos(ta) * 0.45 + math.cos(ra) * 0.55, math.sin(ta) * 0.45 + math.sin(ra) * 0.55)
        ang = math.atan2(dv[1], dv[0]) + rng.uniform(-0.9, 0.9)
        L = L0 * rng.uniform(0.8, 1.2)
        leaves.append((rng.random(), x, y, ang, L))
    leaves.sort()
    for depth, x, y, ang, L in leaves:
        ex, ey = x + math.cos(ang) * L, y + math.sin(ang) * L
        for _ in range(3):
            if ox + 4 < ex < ox + S - 4 and oy + 4 < ey < oy + S - 4:
                break
            L *= 0.7
            ex, ey = x + math.cos(ang) * L, y + math.sin(ang) * L
        sh = (0.7 + 0.35 * depth) * (0.85 if shaded else 1.0)
        cv.leaf(x, y, ang, L, L * st["W"], rng.choice(pal), sh, pow_=st.get("pow", 0.75), tipcurl=rng.uniform(-.08, .08),
                serr=st.get("serr", 0.0), lobes=st.get("lobes", 0))
    for kind in ("fruit", "bloom"):
        if kind not in st:
            continue
        spec = st[kind]
        cols = [srgb(h) for h in spec["cols"]]
        for _ in range(spec["count"]):
            _, x, y, ang, L = rng.choice(leaves)
            px, py = x + math.cos(ang) * L * rng.uniform(.1, .5), y + math.sin(ang) * L * rng.uniform(.1, .5)
            if kind == "fruit":
                for j in range(rng.randint(2, 4)):
                    cv.dot(px + rng.uniform(-9, 9), py + rng.uniform(-9, 9), spec["r"] * S * rng.uniform(.8, 1.1),
                           rng.choice(cols), 0.75 if shaded else 1.0)
            else:
                cv.petal_flower(px, py, spec["r"] * S * rng.uniform(.8, 1.2), rng.choice(cols) * (0.75 if shaded else 1.0),
                                srgb(spec.get("centre", "#E8C860")), spec.get("petals", 5), rng)


def _frond(cv, rng, ox, oy, S, st, pal, shaded):
    """Fern frond: curved rachis up the cell, paired serrated pinnae shrinking to the tip."""
    rach = srgb("#4E6A2E") * (0.7 if shaded else 1.0)
    bend = rng.uniform(-0.08, 0.08) * S
    pts = [(ox + S * 0.5 + bend * math.sin(math.pi * k / 10), oy + 6 + (S - 14) * k / 10) for k in range(11)]
    pin = []
    for k in range(st["count"]):
        t = (k + 0.5) / st["count"]
        i = min(9, int(t * 10))
        f = t * 10 - i
        x = pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f
        y = pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f
        L = S * st["L"] * math.sin(math.pi * (0.12 + 0.88 * t)) ** 0.7 * (1.05 - 0.4 * t)
        for side in (-1, 1):
            a = math.pi / 2 + side * (1.05 - 0.35 * t) + rng.uniform(-.08, .08)
            pin.append((rng.random(), x, y, a, L))
    for p0, p1 in zip(pts, pts[1:]):
        cv.stroke(p0, p1, 3.2, 2.4, rach)
    pin.sort()
    for depth, x, y, a, L in pin:
        cv.leaf(x, y, a, L, L * st["W"], rng.choice(pal), 0.78 + 0.3 * depth, pow_=0.95, serr=0.35, vein=0.15,
                tipcurl=0.05)


def _flower_stalks(cv, rng, ox, oy, S, st, pal, shaded):
    """Wildflower clump: stems fanning from the bottom centre with narrow leaves, blossoms at the top."""
    stem = srgb("#4A6A30") * (0.7 if shaded else 1.0)
    sh = 0.72 if shaded else 1.0
    bloom = [srgb(h) for h in st["bloom"]["cols"]]
    heads = []
    for k in range(st["count"]):
        x0 = ox + S * 0.5 + rng.uniform(-S * .08, S * .08)
        tx = ox + S * rng.uniform(0.15, 0.85)
        ty = oy + S * rng.uniform(0.6, 0.9)
        mid = ((x0 + tx) / 2 + rng.uniform(-12, 12), oy + (ty - oy) * 0.5)
        cv.stroke((x0, oy + 4), mid, 2.6, 2.0, stem)
        cv.stroke(mid, (tx, ty), 2.0, 1.4, stem)
        for _ in range(2):
            u = rng.uniform(0.1, 0.5)
            lx, ly = x0 + (mid[0] - x0) * u * 2, oy + 4 + (mid[1] - oy) * u * 2
            cv.leaf(lx, ly, math.pi / 2 + rng.choice((-1, 1)) * rng.uniform(0.4, 0.9), S * 0.16, S * 0.025,
                    rng.choice(pal), sh * rng.uniform(.8, 1.0), pow_=0.9, vein=0.08)
        heads.append((tx, ty))
    spec = st["bloom"]
    for tx, ty in heads:
        if spec.get("spike"):
            for j in range(9):
                cv.dot(tx + rng.uniform(-6, 6), ty - 30 + j * 7, spec["r"] * S * (1 - j / 14), rng.choice(bloom) * sh, 1.0,
                       0.12)
        else:
            cv.petal_flower(tx, ty, spec["r"] * S * rng.uniform(.85, 1.15), rng.choice(bloom) * sh,
                            srgb(spec.get("centre", "#E0B030")), spec.get("petals", 5), rng)


def _grain_stalks(cv, rng, ox, oy, S, st, pal, shaded):
    """Ripe cereal clump: straw stalks fanning slightly from the bottom, two thin blades each, plump grain ears of
    paired kernels with awns at the top (wheat / barley)."""
    sh = 0.72 if shaded else 1.0
    straw = srgb(st.get("straw", "#B89A52")) * sh
    blade = srgb(st.get("blade", "#9A9248")) * sh
    stalks = []
    for k in range(st["count"]):
        x0 = ox + S * (0.5 + rng.uniform(-0.12, 0.12))
        tx = ox + S * (0.12 + 0.76 * (k + rng.uniform(0.2, 0.8)) / st["count"])
        ty = oy + S * rng.uniform(0.74, 0.86)
        stalks.append((rng.random(), x0, tx, ty))
    stalks.sort()
    for depth, x0, tx, ty in stalks:
        d = 0.8 + 0.3 * depth
        mid = ((x0 + tx) / 2 + rng.uniform(-4, 4), oy + (ty - oy) * 0.5)
        cv.stroke((x0, oy + 2), mid, 2.4, 2.0, straw * d)
        cv.stroke(mid, (tx, ty), 2.0, 1.5, straw * d)
        for _ in range(2):
            u = rng.uniform(0.12, 0.45)
            lx, ly = x0 + (mid[0] - x0) * u * 2, oy + 2 + (mid[1] - oy) * u * 2
            cv.leaf(lx, ly, math.pi / 2 + rng.choice((-1, 1)) * rng.uniform(0.25, 0.6), S * 0.2, S * 0.018, blade * d,
                    rng.uniform(.8, 1.0), pow_=0.9, vein=0.05, tipcurl=rng.uniform(-.15, .15))
        ang = math.atan2(ty - mid[1], tx - mid[0])
        ca, sa = math.cos(ang), math.sin(ang)
        n = st.get("kernels", 9)
        Lk = S * st["L"]
        for j in range(n):
            t = j / (n - 1)
            px, py = tx + ca * Lk * 0.55 * t, ty + sa * Lk * 0.55 * t
            sc = 1.0 - 0.45 * t * t
            for side in (-1, 1):
                a = ang + side * 0.42
                col = rng.choice(pal) * d
                cv.leaf(px, py, a, Lk * 0.24 * sc, Lk * 0.1 * sc, col, 1.0, pow_=0.6, vein=0.04)
                if st.get("awns"):
                    ex, ey = px + math.cos(a) * Lk * 0.2, py + math.sin(a) * Lk * 0.2
                    cv.stroke((ex, ey), (ex + math.cos(ang + side * 0.12) * Lk * 0.45,
                                         ey + math.sin(ang + side * 0.12) * Lk * 0.45), 0.7, 0.35, col * 0.95)


def _crop_leaf(cv, rng, ox, oy, S, st, pal, shaded):
    """One broad, rounded, heavily veined vegetable leaf filling the cell (cabbage / kale), base at v = 0."""
    sh = 0.7 if shaded else 1.0
    col = rng.choice(pal) * sh
    L = S * rng.uniform(0.86, 0.94)
    cv.leaf(ox + S * 0.5, oy + 3, math.pi / 2, L, L * st["W"], col, 1.0, pow_=0.55, vein=0.32, serr=st.get("serr", 0.0))
    rib = srgb(st.get("rib", "#C8D8A8")) * sh
    cv.stroke((ox + S * 0.5, oy + 3), (ox + S * 0.5 + rng.uniform(-4, 4), oy + 3 + L * 0.8), 5.0, 1.2, rib)
    for k in range(5):
        t = 0.15 + 0.14 * k
        y = oy + 3 + L * t
        for side in (-1, 1):
            ln = L * st["W"] * 0.62 * math.sin(math.pi * t ** 0.55)
            cv.stroke((ox + S * 0.5, y), (ox + S * 0.5 + side * ln, y + L * 0.12), 1.8, 0.6, rib * 0.95)


def _needle_spray(cv, rng, ox, oy, S, st, pal, bark, shaded):
    """Conifer spray: main twig up the cell, side twigs, dense needles both sides; snow clumps on top (style 'snow')."""
    base = (ox + S * 0.5, oy + 4)
    tip = (ox + S * 0.5 + rng.uniform(-S * .04, S * .04), oy + S * 0.94)
    twigs = [(base, tip)]
    for k in range(st.get("forks", 6)):
        t = 0.15 + 0.7 * k / max(1, st.get("forks", 6) - 1)
        p = (base[0] + (tip[0] - base[0]) * t, base[1] + (tip[1] - base[1]) * t)
        side = 1 if k % 2 else -1
        ang = math.pi / 2 + side * rng.uniform(0.7, 1.0)
        ln = S * (0.5 - 0.3 * t) * rng.uniform(0.85, 1.1)
        q = (p[0] + math.cos(ang) * ln, p[1] + math.sin(ang) * ln)
        q = (min(max(q[0], ox + 0.1 * S), ox + 0.9 * S), q[1])
        twigs.append((p, q))
        for _ in range(2):
            u = rng.uniform(0.3, 0.7)
            pp = (p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u)
            a2 = ang + rng.choice((-1, 1)) * rng.uniform(0.5, 0.8)
            l2 = ln * rng.uniform(0.3, 0.45)
            twigs.append((pp, (pp[0] + math.cos(a2) * l2, pp[1] + math.sin(a2) * l2)))
    needles = []
    nl = st["L"] * S
    for p0, p1 in twigs:
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        ln = math.hypot(dx, dy)
        ta = math.atan2(dy, dx)
        cnt = int(ln / 2.4)
        for k in range(cnt):
            t = k / cnt
            x, y = p0[0] + dx * t, p0[1] + dy * t
            for side in (-1, 1):
                a = ta + side * rng.uniform(0.6, 1.0)
                L = nl * rng.uniform(0.75, 1.1) * (1 - 0.35 * t)
                needles.append((rng.random(), x, y, a, L))
    for p0, p1 in twigs:
        cv.stroke(p0, p1, 3.0, 1.2, bark)
    needles.sort()
    for depth, x, y, a, L in needles:
        col = rng.choice(pal) * np.float32(0.72 + 0.38 * depth)
        cv.stroke((x, y), (x + math.cos(a) * L, y + math.sin(a) * L), 2.2, 0.8, col)
    if st.get("snow"):
        sn = [srgb(h) for h in st.get("snow_cols", ("#DDE6EE", "#EEF3F8", "#C9D5E2"))]
        for p0, p1 in twigs:
            n_s = int(math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / st.get("snow_step", 26))
            for k in range(n_s):
                t = (k + rng.uniform(.2, .8)) / max(n_s, 1)
                x, y = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t + 5
                col = rng.choice(sn) * (0.8 if shaded else 1.0)
                for j in range(st.get("snow_dots", 3)):
                    cv.dot(x + rng.uniform(-9, 9), y + rng.uniform(-3, 6), rng.uniform(9, 16), col, 1.0, 0.04)


STYLE = {
    "fern": {"form": "frond", "L": 0.26, "W": 0.24, "count": 16, "leaf": ("#3E6A2E", "#4A7834", "#578440", "#35602A",
                                                                         "#628A42")},
    "fl_purple": {"form": "flowers", "count": 7, "leaf": ("#4A6E34", "#567A3A"),
                  "bloom": {"r": 0.03, "spike": True, "cols": ("#7A4FA8", "#8E62BC", "#A57CD0", "#6A4294")}},
    "fl_white": {"form": "flowers", "count": 8, "leaf": ("#4A6E34", "#567A3A"),
                 "bloom": {"r": 0.07, "petals": 11, "cols": ("#ECE6DA", "#F4F0E8", "#DCD6CA"), "centre": "#E2B032"}},
    "fl_yellow": {"form": "flowers", "count": 8, "leaf": ("#4A6E34", "#567A3A"),
                  "bloom": {"r": 0.055, "petals": 5, "cols": ("#E8B828", "#F0C838", "#D8A41E"), "centre": "#B8861A"}},
    "autumn": {"form": "broad", "L": 0.17, "W": 0.46, "count": 13, "leaf": ("#9A4122", "#AE5A28", "#BD772E", "#C08F3A",
                                                                            "#8A3A20", "#A86A30")},
    "autumn_gold": {"form": "broad", "L": 0.17, "W": 0.5, "count": 13, "leaf": ("#B07A2A", "#C09234", "#9E6A24", "#C7A245",
                                                                                 "#8E6A2C", "#A8562A")},
    "blossom": {"form": "broad", "L": 0.14, "W": 0.45, "count": 14, "leaf": ("#56703A", "#61803F", "#4B6633"),
                "bloom": {"count": 34, "r": 0.05, "cols": ("#E7A6BF", "#F0C3D3", "#D98AA8", "#F5DCE5"), "centre": "#E6C35A"},
                "shade_tint": (0.66, 0.62, 0.74)},
    "birch": {"form": "broad", "L": 0.11, "W": 0.62, "count": 16, "pow": 0.66,
              "leaf": ("#5F8236", "#6F9140", "#7E9C46", "#55752F", "#8AA24C")},
    "willow": {"form": "strand", "L": 0.16, "W": 0.2, "count": 80, "leaf": ("#5F7C38", "#6E8B40", "#809A4A", "#55712F")},
    "willow_crown": {"form": "broad", "L": 0.14, "W": 0.2, "count": 18, "pow": 0.9,
                     "leaf": ("#5F7C38", "#6E8B40", "#809A4A", "#55712F")},
    "oak": {"form": "broad", "L": 0.16, "W": 0.46, "count": 13, "pow": 0.85, "lobes": 3.5, "forks": 7,
            "leaf": ("#527430", "#618236", "#70903C", "#486A2C", "#809C44", "#66802F"), "twig": "#4A3828",
            "shade_tint": (0.6, 0.64, 0.6)},
    "bush_green": {"form": "broad", "L": 0.105, "W": 0.56, "count": 17, "serr": 0.1, "forks": 7,
                   "leaf": ("#4B6E2E", "#5A7D34", "#6A8C3C", "#41622A", "#789844"), "shade_tint": (0.6, 0.64, 0.6)},
    "green": {"form": "broad", "L": 0.12, "W": 0.5, "count": 15, "leaf": ("#456A32", "#527838", "#618642", "#3C5C2E",
                                                                         "#667F3C")},
    "berry": {"form": "broad", "L": 0.12, "W": 0.52, "count": 14, "leaf": ("#3E6230", "#4A7036", "#577C3C", "#36572C"),
              "fruit": {"count": 16, "r": 0.03, "cols": ("#8E1F2C", "#A8283A", "#6E1A2A")}},
    "flowering": {"form": "broad", "L": 0.12, "W": 0.5, "count": 13, "leaf": ("#456A32", "#527838", "#618642"),
                  "bloom": {"count": 18, "r": 0.045, "cols": ("#E3C04A", "#F0D46A", "#E8E0CC", "#D98AA8"),
                            "centre": "#C8862A"}},
    "wheat": {"form": "grain", "L": 0.2, "count": 15, "kernels": 9, "awns": True, "straw": "#BFA05A", "blade": "#A49A52",
              "leaf": ("#D2AE58", "#DDB964", "#C9A04C", "#E3C472", "#BF9746"), "shade_tint": (0.66, 0.64, 0.62)},
    "cabbage": {"form": "crop_leaf", "W": 0.5, "serr": 0.06, "rib": "#BFD1A2",
                "leaf": ("#5E8C52", "#6A9858", "#557F4E", "#7AA562"), "shade_tint": (0.62, 0.68, 0.66)},
    "pine": {"form": "needles", "L": 0.095, "forks": 8, "leaf": ("#2F5230", "#3A6236", "#466E3A", "#284A2A", "#557A3E"),
             "twig": "#3E2E22", "shade_tint": (0.62, 0.68, 0.64)},
    "pine_snow": {"form": "needles", "L": 0.095, "forks": 8, "snow": True, "snow_step": 24, "snow_dots": 2,
                  "snow_cols": ("#ECEEEC", "#F6F7F5", "#DADFDF"),
                  "leaf": ("#2E5432", "#38603A", "#446C40", "#284A2C"), "twig": "#3E2E22", "shade_tint": (0.6, 0.66, 0.6)},
}


def atlas_material(name, alb, nrm, ao, rough=0.72, normal=True):
    """Alpha-masked (glTF MASK via Round), double-sided leaf material from painted arrays."""
    size = alb.shape[0]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = False
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    img = bpy.data.images.new(f"{name}_albedo", size, size, alpha=True)
    img.alpha_mode = "STRAIGHT"
    img.pixels.foreach_set(alb.astype(np.float32).ravel())
    img.pack()
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = img
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    rnd = nt.nodes.new("ShaderNodeMath")
    rnd.operation = "ROUND"
    nt.links.new(t.outputs["Alpha"], rnd.inputs[0])
    nt.links.new(rnd.outputs[0], bsdf.inputs["Alpha"])
    try:
        mat.surface_render_method = "DITHERED"
    except (AttributeError, TypeError):
        pass
    h = size // 2
    orm = np.ones((h, h, 4), np.float32)
    orm[..., 0] = ao.reshape(h, 2, h, 2).mean((1, 3))
    orm[..., 1] = rough
    orm[..., 2] = 0.0
    oi = c._data_image(f"{name}_orm", h)
    oi.pixels.foreach_set(orm.ravel())
    oi.pack()
    to = nt.nodes.new("ShaderNodeTexImage")
    to.image = oi
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(to.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    grp = nt.nodes.new("ShaderNodeGroup")
    grp.node_tree = c._gltf_output_group()
    nt.links.new(sep.outputs["Red"], grp.inputs["Occlusion"])
    if normal:
        ni = c._data_image(f"{name}_normal", size)
        ni.pixels.foreach_set(nrm.astype(np.float32).ravel())
        ni.pack()
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = ni
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


class Cards:
    """Leaf cards (bent quads) mapped into atlas cells, with per-vertex normals and wind phase."""

    def __init__(self):
        self.v, self.f, self.uv, self.nrm, self.ph = [], [], [], [], []

    def card(self, base, d, s, L, W, cell, phase, droop=0.12, normal=None, rows=3, cup=0.0):
        """base: attach point (UV v = 0); d: growth direction; s: width direction; droop bends the tip down;
        cup lifts both side edges (troughed leaf spray). normal(p) -> outward normal for shading."""
        d, s = Vector(d).normalized(), Vector(s)
        s = (s - d * s.dot(d)).normalized()
        cu, cvv = (cell % 2) * 0.5, (cell // 2) * 0.5
        idx = []
        for j in range(rows):
            t = j / (rows - 1)
            row = []
            for u in (-0.5, 0.0, 0.5) if cup else (-0.5, 0.5):
                p = Vector(base) + d * (L * t) + s * (W * u) + Vector((0, 0, -droop * L * t * t))
                if cup:
                    p += d.cross(s) * (cup * W * (abs(u) * 2) ** 2 * 0.5)
                self.v.append(p)
                self.uv.append((cu + 0.004 + (u + 0.5) * 0.492, cvv + 0.004 + t * 0.492))
                self.ph.append(phase)
                self.nrm.append(normal(p) if normal else d.cross(s))
                row.append(len(self.v) - 1)
            idx.append(row)
        for a, b in zip(idx, idx[1:]):
            for k in range(len(a) - 1):
                self.f.append((a[k], a[k + 1], b[k + 1], b[k]))

    def tris(self):
        return 2 * len(self.f)

    def to_object(self, name, mat, z1, wind=(1.6, 0.4), leaf=1.0):
        me = bpy.data.meshes.new(name)
        me.from_pydata([(p.x, p.y, max(p.z, -0.02)) for p in self.v], [], self.f)
        me.update()
        uvl = me.uv_layers.new(name="UVMap")
        for li, loop in enumerate(me.loops):
            uvl.data[li].uv = self.uv[loop.vertex_index]
        obj = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(obj)
        me.materials.append(mat)
        me.shade_smooth()
        me.normals_split_custom_set_from_vertices([tuple(n.normalized()) for n in self.nrm])
        if wind:
            wind_attr(obj, wind[0], wind[1], z1, leaf=[leaf] * len(self.v), phase=self.ph)
        return obj


def ellipsoid_normal(centre, radii, blend=None):
    cx, cy, cz = centre
    rx, ry, rz = radii

    def f(p):
        n = Vector(((p.x - cx) / rx ** 2, (p.y - cy) / ry ** 2, (p.z - cz) / rz ** 2 + 0.15 / rz))
        n = n.normalized() if n.length > 1e-6 else Vector((0, 0, 1))
        if blend:
            n = (n * 0.7 + blend(p) * 0.3).normalized()
        return n
    return f


def rand_dir(rng, up_bias=0.0):
    while True:
        v = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
        if 0.05 < v.length <= 1:
            v.normalize()
            v.z += up_bias
            return v.normalized()


def scatter_lobe(cards, rng, centre, radii, count, size, normal_fn, phase, top_z, bottom_z, shaded_bias=0.0, droop=0.14,
                 aspect=0.95):
    """Cards over a canopy lobe: outer shell faces out (sunlit cells), lower / inner cards use the shaded cells."""
    C = Vector(centre)
    for _ in range(count):
        d = rand_dir(rng, 0.25)
        depth = rng.uniform(0.5, 1.0)
        p = C + Vector((d.x * radii[0], d.y * radii[1], d.z * radii[2])) * depth
        out = (d + rand_dir(rng) * 0.55 + Vector((0, 0, 0.35))).normalized()
        L = size * rng.uniform(0.8, 1.2)
        base = p - out * L * 0.45
        s = out.cross(rand_dir(rng))
        hz = (p.z - bottom_z) / max(top_z - bottom_z, 1e-3)
        lit = 0.55 * hz + 0.45 * depth + rng.uniform(-0.25, 0.25) - shaded_bias
        cell = rng.choice((0, 1)) if lit > 0.62 else rng.choice((2, 3))
        cards.card(base, out, s, L, L * aspect, cell, phase + rng.uniform(0, 0.15), droop, normal_fn)


# ---------------------------------------------------------------- trees

BARK_COL = ("#3B2C21", "#56402E", "#6E5640")


def _bark_cols(m, dark="#33261C", mid="#4E3A2A", light="#6A543F"):
    return [mixc(mixc(dark, mid, min(1, i / (m * 0.4))), light, max(0, i / m - 0.5)) for i in range(m)]


def _finish_tree(mb, cards, name, style, seed, bark="bark", bark_size=512, wear=None, pbr="full", wind=(1.6, 0.4),
                 leaf_size=1024, leaf_name=None):
    """Bark object (baked, optional: mb None) + leaf-card object, shared Wind crown height; wind None = no Wind."""
    zs = ([v.co.z for v in mb.bm.verts] if mb else []) + [p.z for p in cards.v]
    z1 = max(zs)
    if mb:
        obj = bake_static(mb, name, bark_size, bark, wear or ("wild", {"dirt": .15, "moss": .25, "nometal": 1}), pbr=pbr,
                          wind=wind, proxy=False)
        if wind:
            wind_attr(obj, wind[0], wind[1], z1)
    if cards.v:
        alb, nrm, ao = atlas(style, seed, leaf_size)
        mat = atlas_material(f"mat_{name}_leaves", alb, nrm, ao)
        cards.to_object(leaf_name or (f"{name}_leaves" if mb else name), mat, z1, wind)
    export(True, bool(wind))


def broadleaf(style, seed, name, h=2.8, r0=0.6, crown=(1.75, 1.7, 1.3), limbs=5, cards_per=36, card=1.3):
    """Broadleaf tree (autumn / blossom): trunk r0 at the base (root flare up to ~1.3 r0), 3-6 limbs into a lobed crown
    of leaf cards. Height ~5.5-6 m, crown ~4.6 m wide. Collision: trunk circle r 0.35-0.6 at the origin."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    lean = Vector((rng.uniform(-.3, .3), rng.uniform(-.3, .3), 0))
    tpts = curve((0, 0, -0.1), Vector((0, 0, h)) + lean, Vector((rng.uniform(-.15, .15), rng.uniform(-.15, .15), 0)), 7)
    rr = taper(r0, r0 * 0.5, 7, 0.7)
    sweep(mb, tpts, rr, 12, _bark_cols(8), flare(0.45, 0.2, 5, rng.uniform(0, 6)), cap=False)
    top = tpts[-1]
    cz = top.z + crown[2] * 0.55
    lobes = [((top.x, top.y, cz + crown[2] * 0.35), (crown[0] * .55, crown[1] * .55, crown[2] * .55))]
    for i in range(limbs):
        ang = 6.2832 * i / limbs + rng.uniform(-.3, .3)
        dist = rng.uniform(0.55, 0.8) * crown[0]
        end = Vector((top.x + math.cos(ang) * dist, top.y + math.sin(ang) * dist, top.z + rng.uniform(0.6, 1.5)))
        start = top - Vector((0, 0, rng.uniform(0.2, 0.8)))
        pts = curve(start, end, Vector((0, 0, rng.uniform(.2, .5))), 4, rng, 0.08)
        sweep(mb, pts, taper(r0 * 0.38, r0 * 0.1, 4), 7, _bark_cols(5, "#3E2E22", "#56402E", "#6A543F"))
        for _ in range(2):
            t = rng.uniform(0.4, 0.8)
            p = pts[0].lerp(pts[-1], t)
            q = p + Vector((math.cos(ang + rng.uniform(-1.2, 1.2)) * .9, math.sin(ang + rng.uniform(-1.2, 1.2)) * .9, rng.uniform(.3, .8)))
            sweep(mb, curve(p, q, Vector((0, 0, .1)), 2), [r0 * .14, r0 * .09, r0 * .04], 5, "#56402E")
        r = rng.uniform(0.85, 1.15)
        lobes.append(((end.x, end.y, end.z + 0.25), (crown[0] * .42 * r, crown[1] * .42 * r, crown[2] * .5 * r)))
    for _ in range(3):
        ang = rng.uniform(0, 6.28)
        lobes.append(((top.x + math.cos(ang) * .7, top.y + math.sin(ang) * .7, cz + crown[2] * 0.75),
                      (crown[0] * .4, crown[1] * .4, crown[2] * .4)))
    cards = Cards()
    allc = (top.x, top.y, cz)
    nf = ellipsoid_normal(allc, (crown[0] * 1.05, crown[1] * 1.05, crown[2] * 1.2))
    zt, zb = cz + crown[2], cz - crown[2]
    for i, (lc, lr) in enumerate(lobes):
        scatter_lobe(cards, rng, lc, lr, cards_per if i else cards_per + 10, card, nf, rng.random(), zt, zb)
    _finish_tree(mb, cards, name, style, seed)


def oak(seed, name, h=2.3, r0=0.62):
    """English oak: short gnarled trunk r0 (root flare to ~1.4 r0), 5-6 heavy limbs spreading near-horizontally from
    ~1.8 m, secondary branches into clumped crown lobes of lobed-leaf cards; ~4.8 m wide, ~5.8 m high.
    Collision: trunk circle r 0.35 at the origin (scatter.py)."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    lean = Vector((rng.uniform(-.2, .2), rng.uniform(-.2, .2), 0))
    tpts = curve((0, 0, -0.1), Vector((0, 0, h)) + lean, Vector((rng.uniform(-.2, .2), rng.uniform(-.2, .2), 0)), 7, rng,
                 0.05)
    g = gnarl(0.07, 3, rng.uniform(0, 6))
    fl = flare(0.55, 0.24, 5, rng.uniform(0, 6))
    sweep(mb, tpts, taper(r0, r0 * 0.62, 7, 0.6), 14, _bark_cols(8), lambda t, th: fl(t, th) * g(t, th), cap=False)
    top = tpts[-1]
    n = 6 if seed % 2 == 0 else 5
    lobes = []
    a0 = rng.uniform(0, 6.28)
    for i in range(n):
        ang = a0 + 6.2832 * i / n + rng.uniform(-.25, .25)
        dirv = Vector((math.cos(ang), math.sin(ang), 0))
        start = tpts[0].lerp(top, rng.uniform(0.72, 0.95))
        dist = rng.uniform(0.95, 1.2)
        end = Vector((start.x, start.y, 0)) + dirv * dist + Vector((0, 0, rng.uniform(3.2, 3.7)))
        pts = curve(start, end, Vector((0, 0, rng.uniform(-.25, .05))) + dirv * 0.3, 5, rng, 0.1)
        sweep(mb, pts, taper(r0 * 0.46, r0 * 0.12, 5, 0.8), 8, _bark_cols(6, "#3A2B20", "#54402E", "#6A543F"),
              gnarl(0.06, 2, rng.uniform(0, 6)))
        r = rng.uniform(0.9, 1.1)
        lobes.append(((end.x, end.y, end.z + 0.2), (0.85 * r, 0.85 * r, 0.66 * r)))
        for k in range(2):
            t = rng.uniform(0.45, 0.75)
            p = pts[0].lerp(pts[-1], t)
            side = ang + (1 if k else -1) * rng.uniform(0.6, 1.1)
            q = p + Vector((math.cos(side) * 0.6, math.sin(side) * 0.6, rng.uniform(.4, .7)))
            sweep(mb, curve(p, q, Vector((0, 0, .12)), 3, rng, 0.05), taper(r0 * .16, r0 * .05, 3), 5, "#54402E")
            lobes.append(((q.x, q.y, q.z + 0.1), (0.55, 0.55, 0.45)))
    cz = top.z + 1.6
    lobes.append(((top.x, top.y, cz + 0.5), (0.95, 0.95, 0.72)))
    lobes.append(((top.x, top.y, cz - 0.2), (1.1, 1.1, 0.6)))
    cards = Cards()
    nf = ellipsoid_normal((top.x, top.y, cz), (2.2, 2.2, 1.5))
    zt, zb = cz + 1.5, cz - 1.4
    for i, (lc, lr) in enumerate(lobes):
        cnt = 28 if lr[0] > 0.8 else 12
        scatter_lobe(cards, rng, lc, lr, cnt, 1.15, nf, rng.random(), zt, zb, droop=0.12)
    _finish_tree(mb, cards, name, "oak", seed, wear=("wild", {"dirt": .15, "moss": .35, "nometal": 1}))


def birch(seed, name, h=5.0, r0=0.3):
    """Slender birch, white bark with dark lenticels, airy crown of small-leaf cards. ~3.4 m wide, ~6 m high.
    Collision: trunk circle r 0.35 at the origin."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    lean = Vector((rng.uniform(-.5, .5), rng.uniform(-.5, .5), 0))
    tpts = curve((0, 0, -0.1), Vector((0, 0, h)) + lean, Vector((rng.uniform(-.2, .2), rng.uniform(-.2, .2), 0)), 9, rng, .04)
    cols = [mixc("#3A342E", "#D8D2C4", min(1, i / 2.5)) for i in range(10)]
    sweep(mb, tpts, taper(r0, r0 * 0.25, 9, 0.8), 10, cols, flare(0.35, 0.12, 4, rng.uniform(0, 6)))
    lobes = []
    for k in range(7):
        t = 0.45 + 0.07 * k
        p = tpts[0].lerp(tpts[-1], t)
        ang = rng.uniform(0, 6.28)
        L = rng.uniform(0.9, 1.5) * (1.1 - t * 0.6)
        q = p + Vector((math.cos(ang) * L, math.sin(ang) * L, L * rng.uniform(.4, .8)))
        sweep(mb, curve(p, q, Vector((0, 0, .15)), 3), taper(r0 * .3, r0 * .08, 3), 6, "#CFC8B8")
        lobes.append((tuple(q), (0.75, 0.75, 0.62)))
    top = tpts[-1]
    lobes += [((top.x, top.y, top.z + 0.1), (0.85, 0.85, 0.9)), ((top.x * .9, top.y * .9, top.z - 1.1), (1.1, 1.1, 0.9))]
    cards = Cards()
    cz = h * 0.78
    nf = ellipsoid_normal((top.x * .85, top.y * .85, cz), (1.7, 1.7, 1.9))
    for i, (lc, lr) in enumerate(lobes):
        scatter_lobe(cards, rng, lc, lr, 22, 0.95, nf, rng.random(), h + 1.0, h * 0.4, droop=0.2)
    _finish_tree(mb, cards, name, "birch", seed, bark="birch",
                 wear=("wild", {"dirt": .1, "moss": .08, "stain": .1, "nometal": 1}))


def willow(seed, name):
    """Weeping willow: stout trunk r 0.5 (collision r 0.5), arching limbs, crown cards + hanging strand cards to ~0.5 m
    above ground. ~4.4 m wide, ~4.8 m high."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    tpts = curve((0, 0, -0.1), (rng.uniform(-.3, .3), rng.uniform(-.3, .3), 2.3), (.15, .1, 0), 6)
    sweep(mb, tpts, taper(0.5, 0.32, 6, 0.7), 12, _bark_cols(7, "#2F261E", "#4A3C2E", "#5E4D3B"),
          flare(0.5, 0.25, 5, rng.uniform(0, 6)), cap=False)
    top = tpts[-1]
    tips = []
    for i in range(6):
        ang = 6.2832 * i / 6 + rng.uniform(-.3, .3)
        end = Vector((top.x + math.cos(ang) * 1.25, top.y + math.sin(ang) * 1.25, top.z + rng.uniform(1.4, 2.0)))
        pts = curve(top - Vector((0, 0, .3)), end, Vector((math.cos(ang) * -.3, math.sin(ang) * -.3, .5)), 4, rng, .06)
        sweep(mb, pts, taper(0.2, 0.06, 4), 7, "#4E3E2E")
        tips.append((end, ang))
    cards = Cards()
    crown_c = (top.x, top.y, top.z + 1.6)
    nf = ellipsoid_normal(crown_c, (2.3, 2.3, 1.6))
    zt = top.z + 2.6
    for end, ang in tips:
        scatter_lobe(cards, rng, (end.x, end.y, end.z + .2), (0.95, 0.95, 0.7), 24, 1.1, nf, rng.random(), zt, top.z,
                     droop=0.3, aspect=0.8)
    scatter_lobe(cards, rng, (top.x, top.y, top.z + 1.9), (1.3, 1.3, 0.7), 24, 1.2, nf, rng.random(), zt, top.z, droop=0.3)
    strand_n = ellipsoid_normal((top.x, top.y, top.z), (2.4, 2.4, 2.4))
    for k in range(100):
        ang = rng.uniform(0, 6.28)
        rad = rng.uniform(0.5, 1.75)
        z0 = zt - 0.5 - (rad / 1.75) ** 2 * 1.0 + rng.uniform(-.3, .2)
        base = Vector((top.x + math.cos(ang) * rad, top.y + math.sin(ang) * rad, z0))
        L = min(z0 - 0.45, rng.uniform(1.6, 2.8))
        outv = Vector((math.cos(ang), math.sin(ang), 0))
        s = Vector((-math.sin(ang), math.cos(ang), 0))
        base_card = base + Vector((0, 0, 0))
        d = (Vector((0, 0, -1)) + outv * 0.18).normalized()
        cell = rng.choice((0, 1)) if rng.random() < 0.6 else rng.choice((2, 3))
        cards.card(base_card, d, s.lerp(outv, rng.uniform(-.4, .4)), L, 1.05, cell, rng.random(), -0.05, strand_n)
    _finish_tree(mb, cards, name, "willow", seed)


def pine(seed, name, h=5.6, snow=False, wide=1.5, tiers=9, base_r=0.42):
    """Conifer: trunk r base_r tapering into the foliage (the trunk tip stays inside the top tier, ART-015), tiers of
    drooping needle-spray cards. h = total height. Collision: trunk circle r 0.35-0.4 at the origin."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    tz = h - 1.7
    tpts = curve((0, 0, -0.08), (0, 0, tz), (rng.uniform(-.05, .05), rng.uniform(-.05, .05), 0), 6)
    sweep(mb, tpts, taper(base_r, 0.06, 6, 0.8), 10, _bark_cols(7, "#2E241C", "#46362A", "#5A4636"),
          flare(0.4, 0.12, 4, rng.uniform(0, 6)))
    cards = Cards()
    cn = ellipsoid_normal((0, 0, h * 0.42), (wide * 1.2, wide * 1.2, h * 0.62))
    z0 = 0.9
    for i in range(tiers):
        t = i / (tiers - 1)
        z = z0 + t * (h - 0.55 - z0) * 0.98
        R = (wide * (1 - t) ** 1.05 + 0.32) * rng.uniform(0.92, 1.05)
        nb = max(4, int(5 + 5 * (1 - t)))
        off = rng.uniform(0, 6.28)
        ph = rng.random()
        for b in range(nb):
            ang = off + 6.2832 * b / nb + rng.uniform(-.2, .2)
            outv = Vector((math.cos(ang), math.sin(ang), 0))
            s = Vector((-math.sin(ang), math.cos(ang), 0))
            d = (outv + Vector((0, 0, rng.uniform(-0.05, 0.25)))).normalized()
            L = R * rng.uniform(0.95, 1.12)
            lit = t * 0.5 + 0.5 + rng.uniform(-.3, .2)
            cell = rng.choice((0, 1)) if lit > 0.55 else rng.choice((2, 3))
            base = Vector((0, 0, z)) + outv * 0.05
            cards.card(base, d, s, L, L * 0.72, cell, ph + rng.uniform(0, .1), 0.32, cn, rows=3, cup=0.25)
            if R > 0.6:
                s2 = (s * 0.5 + Vector((0, 0, 1))).normalized()
                cards.card(base + Vector((0, 0, 0.12)), d, s2, L * 0.8, L * 0.5, rng.choice((2, 3)), ph, 0.28, cn, rows=3)
    for k in range(5):
        ang = 1.2566 * k + rng.uniform(-.2, .2)
        d = Vector((math.cos(ang) * .45, math.sin(ang) * .45, 1)).normalized()
        cards.card(Vector((0, 0, h - 1.75)), d, Vector((-math.sin(ang), math.cos(ang), 0)), 1.25, 0.75, rng.choice((0, 1)),
                   rng.random(), 0.12, cn, cup=0.2)
    _finish_tree(mb, cards, name, "pine_snow" if snow else "pine", seed,
                 wear=("wild", {"dirt": .1, "moss": 0 if snow else .15, "nometal": 1}))


def dead(seed, name, h=3.9, r0=0.55):
    """Leafless dead tree: gnarled grey trunk r0 (collision r 0.35-0.55), broken crown, recursive tapering branches.
    ~4 m wide, ~5 m high."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    lean = Vector((rng.uniform(-.5, .5), rng.uniform(-.5, .5), 0))
    tpts = curve((0, 0, -.1), Vector((0, 0, h)) + lean, Vector((rng.uniform(-.3, .3), rng.uniform(-.3, .3), 0)), 8, rng, .06)
    cols = [mixc("#2E2721", "#7A6E60", min(1, i / 5)) for i in range(9)]
    sweep(mb, tpts, taper(r0, r0 * 0.3, 8, 0.8), 11, cols,
          lambda t, th: flare(0.5, 0.2, 5, 1.0)(t, th) * gnarl(0.07, 3, 2.0)(t, th), cap=True)

    def grow(p, d, length, r, depth):
        end = p + d * length
        pts = curve(p, end, Vector((rng.uniform(-.2, .2), rng.uniform(-.2, .2), rng.uniform(-.1, .2))) * length, 3)
        sweep(mb, pts, taper(r, r * 0.55, 3), 6 if depth > 1 else 5, "#6E6356" if depth > 0 else "#7E7366")
        if depth > 0:
            for _ in range(2 if depth > 1 else rng.choice((1, 2))):
                nd = (d + rand_dir(rng) * 0.7 + Vector((0, 0, 0.25))).normalized()
                grow(pts[-1], nd, length * rng.uniform(0.6, 0.78), r * 0.55, depth - 1)
    for k in range(5):
        t = 0.5 + 0.1 * k
        p = tpts[0].lerp(tpts[-1], t)
        ang = 1.3 * k + rng.uniform(-.4, .4)
        d = Vector((math.cos(ang), math.sin(ang), rng.uniform(.4, 1.0))).normalized()
        grow(p, d, rng.uniform(1.0, 1.4) * (1.2 - t * .4), r0 * 0.32 * (1.15 - t * .5), 2)
    grow(tpts[-1], (Vector((0, 0, 1)) + rand_dir(rng) * .4).normalized(), 0.8, r0 * .25, 1)
    bake_static(mb, name, 1024, "bark", ("wild", {"dirt": .2, "moss": .2, "stain": .2, "nometal": 1}), "full",
                    wind=(1.6, 0.4), proxy=False, k=0.9)
    export(True, True)


def burnt(variant, seed, name):
    """Charred tree with ember-glow fissures (emissive). 01: ~2.6 m wide, ~4.8 m high, collision r 0.5 at the trunk.
    02: leaning broken trunk + fallen log ~4 x 3 m, ~3.8 m high; collision r 0.5 at the trunk and box 2.2 x 0.6 m at
    (1.7, -0.9)."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    char = [mixc("#140F0D", "#3A2E28", min(1, i / 5)) for i in range(9)]
    if variant == 1:
        tpts = curve((0, 0, -.1), (.3, .2, 4.3), (rng.uniform(-.2, .2), .1, 0), 8, rng, .05)
        sweep(mb, tpts, taper(0.5, 0.1, 8, 0.8), 11, char, lambda t, th: flare(.45, .18, 5)(t, th) * gnarl(.08, 4)(t, th))
        for k in range(4):
            t = 0.45 + 0.13 * k
            p = tpts[0].lerp(tpts[-1], t)
            ang = 1.9 * k + rng.uniform(-.4, .4)
            L = rng.uniform(.8, 1.3) * (1.15 - t * .5)
            q = p + Vector((math.cos(ang) * L, math.sin(ang) * L, L * .65))
            pts = curve(p, q, Vector((0, 0, .1)), 3)
            sweep(mb, pts, taper(.14, .04, 3), 6, "#1E1714")
            if rng.random() < .7:
                q2 = q + Vector((math.cos(ang + .8) * .5, math.sin(ang + .8) * .5, .35))
                sweep(mb, [q, (q + q2) / 2, q2], [.05, .035, .015], 5, "#2A211C")
    else:
        tpts = curve((0, 0, -.1), (-.5, .35, 3.0), (.1, .1, 0), 6, rng, .05)
        sweep(mb, tpts, taper(0.55, 0.28, 6, 0.8), 11, char, lambda t, th: flare(.5, .2, 5)(t, th) * gnarl(.1, 3)(t, th))
        top = tpts[-1]
        for k in range(4):
            ang = rng.uniform(0, 6.28)
            q = top + Vector((math.cos(ang) * .25, math.sin(ang) * .25, rng.uniform(.4, .9)))
            sweep(mb, [top - Vector((0, 0, .15)), q], [.16, .015], 6, "#1C1615")
        lc = Vector((1.7, -.9, .3))
        lpts = curve(lc + Vector((-1.15, -.3, -.02)), lc + Vector((1.15, .3, 0)), (0, 0, .06), 5)
        sweep(mb, lpts, [.27, .3, .29, .27, .25, .22], 10, char[3:], gnarl(.06, 5, 1.0))
        sweep(mb, curve(lc + Vector((.2, .05, .2)), lc + Vector((.5, .45, .75)), (0, 0, .05), 2), [.09, .06, .02], 5,
              "#1E1816")
    for _ in range(5):
        ang, d = rng.uniform(0, 6.28), rng.uniform(.6, 1.2)
        mb.ellipsoid((math.cos(ang) * d, math.sin(ang) * d, .0), (.12, .1, .06), 6, 4, B, "#1E1A18")
    bake_static(mb, name, 1024, "char", ("wild", {"dirt": .08, "chips": .1, "moss": 0, "nometal": 1}), "full",
                emissive=True, proxy=False, k=1.1)
    export(True, False)
