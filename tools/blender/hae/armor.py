"""Armor modules skinned to the humanoid_base armature (bone names from hae/humanoid.py).

Every piece is an inflated copy of the body surface (same profile rows + an offset), so it sits just
outside the body in A-pose and deforms with the same weights. Styles per item id:
t1_a leather, t1_b iron, t2_a knight (plate + gold), t2_b ranger (green leather); (2, "u") whisper (unique cowl/shroud).
"""
import math

import bpy

from hae import common as c
from hae import humanoid as h

STYLE = {(1, "a"): "leather", (1, "b"): "iron", (2, "a"): "knight", (2, "b"): "ranger", (2, "u"): "whisper"}
GOLD, SHADOW, STEEL = "gold", "metal_shadow", "#B9BEC8"
DARK_LEATHER, GREEN, DARK_GREEN = "#5A3720", "cloth_green", "#34552A"
SIDES = (("Left", 1), ("Right", -1))


def _lerp_rows(rows, t):
    for (ta, *ra), (tb, *rb) in zip(rows, rows[1:]):
        if ta - 1e-9 <= t <= tb + 1e-9:
            k = 0 if tb == ta else (t - ta) / (tb - ta)
            return [a + (b - a) * k for a, b in zip(ra, rb)]
    return list(rows[-1][1:])


def surface(rows, t, off=0.0):
    rx, ry = _lerp_rows(rows, t)
    return (rx + off, ry + off) if rx > 0 else (0.0, 0.0)


def shell(mb, p, rows, t0, t1, off, bones, colors, n=22, subdiv=1, flare=None):
    """Body tube section t0..t1 inflated by `off` (flare(t) adds extra radius)."""
    p0, p1 = (tuple(a + (b - a) * t for a, b in zip(*p)) for t in (t0, t1))
    ts = [t0] + [r[0] for r in rows if t0 + 1e-6 < r[0] < t1 - 1e-6] + [t1]
    prof = []
    for t in ts:
        rx, ry = surface(rows, t, off + (flare(t) if flare else 0.0))
        prof.append(((t - t0) / (t1 - t0), rx, ry))
    span = t1 - t0
    mb.tube(p0, p1, prof, n, [((t - t0) / span, b) for t, b in bones],
            [((t - t0) / span, col) for t, col in colors] if isinstance(colors, list) else colors, subdiv)


def torso(mb, z0, z1, off, colors, n=22, flare=None):
    t = lambda z: (z - 0.90) / 0.70
    shell(mb, h.TORSO_P, h.TORSO_ROWS, t(z0), t(z1), off, h.TORSO_BONES,
          [(t(z), col) for z, col in colors], n, 1, flare and (lambda tt: flare(0.90 + 0.70 * tt)))


def torso_front(z, x, off):
    """Point on the torso front surface (outside, plus offset)."""
    rx, ry = surface(h.TORSO_ROWS, (z - 0.90) / 0.70, off)
    return (x, -ry * math.sqrt(max(0.0, 1 - (x / max(rx, 1e-3)) ** 2)), z)


def sleeve(mb, side, s, t0, t1, off, colors, n=16):
    shell(mb, h.arm_p(s), h.ARM_ROWS, t0, t1, off, h.arm_bones(side), colors, n)


def pauldron(mb, side, s, rad, dx, dz, color, trim=None):
    cx, cz = s * (0.235 + dx), 1.5 + dz
    bone = [(0, f"{side}UpperArm")]
    mb.ellipsoid((cx, 0, cz), rad, 14, 7, bone, color)
    if trim:
        z = cz - rad[2] * 0.5
        mb.tube((cx, 0, z), (cx, 0, z + 0.02), [(0, rad[0] * .9 + .01, rad[1] * .9 + .01),
                (1, rad[0] * .9 + .01, rad[1] * .9 + .01)], 14, bone, trim)


def chest(mb, style):
    belt = {"leather": DARK_LEATHER, "iron": DARK_LEATHER, "knight": GOLD, "ranger": DARK_LEATHER, "whisper": "#8E6BD1"}[style]
    if style == "leather":
        torso(mb, 0.97, 1.57, 0.016, [(1.06, "leather"), (1.60, "#8A5A34")])
        for side, s in SIDES:
            pauldron(mb, side, s, (.15, .14, .14), 0, -0.02, "#8A5A34")
        mb.box(torso_front(1.03, 0, .008), (.07, .02, .06), GOLD)
    elif style == "iron":
        torso(mb, 0.92, 1.57, 0.02, [(1.60, "#8A8F99")], flare=lambda z: 0.03 * max(0.0, (1.1 - z) / 0.18))
        for side, s in SIDES:
            sleeve(mb, side, s, 0.0, 0.42, 0.018, [(1, "#8A8F99")])
            pauldron(mb, side, s, (.165, .15, .15), 0, -0.02, SHADOW)
        mb.box(torso_front(1.03, 0, .01), (.07, .02, .06), GOLD)
    elif style == "knight":
        torso(mb, 0.92, 1.58, 0.03, [(1.0, SHADOW), (1.56, STEEL), (1.60, GOLD)],
              flare=lambda z: 0.045 * max(0.0, (1.12 - z) / 0.2))
        for side, s in SIDES:
            pauldron(mb, side, s, (.2, .18, .15), 0.02, 0.02, STEEL, GOLD)
            sleeve(mb, side, s, 0.2, 0.46, 0.025, [(1, SHADOW)])
        mb.ellipsoid(torso_front(1.36, 0, .02), (.07, .025, .08), 10, 5, [(0, "UpperChest")], GOLD)
    elif style == "whisper":
        torso(mb, 0.90, 1.58, 0.025, [(1.0, "#241B33"), (1.35, "#3B2A5C"), (1.60, "#4B3575")],
              flare=lambda z: 0.07 * max(0.0, (1.15 - z) / 0.25))
        for side, s in SIDES:
            sleeve(mb, side, s, 0.0, 0.5, 0.03, [(1, "#3B2A5C")])
            pauldron(mb, side, s, (.17, .15, .13), 0.0, 0.0, "#241B33", "#8E6BD1")
        mb.ellipsoid(torso_front(1.36, 0, .02), (.045, .02, .06), 8, 4, [(0, "UpperChest")], "#9EE6D8")
    else:
        torso(mb, 0.94, 1.56, 0.02, [(1.15, GREEN), (1.60, "#4E7A3A")], flare=lambda z: 0.02 * max(0.0, (1.1 - z) / 0.16))
        for side, s in SIDES:
            sleeve(mb, side, s, 0.0, 0.3, 0.02, [(1, GREEN)])
        pauldron(mb, "Left", 1, (.16, .15, .12), 0.01, 0.0, "leather", GOLD)
        pts = [torso_front(1.52, 0.12, .012), torso_front(1.3, 0.04, .012), torso_front(1.1, -0.06, .012),
               torso_front(1.0, -0.12, .012)]
        for a, b in zip(pts, pts[1:]):
            mb.tube(a, b, [(0, .018, .014), (1, .018, .014)], 6, [(0, "Chest")], "leather")
    _belt(mb, belt, style)


def _belt(mb, color, style):
    off = {"leather": 0.024, "iron": 0.03, "knight": 0.04, "ranger": 0.03, "whisper": 0.04}[style]
    torso(mb, 0.99, 1.06, off, [(1.06, color)], n=22)


def _dome(mb, off, t0, color):
    shell(mb, h.HAIR_P, h.HAIR_ROWS, t0, 1.0, off, [(0, "Head")], color, 22)


FULL_HELM_ROWS = [(0.0, .15, .17), (.1, .185, .205), (.3, .2, .22), (.55, .195, .215), (.8, .14, .16),
                  (.95, .07, .08), (1.0, 0, 0)]
FULL_HELM_P = ((0, .02, 1.58), (0, .02, 1.93))


def helmet(mb, style):
    head = [(0, "Head")]
    if style == "leather":
        _dome(mb, 0.02, 0.375, "leather")
        mb.tube((0, .03, 1.745), (0, .03, 1.765), [(0, .205, .225), (1, .205, .225)], 22, head, DARK_LEATHER)
    elif style == "iron":
        _dome(mb, 0.025, 0.375, "#8A8F99")
        mb.tube((0, .03, 1.73), (0, .03, 1.76), [(0, .2, .22), (1, .2, .22)], 22, head, SHADOW)
        mb.box((0, -.2, 1.69), (.03, .03, .13), SHADOW)
        for s in (1, -1):
            mb.box((s * .185, -.005, 1.68), (.02, .1, .13), "#8A8F99")
        mb.tube((0, .03, 1.87), (0, .03, 1.95), [(0, .025, .025), (1, 0, 0)], 6, head, GOLD)
    elif style == "knight":
        mb.tube(*FULL_HELM_P, FULL_HELM_ROWS, 24, head, [(0.3, STEEL), (1.0, STEEL)], 2)
        mb.tube((0, .02, 1.72), (0, .02, 1.76), [(0, .207, .227), (1, .207, .227)], 24, head, GOLD)
        mb.box((0, -.212, 1.705), (.2, .03, .035), "darkest")
        mb.box((0, -.212, 1.64), (.05, .03, .06), "darkest")
        mb.tube((0, -.1, 1.93), (0, .22, 1.9), [(0, .0, .0), (.15, .025, .04), (.7, .03, .06), (1, 0, 0)], 8, head, "#B33A2E")
        mb.tube((0, -.14, 1.915), (0, .2, 1.885), [(0, .018, .018), (1, .018, .018)], 6, head, GOLD)
    elif style == "whisper":
        mb.tube(*FULL_HELM_P, FULL_HELM_ROWS, 24, head, [(0.5, "#241B33"), (1.0, "#3B2A5C")], 2)
        mb.tube((0, .02, 1.74), (0, .02, 1.78), [(0, .207, .227), (1, .207, .227)], 24, head, "#8E6BD1")
        mb.box((0, -.212, 1.705), (.17, .03, .04), "darkest")
        for sx in (-1, 1):
            mb.ellipsoid((sx * .05, -.222, 1.705), (.022, .01, .014), 6, 4, head, "#9EE6D8")
        mb.tube((0, .2, 1.8), (0, .42, 1.5), [(0, .11, .11), (.6, .06, .06), (1, 0, 0)], 8, head, "#241B33")
    else:
        _dome(mb, 0.03, 0.375, GREEN)
        mb.tube((0, .03, 1.745), (0, .03, 1.775), [(0, .21, .23), (1, .21, .23)], 22, head, DARK_GREEN)
        mb.ellipsoid((0, .13, 1.67), (.19, .16, .21), 14, 7, head, GREEN)
        mb.tube((0, .2, 1.74), (0, .42, 1.56), [(0, .1, .1), (.6, .05, .05), (1, 0, 0)], 8, head, DARK_GREEN)


def gloves(mb, style):
    col = {"leather": "leather", "iron": "#8A8F99", "knight": STEEL, "ranger": GREEN}[style]
    cuff_t = {"leather": 0.78, "iron": 0.68, "knight": 0.62, "ranger": 0.62}[style]
    cuff_col = {"leather": DARK_LEATHER, "iron": SHADOW, "knight": GOLD, "ranger": "leather"}[style]
    off = {"leather": 0.014, "iron": 0.018, "knight": 0.022, "ranger": 0.016}[style]
    for side, s in SIDES:
        sleeve(mb, side, s, cuff_t, 1.0, off, [(1, col)], 14)
        sleeve(mb, side, s, cuff_t, cuff_t + 0.07, off + 0.012, [(1, cuff_col)], 14)
        shell(mb, h.hand_p(s), h.HAND_ROWS, 0.0, 1.0, off, [(0, f"{side}Hand")], col, 14)
        if style in ("iron", "knight"):
            mb.ellipsoid(tuple(a + (b - a) * .35 for a, b in zip(*h.hand_p(s))), (.045, .05, .05), 8, 4,
                         [(0, f"{side}Hand")], SHADOW if style == "iron" else GOLD)


def boots(mb, style):
    col = {"leather": "leather", "iron": "#8A8F99", "knight": STEEL, "ranger": "#6B4A2A"}[style]
    top_z = {"leather": 0.24, "iron": 0.36, "knight": 0.46, "ranger": 0.42}[style]
    off = {"leather": 0.014, "iron": 0.02, "knight": 0.026, "ranger": 0.018}[style]
    cuff = {"leather": "#9A6A3E", "iron": SHADOW, "knight": GOLD, "ranger": GREEN}[style]
    t_top = (0.97 - top_z) / 0.89
    for side, s in SIDES:
        shell(mb, h.leg_p(s), h.LEG_ROWS, t_top, 1.0, off, h.leg_bones(side), col, 18)
        shell(mb, h.leg_p(s), h.LEG_ROWS, t_top, t_top + 0.07, off + 0.012, h.leg_bones(side), cuff, 18)
        shell(mb, h.foot_p(s), h.FOOT_ROWS, 0.0, 1.0, off + 0.004, h.foot_bones(side), col, 16)
        if style in ("iron", "knight"):
            fp = h.foot_p(s)
            mb.ellipsoid((fp[0][0], -0.27, 0.06), (.075, .09, .055), 10, 5, [(0, f"{side}Toes")], SHADOW if style == "iron" else GOLD)


PIECES = {"helmet": helmet, "chest": chest, "gloves": gloves, "boots": boots}


def build(slot: str, tier: int, variant: str, name: str) -> None:
    """Build one armor GLB (mesh skinned to the shared rig, armature exported with it)."""
    c.reset_scene()
    scene = bpy.context.scene
    scene.frame_start = 0
    mb = c.MeshBuilder()
    PIECES[slot](mb, STYLE[(tier, variant)])
    obj = mb.to_object(name)
    default = {"helmet": "Head", "chest": "Chest"}.get(slot, "Chest")
    loose = [v.index for v in obj.data.vertices if not v.groups]
    if loose:
        group = obj.vertex_groups.get(default) or obj.vertex_groups.new(name=default)
        group.add(loose, 1.0, "REPLACE")
    obj.data.materials.append(c.painted_vertex_material(f"mat_{name}"))
    c.finalize(obj)
    c.smart_uv(obj)
    c.bake_albedo(obj, 512)
    obj.data.color_attributes.remove(obj.data.color_attributes["Col"])
    rig = h.make_rig()
    c.bind_mesh(obj, rig)
    bpy.context.view_layer.objects.active = rig
    print(f"[hae] tris={c.tri_count()}")
    c.export_glb(c.parse_out())
