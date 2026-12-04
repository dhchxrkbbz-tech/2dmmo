"""Armor modules skinned to the humanoid_base armature (bone names from hae/humanoid.py).

Every piece is an inflated copy of the body surface (same profile rows + an offset), so it sits just
outside the body in A-pose and deforms with the same weights. Styles per item id:
t1_a leather, t1_b iron, t2_a knight (plate + gold), t2_b ranger (green leather); (2, "u") whisper (unique cowl/shroud).
"""
import math

import bpy

from hae import common as c
from hae import humanoid as h

STYLE = {(1, "a"): "leather", (1, "b"): "iron", (2, "a"): "knight", (2, "b"): "ranger", (2, "u"): "whisper", (2, "d"): "drowned", (2, "c"): "cinder", (2, "k"): "colossus"}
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


def shell(mb, p, rows, t0, t1, off, bones, colors, n=22, subdiv=1, flare=None, cap_start=True):
    """Body tube section t0..t1 inflated by `off` (flare(t) adds extra radius)."""
    p0, p1 = (tuple(a + (b - a) * t for a, b in zip(*p)) for t in (t0, t1))
    ts = [t0] + [r[0] for r in rows if t0 + 1e-6 < r[0] < t1 - 1e-6] + [t1]
    prof = []
    for t in ts:
        rx, ry = surface(rows, t, off + (flare(t) if flare else 0.0))
        prof.append(((t - t0) / (t1 - t0), rx, ry))
    span = t1 - t0
    mb.tube(p0, p1, prof, n, [((t - t0) / span, b) for t, b in bones],
            [((t - t0) / span, col) for t, col in colors] if isinstance(colors, list) else colors, subdiv, cap_start)


def torso(mb, z0, z1, off, colors, n=16, flare=None):
    t = lambda z: (z - 0.90) / 0.70
    shell(mb, h.TORSO_P, h.TORSO_ROWS, t(z0), t(z1), off, h.TORSO_BONES,
          [(t(z), col) for z, col in colors], n, 1, flare and (lambda tt: flare(0.90 + 0.70 * tt)))


def torso_front(z, x, off):
    """Point on the torso front surface (outside, plus offset)."""
    rx, ry = surface(h.TORSO_ROWS, (z - 0.90) / 0.70, off)
    return (x, -ry * math.sqrt(max(0.0, 1 - (x / max(rx, 1e-3)) ** 2)), z)


def sleeve(mb, side, s, t0, t1, off, colors, n=14):
    shell(mb, h.arm_p(s), h.ARM_ROWS, t0, t1, off, h.arm_bones(side), colors, n, cap_start=t0 > 0)


def pauldron(mb, side, s, rad, dx, dz, color, trim=None):
    """Shoulder plate large enough to hide the body's shoulder ball in every pose."""
    cx, cz = s * (0.235 + dx), 1.5 + dz
    bone = [(0, f"{side}UpperArm")]
    mb.ellipsoid((cx, 0, cz), rad, 14, 7, bone, color)
    if trim:
        z = cz - rad[2] * 0.55
        r = (rad[0] * .85 + .012, rad[1] * .85 + .012)
        mb.tube((cx, 0, z), (cx, 0, z + 0.025), [(0, *r), (1, *r)], 14, bone, trim)


def shoulder_cap(mb, side, s, color):
    """Cloth/leather cap over the body shoulder ball where a style has no pauldron."""
    r = tuple(a + 0.022 for a in h.SHOULDER_R)
    mb.ellipsoid((s * h.SHOULDER_C[0], 0, h.SHOULDER_C[1]), r, 14, 7, [(0, f"{side}UpperArm")], color)


def tassets(mb, hem_z, off, color, hem_color, flare_k=0.0, n=14):
    """Per-leg thigh cover (skirt/tassets) from the hip down to hem_z, skinned like the leg."""
    t1 = (0.97 - hem_z) / 0.89
    flare = (lambda t: flare_k * (t / t1) ** 2) if flare_k else None
    for side, s in SIDES:
        shell(mb, h.leg_p(s), h.LEG_ROWS, 0.0, t1, off, h.leg_bones(side), color, n, 1, flare, cap_start=False)
        shell(mb, h.leg_p(s), h.LEG_ROWS, t1 - 0.045, t1, off + 0.012, h.leg_bones(side), hem_color, n, 1,
              flare)


def chest(mb, style):
    belt = {"leather": DARK_LEATHER, "iron": DARK_LEATHER, "knight": GOLD, "ranger": DARK_LEATHER, "whisper": "#8E6BD1",
            "drowned": "#2F8F7A", "cinder": "#FF5A3C", "colossus": "#FFB030"}[style]
    if style == "leather":
        torso(mb, 0.97, 1.57, 0.016, [(1.06, "leather"), (1.60, "#8A5A34")])
        for side, s in SIDES:
            sleeve(mb, side, s, 0.0, 0.5, 0.016, [(1, "leather")])
            pauldron(mb, side, s, (.19, .17, .17), 0, -0.02, "#8A5A34")
        tassets(mb, 0.64, 0.026, "leather", DARK_LEATHER, 0.02)
        mb.box(torso_front(1.03, 0, .008), (.07, .02, .06), GOLD)
    elif style == "iron":
        torso(mb, 0.92, 1.57, 0.02, [(1.60, "#8A8F99")], flare=lambda z: 0.03 * max(0.0, (1.1 - z) / 0.18))
        for side, s in SIDES:
            sleeve(mb, side, s, 0.0, 0.5, 0.02, [(1, "#8A8F99")])
            pauldron(mb, side, s, (.205, .18, .17), 0, -0.02, SHADOW)
        tassets(mb, 0.58, 0.03, "#8A8F99", SHADOW, 0.025)
        mb.box(torso_front(1.03, 0, .01), (.07, .02, .06), GOLD)
    elif style == "knight":
        torso(mb, 0.92, 1.58, 0.03, [(1.0, SHADOW), (1.56, STEEL), (1.60, GOLD)],
              flare=lambda z: 0.045 * max(0.0, (1.12 - z) / 0.2))
        for side, s in SIDES:
            pauldron(mb, side, s, (.235, .2, .18), 0.02, -0.015, STEEL, GOLD)
            sleeve(mb, side, s, 0.0, 0.5, 0.03, [(1, SHADOW)])
        tassets(mb, 0.48, 0.042, STEEL, GOLD, 0.04, 12)
        mb.ellipsoid(torso_front(1.36, 0, .02), (.07, .025, .08), 10, 5, [(0, "UpperChest")], GOLD)
    elif style == "whisper":
        torso(mb, 0.90, 1.58, 0.025, [(1.0, "#241B33"), (1.35, "#3B2A5C"), (1.60, "#4B3575")],
              flare=lambda z: 0.07 * max(0.0, (1.15 - z) / 0.25))
        for side, s in SIDES:
            sleeve(mb, side, s, 0.0, 0.5, 0.03, [(1, "#3B2A5C")])
            pauldron(mb, side, s, (.205, .18, .16), 0.0, -0.01, "#241B33", "#8E6BD1")
        tassets(mb, 0.32, 0.04, "#241B33", "#8E6BD1", 0.1)
        mb.ellipsoid(torso_front(1.36, 0, .02), (.045, .02, .06), 8, 4, [(0, "UpperChest")], "#9EE6D8")
    elif style == "cinder":
        torso(mb, 0.90, 1.58, 0.035, [(1.0, "#1E1A1A"), (1.3, "#3A302C"), (1.6, "#4A3C36")], n=12,
              flare=lambda z: 0.04 * max(0.0, (1.12 - z) / 0.2))
        for side, s in SIDES:
            sleeve(mb, side, s, 0.0, 0.5, 0.032, [(1, "#2A2321")], 8)
            pauldron(mb, side, s, (.25, .2, .19), 0.02, -0.01, "#1E1A1A")
        tassets(mb, 0.45, 0.045, "#2A2321", "glow_red", 0.05, 8)
        mb.ellipsoid(torso_front(1.34, 0, .03), (.06, .022, .09), 8, 4, [(0, "UpperChest")], "glow_amber")
        mb.ellipsoid(torso_front(1.12, 0, .03), (.04, .02, .05), 8, 4, [(0, "UpperChest")], "glow_red")
    else:
        torso(mb, 0.94, 1.56, 0.02, [(1.15, GREEN), (1.60, "#4E7A3A")], flare=lambda z: 0.02 * max(0.0, (1.1 - z) / 0.16))
        for side, s in SIDES:
            sleeve(mb, side, s, 0.0, 0.5, 0.02, [(1, GREEN)])
        pauldron(mb, "Left", 1, (.195, .17, .16), 0.01, -0.01, "leather", GOLD)
        shoulder_cap(mb, "Right", -1, GREEN)
        tassets(mb, 0.5, 0.03, GREEN, DARK_GREEN, 0.035)
        pts = [torso_front(1.52, 0.12, .012), torso_front(1.3, 0.04, .012), torso_front(1.1, -0.06, .012),
               torso_front(1.0, -0.12, .012)]
        for a, b in zip(pts, pts[1:]):
            mb.tube(a, b, [(0, .018, .014), (1, .018, .014)], 6, [(0, "Chest")], "leather")
    _belt(mb, belt, style)


def _belt(mb, color, style):
    off = {"leather": 0.024, "iron": 0.03, "knight": 0.04, "ranger": 0.03, "whisper": 0.04, "cinder": 0.045}[style]
    torso(mb, 0.99, 1.06, off, [(1.06, color)], n=22)


def _dome(mb, off, t0, color):
    shell(mb, h.HAIR_P, h.HAIR_ROWS, t0, 1.0, off, [(0, "Head")], color, 24)


FULL_HELM_ROWS = [(0.0, .162, .184), (.1, .2, .221), (.3, .216, .238), (.55, .21, .232), (.8, .151, .173),
                  (.95, .076, .086), (1.0, 0, 0)]
FULL_HELM_P = ((0, .02, 1.575), (0, .02, 1.955))


def helmet(mb, style):
    head = [(0, "Head")]
    if style == "leather":
        _dome(mb, 0.02, 0.375, "leather")
        mb.tube((0, .03, 1.745), (0, .03, 1.765), [(0, .22, .243), (1, .22, .243)], 22, head, DARK_LEATHER)
    elif style == "iron":
        _dome(mb, 0.025, 0.375, "#8A8F99")
        mb.tube((0, .03, 1.73), (0, .03, 1.76), [(0, .215, .238), (1, .215, .238)], 22, head, SHADOW)
        mb.box((0, -.218, 1.69), (.03, .03, .13), SHADOW)
        for s in (1, -1):
            mb.box((s * .2, -.005, 1.68), (.02, .1, .13), "#8A8F99")
        mb.tube((0, .03, 1.87), (0, .03, 1.95), [(0, .025, .025), (1, 0, 0)], 6, head, GOLD)
    elif style == "knight":
        mb.tube(*FULL_HELM_P, FULL_HELM_ROWS, 24, head, [(0.3, STEEL), (1.0, STEEL)], 2)
        mb.tube((0, .02, 1.72), (0, .02, 1.76), [(0, .224, .245), (1, .224, .245)], 24, head, GOLD)
        mb.box((0, -.232, 1.705), (.2, .03, .035), "darkest")
        mb.box((0, -.232, 1.64), (.05, .03, .06), "darkest")
        mb.tube((0, -.1, 1.93), (0, .22, 1.9), [(0, .0, .0), (.15, .025, .04), (.7, .03, .06), (1, 0, 0)], 8, head, "#B33A2E")
        mb.tube((0, -.14, 1.915), (0, .2, 1.885), [(0, .018, .018), (1, .018, .018)], 6, head, GOLD)
    elif style == "whisper":
        mb.tube(*FULL_HELM_P, FULL_HELM_ROWS, 24, head, [(0.5, "#241B33"), (1.0, "#3B2A5C")], 2)
        mb.tube((0, .02, 1.74), (0, .02, 1.78), [(0, .224, .245), (1, .224, .245)], 24, head, "#8E6BD1")
        mb.box((0, -.232, 1.705), (.17, .03, .04), "darkest")
        for sx in (-1, 1):
            mb.ellipsoid((sx * .05, -.242, 1.705), (.022, .01, .014), 6, 4, head, "#9EE6D8")
        mb.tube((0, .22, 1.8), (0, .44, 1.5), [(0, .11, .11), (.6, .06, .06), (1, 0, 0)], 8, head, "#241B33")
    elif style == "colossus":
        mb.tube(*FULL_HELM_P, FULL_HELM_ROWS, 24, head, [(0.4, "#4A4540"), (1.0, "#6E675F")], 2)
        mb.tube((0, .02, 1.74), (0, .02, 1.79), [(0, .226, .248), (1, .226, .248)], 24, head, "#2A2623")
        mb.box((0, -.234, 1.705), (.19, .03, .045), "darkest")
        for sx in (-1, 1):
            mb.ellipsoid((sx * .055, -.244, 1.705), (.024, .01, .016), 6, 4, head, "glow_amber")
            mb.tube((sx * .2, 0, 1.8), (sx * .3, -.02, 1.98), [(0, .05, .05), (.6, .035, .035), (1, 0, 0)], 6, head, "#4A4540")
        mb.box((0, -.05, 1.97), (.025, .16, .05), "glow_red")
    else:
        _dome(mb, 0.03, 0.375, GREEN)
        mb.tube((0, .03, 1.745), (0, .03, 1.775), [(0, .225, .247), (1, .225, .247)], 22, head, DARK_GREEN)
        mb.ellipsoid((0, .13, 1.67), (.205, .17, .225), 16, 8, head, GREEN)
        mb.tube((0, .2, 1.74), (0, .42, 1.56), [(0, .1, .1), (.6, .05, .05), (1, 0, 0)], 8, head, DARK_GREEN)


def gloves(mb, style):
    col = {"leather": "leather", "iron": "#8A8F99", "knight": STEEL, "ranger": GREEN, "drowned": "#3C6F66"}[style]
    cuff_t = {"leather": 0.78, "iron": 0.68, "knight": 0.62, "ranger": 0.62, "drowned": 0.6}[style]
    cuff_col = {"leather": DARK_LEATHER, "iron": SHADOW, "knight": GOLD, "ranger": "leather", "drowned": "#7A8C7E"}[style]
    off = {"leather": 0.014, "iron": 0.018, "knight": 0.022, "ranger": 0.016, "drowned": 0.024}[style]
    for side, s in SIDES:
        sleeve(mb, side, s, cuff_t, 1.0, off, [(1, col)], 14)
        sleeve(mb, side, s, cuff_t, cuff_t + 0.07, off + 0.012, [(1, cuff_col)], 14)
        shell(mb, h.hand_p(s), h.HAND_ROWS, 0.0, 1.0, off, [(0, f"{side}Hand")], col, 14)
        if style in ("iron", "knight", "drowned"):
            mb.ellipsoid(tuple(a + (b - a) * .35 for a, b in zip(*h.hand_p(s))), (.045, .05, .05), 8, 4,
                         [(0, f"{side}Hand")], {"iron": SHADOW, "knight": GOLD, "drowned": "glow_cyan"}[style])


def boots(mb, style):
    col = {"leather": "leather", "iron": "#8A8F99", "knight": STEEL, "ranger": "#6B4A2A", "drowned": "#3C6F66"}[style]
    top_z = {"leather": 0.24, "iron": 0.36, "knight": 0.46, "ranger": 0.42, "drowned": 0.5}[style]
    off = {"leather": 0.014, "iron": 0.02, "knight": 0.026, "ranger": 0.018, "drowned": 0.028}[style]
    cuff = {"leather": "#9A6A3E", "iron": SHADOW, "knight": GOLD, "ranger": GREEN, "drowned": "glow_cyan"}[style]
    t_top = (0.97 - top_z) / 0.89
    for side, s in SIDES:
        shell(mb, h.leg_p(s), h.LEG_ROWS, t_top, 1.0, off, h.leg_bones(side), col, 18)
        shell(mb, h.leg_p(s), h.LEG_ROWS, t_top, t_top + 0.07, off + 0.012, h.leg_bones(side), cuff, 18)
        shell(mb, h.foot_p(s), h.FOOT_ROWS, 0.0, 1.0, off + 0.004, h.foot_bones(side), col, 16)
        if style in ("iron", "knight", "drowned"):
            fp = h.foot_p(s)
            mb.ellipsoid((fp[0][0], -0.27, 0.06), (.09, .1, .065), 10, 5, [(0, f"{side}Toes")],
                         {"iron": SHADOW, "knight": GOLD, "drowned": "#7A8C7E"}[style])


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
    wear = "unique" if variant in ("u", "d", "c", "k") else f"t{tier}"
    if slot == "boots":
        wear = (wear, {"contact": 0.5})
    c.bake_albedo(obj, 512, wear=wear, pbr="full")
    obj.data.color_attributes.remove(obj.data.color_attributes["Col"])
    rig = h.make_rig()
    c.bind_mesh(obj, rig)
    bpy.context.view_layer.objects.active = rig
    print(f"[hae] tris={c.tri_count()}")
    c.export_glb(c.parse_out())
