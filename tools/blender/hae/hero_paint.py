"""Texel-space painting on top of common.bake_albedo for the hero (characters/humanoid_base.py).

bake_albedo works from vertex colours, so detail smaller than the mesh spacing (brows, lash lines, stubble grain)
cannot come from there. This pass bakes object-space position, the flat vertex colour and the `hero_part` face
attribute per texel through the same UVs, lets the painters edit the albedo/ORM pixels, and repacks the images.
"""
import bpy
import numpy as np

from hae import common as c

POS_SCALE, POS_OFFSET = 0.25, 0.5


def _float_image(name, size):
    img = bpy.data.images.new(name, size, size, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    return img


def texel_maps(obj, size):
    """Returns (P [N,3] metres, col [N,3] linear vertex colour, part [N] int) for every texel of the bake images."""
    nt = obj.active_material.node_tree
    out = nt.nodes["Material Output"]
    surface = out.inputs["Surface"].links[0].from_socket
    tex = nt.nodes.new("ShaderNodeTexImage")
    tmp = [tex]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mapn = nt.nodes.new("ShaderNodeVectorMath")
    mapn.operation = "MULTIPLY_ADD"
    mapn.inputs[1].default_value = (POS_SCALE,) * 3
    mapn.inputs[2].default_value = (POS_OFFSET,) * 3
    nt.links.new(geo.outputs["Position"], mapn.inputs[0])
    nt.links.new(mapn.outputs["Vector"], sep.inputs[0])
    vcol = nt.nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "Col"
    vsep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(vcol.outputs["Color"], vsep.inputs[0])
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "hero_part"
    zero = nt.nodes.new("ShaderNodeValue")
    zero.outputs[0].default_value = 0.0
    one = nt.nodes.new("ShaderNodeValue")
    one.outputs[0].default_value = 1.0
    tmp += [geo, sep, mapn, vcol, vsep, attr, zero, one]
    imgs = {k: _float_image(f"tmp_{k}", size) for k in ("pos", "col", "part")}
    before = set(nt.nodes)
    bake = bpy.context.scene.render.bake
    margin = bake.margin
    bake.margin = 0  # island texels only; edit_image re-grows the margin from painted texels
    c._emit_bake(obj, nt, out, tex, imgs["pos"], [sep.outputs[i] for i in range(3)])
    c._emit_bake(obj, nt, out, tex, imgs["col"], [vsep.outputs[i] for i in range(3)])
    c._emit_bake(obj, nt, out, tex, imgs["part"], [attr.outputs["Fac"], one.outputs[0], zero.outputs[0]])
    bake.margin = margin
    tmp += [n for n in nt.nodes if n not in before]
    nt.links.new(surface, out.inputs["Surface"])
    for n in tmp:
        nt.nodes.remove(n)
    pos = (c._pixels(imgs["pos"])[:, :3] - POS_OFFSET) / POS_SCALE
    col = c._pixels(imgs["col"])[:, :3]
    pp = c._pixels(imgs["part"])
    inside = pp[:, 1] > 0.5
    part = np.where(inside, np.rint(pp[:, 0]), -1).astype(int)
    for img in imgs.values():
        bpy.data.images.remove(img)
    return pos, col, part


def srgb(lin):
    """Linear colour to the sRGB-encoded values stored in the 8-bit albedo image."""
    lin = np.clip(np.asarray(lin, float), 0, 1)
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)


def read_image(name):
    return c._pixels(bpy.data.images[name]).copy()


def grow_margin(px, inside, size, steps=8):
    """Refill texels outside the UV islands from their painted neighbours (like the bake's EXTEND margin)."""
    img = px.reshape(size, size, 4)
    known = inside.reshape(size, size).copy()
    for _ in range(steps):
        acc = np.zeros_like(img)
        cnt = np.zeros((size, size, 1), np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            k = np.roll(known, (dy, dx), (0, 1))[..., None]
            acc += np.roll(img, (dy, dx), (0, 1)) * k
            cnt += k
        new = (~known) & (cnt[..., 0] > 0)
        img[new] = acc[new] / cnt[new]
        known |= new


def edit_image(name, fn, part=None):
    """Apply fn(pixels [N,4]) to a packed bake image, re-grow its margins (given part) and repack it."""
    img = bpy.data.images[name]
    px = c._pixels(img)
    fn(px)
    if part is not None:
        grow_margin(px, part >= 0, img.size[0])
    img.pixels.foreach_set(px.ravel())
    img.update()
    img.pack()


def unify(px, P, ao, part, labels, eye_part=2):
    """Gentle hand-painted unification of the sRGB albedo: one value range and saturation, cool shadows / warm lights,
    brush-stroke variation and soft highlights on cloth folds (high AO), scuffed leather. Eyes stay untouched."""
    sel = np.nonzero(part != eye_part)[0]
    sel = sel[part[sel] >= 0]
    v = px[sel, :3].astype(np.float64)
    lum = (v @ np.array([0.2126, 0.7152, 0.0722]))[:, None]
    v = lum + (v - lum) * 0.95
    v = v * 0.94 + 0.028
    lum = (v @ np.array([0.2126, 0.7152, 0.0722]))[:, None]
    v += np.clip(0.38 - lum, 0, 1) * np.array([-0.03, 0.0, 0.07]) + np.clip(lum - 0.58, 0, 1) * np.array([0.06, 0.02, -0.04])
    p = P[sel]
    body = part[sel] == 0
    brush = np.sin(p[:, 2] * 85 + 3.0 * np.sin(p[:, 0] * 23 + p[:, 1] * 17)) * np.sin(p[:, 0] * 41 - p[:, 2] * 7)
    v *= np.where(body, 1 + 0.022 * brush, 1.0)[:, None]
    a = ao[sel]
    t = np.clip((a - 0.86) / 0.14, 0, 1) * body
    v += (t * 0.035)[:, None] * np.array([1.0, 0.92, 0.78])
    lab = np.asarray(labels)[sel]
    leather = np.isin(lab, ("boot", "boot_top", "belt", "pouch"))
    cell = np.floor(p * 260.0)
    rnd = np.modf(np.abs(np.sin(cell @ np.array([12.9898, 78.233, 37.719])) * 43758.5453))[0]
    scuff = leather * (rnd > 0.9) * np.clip((a - 0.6) / 0.4, 0, 1)
    v = v * (1 - 0.3 * scuff)[:, None] + np.array([0.52, 0.40, 0.30]) * (0.3 * scuff)[:, None]
    px[sel, :3] = np.clip(v, 0, 1)
