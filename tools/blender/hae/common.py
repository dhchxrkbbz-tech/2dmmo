"""Shared helpers for headless asset scripts (see docs/ART_GUIDE.md)."""
import argparse
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Vector

PALETTE = {
    "skin_light": "#F1C8A0", "skin_mid": "#C98E63", "skin_dark": "#7A4E35",
    "metal": "#8A8F99", "metal_shadow": "#4B4F5C", "gold": "#D9A441",
    "leather": "#7B4A2A", "cloth_red": "#A6402F", "cloth_blue": "#2F5D8A",
    "cloth_green": "#4E7A3A", "wood": "#8B5A2B", "stone": "#9C9182",
    "grass": "#6E9A3D", "grass_light": "#A7B54A", "darkest": "#1E1A22",
    "lightest": "#F4EAD5",
    "glow_cyan": "#5CF2DA", "glow_amber": "#FFB030", "glow_violet": "#B58CFF", "glow_red": "#FF5A3C",
}
GLOW_KEYS = ("glow_cyan", "glow_amber", "glow_violet", "glow_red")


def parse_out() -> str:
    """Return the --out path passed after `--` on the Blender command line."""
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    return p.parse_args(argv).out


def rgba(key_or_hex: str, alpha: float = 1.0) -> tuple:
    h = PALETTE.get(key_or_hex, key_or_hex).lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (*lin, alpha)


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.unit_settings.system = "METRIC"
    s.unit_settings.scale_length = 1.0
    s.render.fps = 30


def painted_material(name: str, dark: str, light: str, noise_scale: float = 6.0):
    """Procedural hand-painted look: bottom-dark to top-light gradient plus soft noise."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.9
    bsdf.inputs["Metallic"].default_value = 0.0
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    rng = nt.nodes.new("ShaderNodeMapRange")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    mix = nt.nodes.new("ShaderNodeMix")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    noise.inputs["Scale"].default_value = noise_scale
    mix.data_type = "FLOAT"
    mix.inputs["Factor"].default_value = 0.25
    ramp.color_ramp.elements[0].color = rgba(dark)
    ramp.color_ramp.elements[1].color = rgba(light)
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], rng.inputs["Value"])
    nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(rng.outputs["Result"], mix.inputs["A"])
    nt.links.new(noise.outputs["Fac"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def smart_uv(obj) -> None:
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=UV_ANGLE, island_margin=0.008, area_weight=0.6, correct_aspect=True)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=0.004, rotate=True, margin_method="FRACTION", shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    print(f"[hae] uv_islands={uv_island_count(obj)}")


UV_ANGLE = float(__import__("os").environ.get("HAE_UV", "1.55"))


def uv_island_count(obj) -> int:
    import bmesh as _bm
    bm = _bm.new()
    bm.from_mesh(obj.data)
    uv = bm.loops.layers.uv.active
    parent = {}

    def find(a):
        while parent.setdefault(a, a) != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for f in bm.faces:
        for l in f.loops:
            key = (l.vert.index, round(l[uv].uv.x, 5), round(l[uv].uv.y, 5))
            find(key)
            nxt = l.link_loop_next
            find((nxt.vert.index, round(nxt[uv].uv.x, 5), round(nxt[uv].uv.y, 5)))
    for f in bm.faces:
        keys = [(l.vert.index, round(l[uv].uv.x, 5), round(l[uv].uv.y, 5)) for l in f.loops]
        for k in keys[1:]:
            parent[find(k)] = find(keys[0])
    n = len({find(k) for k in list(parent)})
    bm.free()
    return n


def _bake_pass(obj, nt, tex, bake_type, size):
    nt.nodes.active = tex
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.bake(type=bake_type, pass_filter={"COLOR"} if bake_type == "DIFFUSE" else set())


def _data_image(name, size):
    img = bpy.data.images.new(name, size, size)
    img.colorspace_settings.name = "Non-Color"
    return img


def _pixels(img):
    import numpy as np
    a = np.empty(len(img.pixels), dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(-1, 4)


WEAR = {
    "none": {},
    "t1": {"rust": .5, "chips": .6, "scratch": .5, "dirt": .2, "fade": .4},
    "t2": {"chips": .3, "scratch": .35, "dirt": .1, "fade": .2},
    "unique": {"chips": .05, "scratch": .08},
    "city": {"dirt": .3, "rust": .12, "chips": .4, "scratch": .1, "stain": .25, "fade": .3, "contact": .4},
    "ruin": {"dirt": .5, "rust": .2, "chips": .6, "scratch": .1, "stain": .45, "moss": .6, "fade": .4, "contact": .7},
    "wild": {"dirt": .3, "chips": .2, "stain": .15, "moss": .5, "contact": .6},
    "loot": {"dirt": .15, "rust": .1, "chips": .3, "scratch": .25, "fade": .15, "contact": .3},
    "body": {"dirt": .15, "chips": .1, "fade": .2, "contact": .35},
    "bone": {"dirt": .4, "chips": .3, "stain": .2, "contact": .7},
}


def wear_profile(spec) -> dict:
    """Wear intensities (0..1) from a profile name or (name, overrides); keys dirt, rust, chips, scratch,
    stain, moss, fade, contact (ground-contact dirt gradient)."""
    name, over = spec if isinstance(spec, tuple) else (spec, {})
    return {**WEAR[name], **over}


def _sstep(x, e0, e1):
    import numpy as np
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _box(a, r):
    import numpy as np
    k = 2 * r + 1
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (r + 1, r)
        cs = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
        a = ((np.take(cs, range(k, cs.shape[axis]), axis=axis) -
              np.take(cs, range(0, cs.shape[axis] - k), axis=axis)) / k).astype(np.float32)
    return a


def _blur(a, r):
    return _box(_box(a, r), max(1, r // 2 + 1))


def _norm(a):
    import numpy as np
    lo, hi = np.percentile(a, (4, 96))
    return np.clip((a - lo) / max(hi - lo, 1e-6), 0, 1)


def _rgb_hsv(rgb):
    import numpy as np
    mx, mn = rgb.max(1), rgb.min(1)
    d = mx - mn
    r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    h = np.where(d < 1e-6, 0.0, np.where(mx == r, ((g - b) / (d + 1e-9)) % 6,
                 np.where(mx == g, (b - r) / (d + 1e-9) + 2, (r - g) / (d + 1e-9) + 4))) / 6.0
    return h % 1.0, np.where(mx < 1e-6, 0.0, d / (mx + 1e-9)), mx


def _hsv_rgb(h, s, v):
    import numpy as np
    k = (np.array([5.0, 3.0, 1.0], np.float32)[None, :] + (h * 6.0)[:, None]) % 6.0
    return v[:, None] * (1.0 - s[:, None] * np.clip(np.minimum(k, 4.0 - k), 0, 1))


def _material_weights(rgb):
    """Soft material classes (metal, gold, mineral, brown organic, cloth) guessed from the flat albedo."""
    import numpy as np
    h, s, v = _rgb_hsv(np.clip(rgb, 0, 1) ** (1 / 2.2))
    bluish = _sstep(h, .45, .52) * (1 - _sstep(h, .72, .8))
    metal = (1 - _sstep(s, .18, .3)) * np.maximum(bluish, 1 - _sstep(s, .05, .1))
    gold = _sstep(s, .45, .6) * _sstep(h, .09, .105) * (1 - _sstep(h, .15, .18)) * _sstep(v, .55, .75)
    mineral = (1 - _sstep(s, .32, .45)) * (1 - metal) * (1 - gold)
    brown = _sstep(s, .3, .45) * _sstep(h, .03, .05) * (1 - _sstep(h, .115, .14)) * (1 - gold)
    cloth = _sstep(s, .3, .45) * (1 - brown) * (1 - gold)
    return metal, gold, mineral, brown, cloth


def _scratch_lines(size, count, seed):
    """Many short, thin scratches in loose clusters of similar direction."""
    import numpy as np
    rng = np.random.default_rng(seed)
    m = np.zeros((size, size), np.float32)
    base = rng.uniform(0, math.pi, count // 12 + 1)
    for i in range(count):
        x, y = rng.uniform(0, size, 2)
        a = base[i % len(base)] + rng.normal(0, 0.25)
        ln = rng.uniform(size * 0.012, size * 0.045)
        t = np.arange(0, ln)
        xs = np.clip((x + t * math.cos(a)).astype(int), 0, size - 1)
        ys = np.clip((y + t * math.sin(a)).astype(int), 0, size - 1)
        m[ys, xs] = rng.uniform(0.5, 1.0)
    return np.clip(m + _box(m, 1) * 1.6, 0, 1)


def _emit_bake(obj, nt, out, tex, img, channels):
    """Bake three scalar socket outputs into the RGB channels of img."""
    comb = nt.nodes.new("ShaderNodeCombineColor")
    emit = nt.nodes.new("ShaderNodeEmission")
    for i, sock in enumerate(channels):
        nt.links.new(sock, comb.inputs[i])
    nt.links.new(comb.outputs["Color"], emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    tex.image = img
    _bake_pass(obj, nt, tex, "EMIT", img.size[0])


def _noise_node(nt, coord, scale, detail=3.0, aniso=(1.0, 1.0, 1.0), roughness=0.55):
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = tuple(scale * a for a in aniso)
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Detail"].default_value = detail
    nz.inputs["Roughness"].default_value = roughness
    nt.links.new(coord, mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    return nz.outputs["Fac"]


def bake_albedo(obj, size: int = 512, ao: float = 0.75, edge_wear: float = 0.5, cavity: float = 0.4,
                wear="none", island: float = 1.0, pbr=None, emissive: bool = False) -> None:
    """Bake a hand-painted albedo into one packed image: element colour variation, brush noise,
    hue-shifted AO/top light (warm lights, cool shadows), edge highlights, cavity, ground-contact dirt
    and the wear layers (see WEAR), then rewire it as the only input.
    pbr=None: albedo only (fully painted lighting). pbr="full": painted albedo with baked light reduced to
    ~half (real lighting does the rest) + tangent-space normal map + ORM (R=AO, G=roughness, B=metallic),
    both at `size`. pbr="lite": ORM only at size/2 (foliage, no normal map)."""
    import numpy as np
    wp = wear_profile(wear)
    mat = obj.active_material
    nt = mat.node_tree
    out = nt.nodes["Material Output"]
    bsdf = nt.nodes["Principled BSDF"]
    surface = out.inputs["Surface"].links[0].from_socket
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.render.bake.use_pass_direct = False
    scene.render.bake.use_pass_indirect = False
    scene.render.bake.margin = 6
    scene.render.bake.margin_type = "EXTEND"

    STATE["pbr"] = bool(pbr)
    img = bpy.data.images.new(f"{obj.name}_albedo", size, size)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    _bake_pass(obj, nt, tex, "DIFFUSE", size)

    ao_img = _data_image("tmp_ao", size)
    tex.image = ao_img
    _bake_pass(obj, nt, tex, "AO", size)

    scene.cycles.samples = 4
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    bevel = nt.nodes.new("ShaderNodeBevel")
    bevel.inputs["Radius"].default_value = 0.012
    bevel.samples = 8
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], dot.inputs[0])
    nt.links.new(bevel.outputs["Normal"], dot.inputs[1])
    nt.links.new(geo.outputs["Normal"], sep.inputs[0])
    geo_img = _data_image("tmp_geo", size)
    _emit_bake(obj, nt, out, tex, geo_img, [geo.outputs["Pointiness"], dot.outputs["Value"], sep.outputs["Z"]])

    dims = obj.dimensions
    s1 = 3.5 / max(dims.x, dims.y, dims.z, 0.4) ** 0.5
    obj_c = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    gen = nt.nodes.new("ShaderNodeTexCoord")
    gsep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(gen.outputs["Generated"], gsep.inputs[0])
    n_img = _data_image("tmp_noise", size)
    _emit_bake(obj, nt, out, tex, n_img, [
        _noise_node(nt, obj_c, s1), _noise_node(nt, obj_c, s1 * 3.2, 2.0),
        _noise_node(nt, obj_c, s1 * 2.2, 3.0, (1.0, 1.0, 0.12))])
    m_img = _data_image("tmp_misc", size)
    _emit_bake(obj, nt, out, tex, m_img, [
        geo.outputs["Random Per Island"], gsep.outputs["Z"],
        _noise_node(nt, obj_c, s1 * 7.0, 3.0, (1.0, 1.0, 0.2))])

    f_img = _data_image("tmp_fine", size)
    _emit_bake(obj, nt, out, tex, f_img, [
        _noise_node(nt, obj_c, s1 * 14.0, 2.0, roughness=0.5), _noise_node(nt, obj_c, s1 * 34.0, 1.0, roughness=0.5),
        _noise_node(nt, obj_c, s1 * 70.0, 0.0)])

    bk = 0.5 if pbr else 1.0
    n = size * size
    rgb = _pixels(img)[:, :3].copy()
    base_rgb = rgb.copy()
    glow = np.zeros(n, np.float32)
    for key in GLOW_KEYS:
        d = np.sqrt(((base_rgb - np.array(rgba(key)[:3], np.float32)) ** 2).sum(1))
        glow = np.maximum(glow, 1.0 - _sstep(d, 0.05, 0.16))
    aop = np.clip(_pixels(ao_img)[:, 0], 0, 1)
    g = _pixels(geo_img)
    nz_, ms = _pixels(n_img), _pixels(m_img)
    point = _blur((g[:, 0] - 0.5).reshape(size, size), 1).reshape(n)
    edge, up_raw = g[:, 1], g[:, 2]
    up = np.clip(up_raw, 0, 1)
    n_low, n_mid, n_drip = (_norm(nz_[:, i]) for i in range(3))
    rnd, gz, brush = ms[:, 0], ms[:, 1], _norm(ms[:, 2])
    fn = _pixels(f_img)
    fine_a, fine_b, fine_c = (_norm(fn[:, i]) for i in range(3))
    hard = np.clip((1.0 - edge) * 20.0, 0, 1).reshape(size, size)
    hard_d = np.clip(_blur(hard, 3) * 4.0, 0, 1).reshape(n)
    hard = hard.reshape(n)
    cav = np.clip(-point * 5.0, 0, 1) * hard_d
    convex = np.clip(point * 5.0, 0, 1) * hard_d
    edge_w = np.clip(hard * 0.75 + convex * 0.5, 0, 1)

    h, s, v = _rgb_hsv(np.clip(rgb, 0, 1))
    h = (h + (rnd - 0.5) * 0.04 * island + (n_low - 0.5) * 0.01) % 1.0
    s = np.clip(s * (1.0 + (np.roll(rnd, 7) - 0.5) * 0.18 * island), 0, 1)
    v = v * (1.0 + (np.roll(rnd, 13) - 0.5) * 0.16 * island) * (1.0 + (brush - 0.5) * 0.14 + (n_low - 0.5) * 0.08)
    rgb = _hsv_rgb(h, s, v).astype(np.float32)
    metal, gold, mineral, brown, cloth = _material_weights(rgb)
    if wp.get("nometal"):
        mineral, metal = np.clip(mineral + metal, 0, 1), metal * 0

    contact = np.zeros(n, np.float32)
    if wp.get("contact", 0):
        hc = float(np.clip(0.18 * dims.z, 0.1, 0.7))
        contact = (1.0 - _sstep(gz * dims.z, 0.0, hc)) * wp["contact"]

    ao_b = ao * bk
    shade = np.clip((1.0 - ao_b + ao_b * aop) * (1.0 - cavity * (0.5 + 0.5 * bk) * cav) * (1.0 - 0.28 * contact), 0.02, 1.0)
    lit = 1.0 + (0.86 + 0.28 * up - 1.0) * bk
    rgb = rgb * (lit[:, None] * shade[:, None] ** (1.0 + (np.array([1.14, 1.0, 0.8], np.float32) - 1.0) * bk))
    rgb *= 1.0 + up[:, None] * np.array([0.09, 0.035, -0.13], np.float32) * bk
    rgb *= 1.0 - 0.1 * metal[:, None]
    hl = np.clip(rgb * 1.3 + 0.07, 0, 1) + np.array([0.04, 0.025, 0.0], np.float32)
    hl = hl + (np.array([0.78, 0.82, 0.9], np.float32) - hl) * (0.35 * metal)[:, None]
    rgb += (hl - rgb) * np.clip(edge_wear * edge_w * (1.0 + 0.9 * metal + 0.3 * gold), 0, 1)[:, None]

    def patch(m, nse, amount, soft=0.18):
        a = float(amount) * 0.9
        return _blur(_sstep(m * (0.45 + 0.9 * nse), 1.0 - a, 1.0 - a + soft).reshape(size, size), 1).reshape(n)

    def lay(color, alpha):
        nonlocal rgb
        rgb = rgb + (color - rgb) * np.clip(alpha, 0, 1)[:, None]

    def speck(x, amount, soft=0.1):
        thr = 0.95 - 0.5 * float(amount)
        return _sstep(x, thr, thr + soft)

    edge_soft = _blur(edge_w.reshape(size, size), 1).reshape(n)
    mk = {k: np.zeros(n, np.float32) for k in ("stain", "chips", "rust", "scratch", "moss", "dirt", "fade")}
    if wp.get("fade"):
        f = wp["fade"] * (cloth + 0.8 * brown) * (0.35 + 0.65 * up) * (0.3 + 0.7 * gz) * (0.5 + 0.5 * n_low)
        grey = (rgb.mean(1, keepdims=True) * 1.12 + 0.03) * np.array([1.0, 0.96, 0.84], np.float32)
        lay(grey, f * 0.3)
        mk["fade"] = f
    if wp.get("stain"):
        vert = 1 - _sstep(up_raw, 0.4, 0.8)
        m = speck(vert * (mineral + brown) * (0.4 + 0.6 * gz) * (0.3 + 0.9 * n_drip) * (0.5 + 0.8 * fine_a), wp["stain"] * 0.6, 0.2)
        lay(rgb * np.array([0.68, 0.68, 0.78], np.float32), m * 0.55)
        mk["stain"] = m
    if wp.get("chips"):
        m = speck(edge_soft * (0.35 + 1.0 * fine_b), wp["chips"])
        m = np.maximum(m, speck(convex * (0.2 + 1.0 * fine_c), wp["chips"] * 0.6) * 0.7)
        bare = np.clip(rgb * 1.5 + 0.06, 0, 1) * np.array([1.0, 0.94, 0.8], np.float32)
        steel = np.array([.62, .64, .68], np.float32)
        lay(bare + (steel - bare) * metal[:, None], m * 0.85)
        mk["chips"] = m
    if wp.get("rust"):
        m = speck(edge_soft * (0.4 + 0.9 * fine_a) * (0.6 + 0.6 * fine_c) * metal * (1 - gold), wp["rust"], 0.14)
        r0, r1 = np.array(rgba("#A4532A")[:3], np.float32), np.array(rgba("#5A2E1C")[:3], np.float32)
        lay(r0 + (r1 - r0) * (fine_b[:, None] * 0.8), m * 0.9)
        mk["rust"] = m
    if wp.get("scratch"):
        lines = _scratch_lines(size, int(size * size / 1400), 5).reshape(n)
        flat = (1 - hard_d) * metal * _sstep(fine_a, 0.2, 0.45)
        lay(np.clip(rgb * 1.45 + 0.08, 0, 1), lines * flat * wp["scratch"] * 1.3)
        mk["scratch"] = np.clip(lines * flat * wp["scratch"] * 1.3, 0, 1)
    if wp.get("moss"):
        base = (_sstep(up_raw, 0.55, 0.8) * 0.8 + contact * 0.5 + (1 - aop) * 0.25) * (mineral + 0.6 * brown) * (1 - metal)
        m = patch(base, 0.4 * n_mid + 0.6 * fine_a, wp["moss"] * 0.6, 0.12)
        m0, m1 = np.array(rgba("#4B6528")[:3], np.float32), np.array(rgba("#7D9444")[:3], np.float32)
        lay(m0 + (m1 - m0) * n_low[:, None], m * 0.8)
        mk["moss"] = m
    if wp.get("dirt"):
        x = contact * (0.5 + 0.9 * fine_b) + 0.5 * cav * (0.4 + fine_a) + 0.25 * (1 - aop) * fine_c
        m = speck(x, wp["dirt"] * 1.1, 0.2)
        lay(np.array(rgba("#6B5238")[:3], np.float32) * (0.8 + 0.4 * fine_a[:, None]), m * 0.55)
        mk["dirt"] = m

    if glow.max() > 0.02:
        rgb = rgb * (1.0 - glow[:, None]) + np.clip(base_rgb * 1.12, 0, 1) * glow[:, None]
    px = _pixels(img)
    rgb = rgb + (np.random.default_rng(7).random(n).astype(np.float32) - 0.5)[:, None] * (1.0 / 255)
    px[:, :3] = np.clip(rgb, 0, 1)
    px[:, 3] = 1.0 - glow if glow.max() > 0.02 else 1.0
    img.alpha_mode = "CHANNEL_PACKED"
    img.pixels.foreach_set(px.ravel())
    img.update()
    img.pack()

    maps = None
    if pbr:
        s_ = lambda a: a.reshape(size, size)
        wsum = np.clip(metal + gold + mineral + brown + cloth, 0, 1)
        other = 1.0 - wsum
        hgt = (mineral * (0.55 * (fine_a - .5) + 0.35 * (fine_b - .5) + 0.6 * (n_mid - .5))
               + brown * (0.7 * (n_drip - .5) + 0.35 * (fine_b - .5) + 0.2 * (fine_c - .5))
               + cloth * 0.35 * (fine_c - .5) + (metal + gold) * 0.12 * (fine_c - .5) + other * 0.3 * (fine_a - .5))
        hgt = hgt - 0.9 * cav - 0.45 * _blur(s_(hard), 1).reshape(n) - 0.7 * mk["chips"] - 0.35 * mk["scratch"] \
            + 0.25 * mk["moss"] * fine_a - 0.2 * mk["stain"]
        h2 = _blur(s_(hgt), 1)
        gx = (np.roll(h2, -1, 1) - np.roll(h2, 1, 1)) * 0.5
        gy = (np.roll(h2, -1, 0) - np.roll(h2, 1, 0)) * 0.5
        strength = 4.0
        nv = np.stack([-gx * strength, -gy * strength, np.ones_like(gx)], -1)
        nv /= np.linalg.norm(nv, axis=-1, keepdims=True)
        nrm = np.ones((n, 4), np.float32)
        nrm[:, :3] = (nv.reshape(n, 3) * 0.5 + 0.5)
        rough = (0.88 * mineral + 0.78 * brown + 0.92 * cloth + 0.42 * metal + 0.32 * gold + 0.85 * other) / np.maximum(
            mineral + brown + cloth + metal + gold + other, 1e-3)
        rough = rough + (fine_a - 0.5) * 0.14 + (n_low - 0.5) * 0.06
        rough = rough + 0.22 * mk["dirt"] + 0.12 * mk["stain"] + 0.3 * mk["moss"] + 0.35 * mk["rust"] * metal \
            - 0.35 * mk["chips"] * metal - 0.3 * mk["scratch"] + 0.08 * mk["fade"] + 0.1 * contact
        rough = rough + 0.1 * edge_w * (1.0 - metal) * -1.0
        rough = np.clip(rough, 0.08, 1.0)
        metallic = np.clip((0.85 * metal + 0.9 * gold) * (1.0 - 0.85 * mk["rust"]) * (1.0 - 0.7 * mk["dirt"]), 0, 1)
        metallic = metallic * (1.0 - glow)
        occ = np.clip(aop * (1.0 - 0.5 * cav) * (1.0 - 0.3 * contact), 0, 1)
        orm = np.ones((n, 4), np.float32)
        orm[:, 0], orm[:, 1], orm[:, 2] = occ, rough, metallic
        maps = (nrm, orm)
    for t in (ao_img, geo_img, n_img, m_img, f_img):
        bpy.data.images.remove(t)

    nt.links.new(surface, out.inputs["Surface"])
    for nd in [nd for nd in nt.nodes if nd not in (bsdf, tex, out)]:
        nt.nodes.remove(nd)
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if maps:
        _wire_pbr(obj, nt, bsdf, maps, size, pbr == "full")
    if emissive and glow.max() > 0.02:
        e_img = bpy.data.images.new(f"{obj.name}_emissive", size, size)
        ep = np.ones((n, 4), np.float32)
        ep[:, :3] = np.clip(base_rgb * 1.12, 0, 1) * glow[:, None]
        e_img.pixels.foreach_set(ep.ravel())
        e_img.pack()
        te = nt.nodes.new("ShaderNodeTexImage")
        te.image = e_img
        nt.links.new(te.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 1.6


def _gltf_output_group():
    ng = bpy.data.node_groups.get("glTF Material Output")
    if ng is None:
        ng = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        ng.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    return ng


def _wire_pbr(obj, nt, bsdf, maps, size, full):
    """Pack normal + ORM images and wire them (ORM: AO to the glTF Occlusion group, G roughness, B metallic)."""
    nrm, orm = maps
    name = obj.name
    if not full:
        s2 = size // 2
        orm = orm.reshape(s2, 2, s2, 2, 4).mean((1, 3)).reshape(-1, 4)
        size = s2
    orm_img = _data_image(f"{name}_orm", size)
    orm_img.pixels.foreach_set(orm.ravel())
    orm_img.pack()
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = orm_img
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    grp = nt.nodes.new("ShaderNodeGroup")
    grp.node_tree = _gltf_output_group()
    nt.links.new(sep.outputs["Red"], grp.inputs["Occlusion"])
    if full:
        n_img = _data_image(f"{name}_normal", size)
        n_img.pixels.foreach_set(nrm.ravel())
        n_img.pack()
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = n_img
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])


def finalize(obj, smooth_angle: float = 0.87) -> None:
    """Apply transforms and smooth by angle (50 degrees) as mesh data, so the glTF export of skinned
    meshes (which ignores modifiers) keeps the split normals."""
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.shade_smooth_by_angle(angle=smooth_angle)


STATE = {"pbr": False, "wind": False}


def export_glb(path: str, animation_mode: str = "ACTIONS") -> None:
    """PBR assets embed WebP textures (EXT_texture_webp) to keep 2K normal/ORM maps small; wind assets
    export their active colour attribute (Wind) as COLOR_0."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    extra = {}
    if STATE["pbr"]:
        extra.update(export_image_format="WEBP", export_image_quality=88, export_image_add_webp=False,
                     export_image_webp_fallback=False)
    if STATE["wind"]:
        extra.update(export_vertex_color="NAME", export_vertex_color_name="Wind")
    opts = dict(export_image_format="AUTO")
    opts.update(extra)
    bpy.ops.export_scene.gltf(
        **opts,
        filepath=path,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_animations=True,
        export_animation_mode=animation_mode,
    )


def tri_count() -> int:
    return sum(sum(len(p.vertices) - 2 for p in o.data.polygons)
               for o in bpy.context.scene.objects if o.type == "MESH")


def painted_vertex_material(name: str, attribute: str = "Col", noise_scale: float = 8.0):
    """Material whose color comes from a vertex color attribute, shaded by a soft top-light gradient."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.9
    bsdf.inputs["Metallic"].default_value = 0.0
    col = nt.nodes.new("ShaderNodeVertexColor")
    col.layer_name = attribute
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    rng = nt.nodes.new("ShaderNodeMapRange")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    shade = nt.nodes.new("ShaderNodeMix")
    mul = nt.nodes.new("ShaderNodeMix")
    noise.inputs["Scale"].default_value = noise_scale
    rng.inputs["To Min"].default_value = 0.95
    rng.inputs["To Max"].default_value = 1.25
    shade.data_type = "FLOAT"
    shade.inputs["Factor"].default_value = 0.2
    noise.inputs["Detail"].default_value = 5.0
    stroke = nt.nodes.new("ShaderNodeTexNoise")
    smap = nt.nodes.new("ShaderNodeMapping")
    smap.inputs["Scale"].default_value = (2.5, 2.5, 0.35)
    stroke.inputs["Scale"].default_value = noise_scale * 1.6
    stroke.inputs["Detail"].default_value = 3.0
    brush = nt.nodes.new("ShaderNodeMix")
    brush.data_type = "FLOAT"
    brush.inputs["Factor"].default_value = 0.22
    nt.links.new(coord.outputs["Object"], smap.inputs["Vector"])
    nt.links.new(smap.outputs["Vector"], stroke.inputs["Vector"])
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], rng.inputs["Value"])
    nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(rng.outputs["Result"], shade.inputs["A"])
    nt.links.new(noise.outputs["Fac"], shade.inputs["B"])
    nt.links.new(col.outputs["Color"], mul.inputs[6])
    nt.links.new(shade.outputs["Result"], brush.inputs["A"])
    nt.links.new(stroke.outputs["Fac"], brush.inputs["B"])
    nt.links.new(brush.outputs["Result"], mul.inputs[7])
    nt.links.new(mul.outputs[2], bsdf.inputs["Base Color"])
    return mat


class MeshBuilder:
    """One mesh from tubes/ellipsoids with per-vertex bone weights (max 2 influences) and colors."""

    def __init__(self):
        self.bm = bmesh.new()
        self.deform = self.bm.verts.layers.deform.verify()
        self.groups = []
        self.colors = {}
        self.bevel_boxes = True
        self.tag = (0.0, 0.0)
        self.wtag = {}
        self.proxy = {}
        self.proxy_idx = {}

    def _group(self, bone):
        if bone not in self.groups:
            self.groups.append(bone)
        return self.groups.index(bone)

    @staticmethod
    def _pick(stops, t):
        for upto, value in stops:
            if t <= upto + 1e-6:
                return value
        return stops[-1][1]

    @staticmethod
    def _weights(bones, t):
        if t <= bones[0][0]:
            return {bones[0][1]: 1.0}
        for (ta, ba), (tb, bb) in zip(bones, bones[1:]):
            if t <= tb:
                k = (t - ta) / (tb - ta)
                k = k * k * (3 - 2 * k)
                return {ba: 1.0 - k, bb: k}
        return {bones[-1][1]: 1.0}

    def _vert(self, pos, bones, colors, t):
        v = self.bm.verts.new(pos)
        for bone, w in self._weights(bones, t).items():
            if w > 1e-4:
                v[self.deform][self._group(bone)] = w
        self.colors[v] = rgba(self._pick(colors, t))
        self.wtag[v] = self.tag
        return v

    def tube(self, p0, p1, profile, n, bones, colors, subdiv=1, cap_start=True):
        """Elliptical-section tube p0 to p1. profile: [(t, rx, ry)], zero radius makes a pole; a ring
        with radius at either end is capped. bones: [(t, bone)] blended along t. colors: hex or
        [(upto_t, color)] stops. subdiv inserts interpolated rings between profile points."""
        profile = [tuple(a + (b - a) * k / subdiv for a, b in zip(pa, pb))
                   for pa, pb in zip(profile, profile[1:]) for k in range(subdiv)] + [profile[-1]]
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        length = d.length
        d.normalize()
        ref = Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((1, 0, 0))
        u = d.cross(ref).normalized()
        v = d.cross(u)
        if isinstance(colors, str):
            colors = [(1.0, colors)]
        rings = []
        for t, rx, ry in profile:
            centre = p0 + d * (length * t)
            if rx == 0 and ry == 0:
                rings.append([self._vert(centre, bones, colors, t)])
            else:
                rings.append([self._vert(
                    centre + u * (rx * math.cos(2 * math.pi * i / n)) + v * (ry * math.sin(2 * math.pi * i / n)),
                    bones, colors, t) for i in range(n)])
        if len(rings[0]) > 1 and cap_start:
            rings.insert(0, [self._vert(p0 + d * (length * profile[0][0]), bones, colors, profile[0][0])])
        if len(rings[-1]) > 1:
            rings.append([self._vert(p0 + d * (length * profile[-1][0]), bones, colors, profile[-1][0])])
        for a, b in zip(rings, rings[1:]):
            self._bridge(a, b, n)

    def _bridge(self, a, b, n):
        new = self.bm.faces.new
        for i in range(n):
            j = (i + 1) % n
            if len(a) == 1:
                new((a[0], b[j], b[i]))
            elif len(b) == 1:
                new((a[i], a[j], b[0]))
            else:
                new((a[i], a[j], b[j], b[i]))

    def ellipsoid(self, centre, radii, n, rings, bones, colors):
        """Ellipsoid (radii rx, ry, rz) as a vertical tube; bones as for tube()."""
        cx, cy, cz = centre
        rx, ry, rz = radii
        profile = [(k / rings, rx * math.sin(math.pi * k / rings), ry * math.sin(math.pi * k / rings))
                   for k in range(rings + 1)]
        profile[0] = (0.0, 0, 0)
        profile[-1] = (1.0, 0, 0)
        self.tube((cx, cy, cz - rz), (cx, cy, cz + rz), profile, n, bones, colors)

    def box(self, centre, size, color, taper=0.0, yaw=0.0):
        """Axis box (size x, y, z) with the top face shrunk by `taper` metres per side and yawed (degrees)."""
        cx, cy, cz = centre
        sx, sy, sz = (a / 2 for a in size)
        co, si = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        verts = []
        for zk in (-1, 1):
            tx, ty = (sx - taper, sy - taper) if zk > 0 else (sx, sy)
            for xk, yk in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                x, y = xk * tx, yk * ty
                v = self.bm.verts.new((cx + x * co - y * si, cy + x * si + y * co, cz + zk * sz))
                self.colors[v] = rgba(color)
                self.wtag[v] = self.tag
                verts.append(v)
        new = self.bm.faces.new
        faces = [new(verts[0:4]), new(verts[4:8][::-1])]
        for i in range(4):
            j = (i + 1) % 4
            faces.append(new((verts[i], verts[j], verts[4 + j], verts[4 + i])))
        if not self.bevel_boxes:
            return
        edges = {e for f in faces for e in f.edges}
        width = min(0.012, min(size) * 0.18)
        res = bmesh.ops.bevel(self.bm, geom=list(edges), offset=width, segments=1, profile=0.5, affect="EDGES")
        for v in res["verts"]:
            self.colors[v] = rgba(color)

    def rings(self, rings, bones):
        """Custom surface: rings = [(t, [(pos, linear_rgba), ...])]; a ring with one point is a pole.
        Rings with equal point counts are bridged in order; bones as for tube() along t."""
        verts = []
        for t, pts in rings:
            row = []
            for pos, col in pts:
                v = self.bm.verts.new(pos)
                for bone, w in self._weights(bones, t).items():
                    if w > 1e-4:
                        v[self.deform][self._group(bone)] = w
                self.colors[v] = col
                self.wtag[v] = self.tag
                row.append(v)
            verts.append(row)
        for a, b in zip(verts, verts[1:]):
            self._bridge(a, b, max(len(a), len(b)))

    def to_object(self, name, color_attribute="Col", skinned=True, wind=None):
        """wind=(power, base): also writes the Wind colour attribute (see ART_GUIDE 4e): R = sway weight
        ((z - base)/(zmax - base))**power, G = flutter phase, B = leaf mask, from `self.tag` = (leaf, phase)."""
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        col = self.bm.loops.layers.float_color.new(color_attribute)
        for face in self.bm.faces:
            for loop in face.loops:
                loop[col] = self.colors[loop.vert]
        if wind:
            power, base = wind
            zs = [v.co.z for v in self.bm.verts]
            z1 = max(zs)
            wl = self.bm.loops.layers.float_color.new("Wind")
            for face in self.bm.faces:
                for loop in face.loops:
                    leaf, phase = self.wtag.get(loop.vert, (0.0, 0.0))
                    r = max(0.0, min(1.0, (loop.vert.co.z - base) / max(z1 - base, 1e-3))) ** power
                    loop[wl] = (r, phase, leaf, 1.0)
        self.bm.verts.index_update()
        self.proxy_idx = {v.index: p for v, p in self.proxy.items() if v.is_valid}
        mesh = bpy.data.meshes.new(name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        if skinned:
            for bone in self.groups:
                obj.vertex_groups.new(name=bone)
        return obj


def proxy_normals(obj, proxy_idx, strength: float = 0.85) -> None:
    """Smooth canopy shading: loop normals of proxied vertices lean towards a proxy shape.
    proxy = ("e", centre, radii): ellipsoid normal; ("c", (x, y), up): cone side normal with `up` z lift."""
    mesh = obj.data
    normals = [Vector(l.vector) for l in mesh.corner_normals]
    co = [v.co for v in mesh.vertices]
    for li, loop in enumerate(mesh.loops):
        p = proxy_idx.get(loop.vertex_index)
        if p is None:
            continue
        d = co[loop.vertex_index]
        if p[0] == "c" and normals[li].z < -0.5:
            continue
        if p[0] == "e":
            (cx, cy, cz), (rx, ry, rz) = p[1], p[2]
            pn = Vector(((d.x - cx) / rx ** 2, (d.y - cy) / ry ** 2, (d.z - cz) / rz ** 2))
        else:
            pn = Vector((d.x - p[1][0], d.y - p[1][1], 0.0))
            pn = pn.normalized() if pn.length > 1e-5 else Vector((0, 0, 1))
            pn.z = p[2]
        if pn.length < 1e-6:
            continue
        normals[li] = (pn.normalized() * strength + normals[li] * (1.0 - strength)).normalized()
    mesh.normals_split_custom_set([tuple(n) for n in normals])


def finish_static(mb, name: str, size: int = 512, noise_scale: float = 8.0, wear="city", edge_wear: float = 0.5,
                  pbr=None, wind=None, emissive: bool = False, extra=None) -> None:
    """Static (unskinned) vertex-colored asset to a baked single-material GLB at the --out path.
    pbr: None | "full" | "lite" (see bake_albedo); wind: None | (power, base_z) for the Wind attribute.
    emissive: glow-palette pixels also go to an emissive texture; extra: callable adding objects before export."""
    obj = mb.to_object(name, skinned=False, wind=wind)
    obj.data.materials.append(painted_vertex_material(f"mat_{name}", noise_scale=noise_scale))
    finalize(obj)
    if mb.proxy_idx:
        proxy_normals(obj, mb.proxy_idx)
    smart_uv(obj)
    bake_albedo(obj, size, wear=wear, edge_wear=edge_wear, pbr=pbr, emissive=emissive)
    obj.data.color_attributes.remove(obj.data.color_attributes["Col"])
    STATE.update(pbr=bool(pbr), wind=bool(wind))
    if wind:
        obj.data.color_attributes.active_color = obj.data.color_attributes["Wind"]
    if extra:
        extra()
    print(f"[hae] tris={tri_count()} pbr={pbr} wind={bool(wind)}")
    export_glb(parse_out())


def make_armature(name: str, bones):
    """bones: [(name, parent|None, head, tail, deform)]; rest pose is the edit-bone pose, roll 0."""
    data = bpy.data.armatures.new(name)
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for bone, parent, head, tail, deform in bones:
        eb = data.edit_bones.new(bone)
        eb.head, eb.tail = head, tail
        eb.use_deform = deform
        if parent:
            eb.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return obj


def bind_mesh(mesh_obj, arm_obj) -> None:
    """Parent the mesh to the armature; weights come from vertex groups named after bones."""
    mesh_obj.parent = arm_obj
    mod = mesh_obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj


class Clip:
    """One keyframed action. Rotations are degrees about armature-space axes (X lateral, Y depth,
    Z up) applied in the parent's frame; location entries are armature-space deltas in metres."""

    def __init__(self, arm_obj, name: str, interpolation: str = "BEZIER"):
        self.arm = arm_obj
        self.name = name
        self.prev = {}
        self.deform = [b.name for b in arm_obj.data.bones if b.use_deform]
        ad = arm_obj.animation_data_create()
        self.action = bpy.data.actions.new(name)
        ad.action = self.action
        bpy.context.preferences.edit.keyframe_new_interpolation_type = interpolation
        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "QUATERNION"

    def key(self, frame: int, rot=None, loc=None) -> None:
        rot = rot or {}
        loc = loc or {}
        for bone in self.deform:
            pb = self.arm.pose.bones[bone]
            r_rest = pb.bone.matrix_local.to_3x3()
            r_world = Euler([math.radians(a) for a in rot.get(bone, (0, 0, 0))], "XYZ").to_matrix()
            q = (r_rest.inverted() @ r_world @ r_rest).to_quaternion()
            prev = self.prev.get(bone)
            if prev is not None and q.dot(prev) < 0:
                q.negate()
            self.prev[bone] = q.copy()
            pb.rotation_quaternion = q
            pb.keyframe_insert("rotation_quaternion", frame=frame)
            if bone in loc:
                pb.location = r_rest.inverted() @ Vector(loc[bone])
                pb.keyframe_insert("location", frame=frame)

    def push(self, start: int = 0) -> None:
        ad = self.arm.animation_data
        track = ad.nla_tracks.new()
        track.name = self.name
        track.strips.new(self.name, start, self.action)
        ad.action = None
