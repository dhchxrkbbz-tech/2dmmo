"""Skeletal body parts on the shared hero rig: skull, spine, ribcage, pelvis, limb bones, hands, feet.

Every part is a rigid piece bound to one bone (bones do not bend), built from armor_fit sweeps / ellipsoids.
Sizes follow the hero (1.85 m, torso rows of hae/humanoid.py); the ribcage is ~0.88 of the hero torso so cloth
and armour fitted to the hero body sit close to it. Character faces -Y, left is +X.
"""
import math

from mathutils import Vector

from hae import armor_fit as F
from hae import humanoid as h

BONE, BONE_L, BONE_D, CART = "#D6C7A0", "#E6DAB8", "#A39572", "#BDAE88"
DARK = "#1A1618"
SIDES = (("Left", 1), ("Right", -1))


def rigid(mb, bone):
    mb.part("all", wfun=lambda co, b=bone: {b: 1.0})


def torso_r(z):
    """Hero torso half width / depth at height z (hae/humanoid.py rows)."""
    t = (z - h.TORSO_Z0) / (h.TORSO_Z1 - h.TORSO_Z0)
    rows = h.TORSO_ROWS
    for (t0, a0, b0), (t1, a1, b1) in zip(rows, rows[1:]):
        if t0 <= t <= t1 and t1 > t0:
            k = (t - t0) / (t1 - t0)
            return a0 + (a1 - a0) * k, b0 + (b1 - b0) * k
    return rows[-1][1], rows[-1][2]


def spine_y(z):
    """Spine centre depth: close to the back inside the ribcage, curving to the neck."""
    if z <= 1.46:
        return max(0.075, 0.86 * torso_r(z)[1])
    k = min(1.0, (z - 1.46) / 0.12)
    return 0.86 * torso_r(1.46)[1] * (1 - k) + 0.035 * k


def bone_for_z(z):
    for lim, name in ((1.02, "Hips"), (1.16, "Spine"), (1.34, "Chest"), (1.50, "UpperChest"), (9, "Neck")):
        if z < lim:
            return name
    return "Neck"


def shaft(mb, a, b, r, end=1.55, col=BONE, ends=BONE_L, bow=(0, 0, 0), n=7, flat=0.9):
    """Long bone a -> b: thick knobbed ends, narrow waist."""
    a, b, bow = Vector(a), Vector(b), Vector(bow)
    ts = (0.0, 0.07, 0.24, 0.5, 0.76, 0.93, 1.0)
    rs = (end * 0.7, end, 1.0, 0.8, 1.0, end, end * 0.7)
    path = [a.lerp(b, t) + bow * math.sin(math.pi * t) for t in ts]
    cols = [ends, ends, col, col, col, ends, ends]
    F.sweep(mb, path, [(r * k, r * k * flat) for k in rs], n, cols)


def knob(mb, p, r, col=BONE_L, squash=0.9):
    F.ell(mb, p, (r, r, r * squash), 8, 4, col)


def vertebra(mb, z, y, r, col=BONE):
    F.ell(mb, (0, y, z), (r, r * 0.9, 0.0125), 8, 3, col)
    F.sweep(mb, [(0, y + r * 0.5, z), (0, y + r * 1.25, z + 0.004), (0, y + r * 1.7, z - 0.006)],
            [(0.01, 0.007), (0.008, 0.006), (0.0, 0.0)], 4, BONE_D)


def spine(mb):
    zs = [1.00 + 0.0345 * k for k in range(15)]
    for k, z in enumerate(zs):
        rigid(mb, bone_for_z(z))
        vertebra(mb, z, spine_y(z), 0.03 - 0.0028 * k * 0.9)
    for k in range(4):
        z = 1.52 + 0.032 * k
        rigid(mb, "Neck")
        vertebra(mb, z, spine_y(z), 0.0185 - 0.0012 * k, BONE)


def ribcage(mb, count=8, scale=0.88, width=1.0):
    bone_of = lambda z: "UpperChest" if z > 1.34 else ("Chest" if z > 1.16 else "Spine")
    for k in range(count):
        z0 = 1.455 - 0.037 * k
        rx, ry = (v * scale for v in torso_r(z0))
        rx *= width
        reach = 168 - 7 * k * 1.6
        for s in (1, -1):
            pts, rad, cols = [], [], []
            sy = spine_y(z0)
            pts.append((s * 0.022, sy, z0 + 0.006))
            rad.append((0.013, 0.01))
            cols.append(BONE_L)
            ph = [18, 45, 75, 105, 130, reach]
            for i, deg in enumerate(ph):
                a = math.radians(deg)
                pts.append((s * rx * math.sin(a), ry * math.cos(a) - 0.01 * (1 - math.cos(a)), z0 - 0.052 * (deg / 180) ** 1.4))
                f = i / len(ph)
                rad.append((0.0125 - 0.003 * f, 0.0085 - 0.002 * f))
                cols.append(BONE if deg < 100 else CART)
            rigid(mb, bone_of(z0))
            F.sweep(mb, pts, rad, 6, cols, up=(0, 0, 1))
    rigid(mb, "UpperChest")
    top = Vector((0, -0.89 * torso_r(1.42)[1] * scale - 0.003, 1.475))
    bot = Vector((0, -0.97 * torso_r(1.25)[1] * scale - 0.002, 1.26))
    F.sweep(mb, [top, top.lerp(bot, 0.35), top.lerp(bot, 0.75), bot],
            [(0.034, 0.007), (0.027, 0.007), (0.02, 0.006), (0.012, 0.005)], 6, [BONE_L, BONE, BONE, CART], up=(1, 0, 0))
    for s in (1, -1):
        F.sweep(mb, [(s * 0.03, top.y + 0.004, 1.488), (s * 0.095, top.y + 0.006, 1.512), (s * 0.165, 0.0, 1.512),
                     (s * 0.205, -0.015, 1.498)],
                [(0.012, 0.009), (0.011, 0.009), (0.01, 0.008), (0.015, 0.012)], 6, [BONE_L, BONE, BONE, BONE_L])
        F.ell(mb, (s * 0.13, spine_y(1.4) + 0.012, 1.4), (0.07, 0.01, 0.085), 10, 4, BONE)
        F.sweep(mb, [(s * 0.07, spine_y(1.4) + 0.012, 1.465), (s * 0.13, spine_y(1.4) + 0.025, 1.44), (s * 0.2, 0.05, 1.5)],
                [(0.008, 0.006), (0.009, 0.007), (0.012, 0.01)], 5, BONE_D)


def pelvis(mb):
    rigid(mb, "Hips")
    F.ell(mb, (0, 0.075, 0.955), (0.06, 0.03, 0.07), 9, 4, BONE)
    for s in (1, -1):
        a = math.radians(24)
        u = (math.cos(a) * s, -math.sin(a), 0)
        v = (math.sin(a) * s, math.cos(a), 0)
        F.ell(mb, (s * 0.115, 0.015, 0.99), (0.034, 0.1, 0.08), 10, 5, BONE, (u, v, (0, 0, 1)))
        F.sweep(mb, [(s * 0.075, 0.095, 1.055), (s * 0.145, 0.04, 1.075), (s * 0.19, -0.04, 1.045), (s * 0.19, -0.085, 1.0)],
                [(0.012, 0.01), (0.014, 0.012), (0.013, 0.011), (0.011, 0.009)], 5, BONE_L)
        F.sweep(mb, [(s * 0.12, -0.075, 0.97), (s * 0.095, -0.1, 0.915), (s * 0.04, -0.105, 0.885)],
                [(0.014, 0.011), (0.012, 0.01), (0.011, 0.009)], 5, BONE)
        knob(mb, (s * 0.115, 0.0, 0.935), 0.036, BONE_L)
    F.sweep(mb, [(-0.04, -0.105, 0.885), (0, -0.112, 0.87), (0.04, -0.105, 0.885)],
            [(0.011, 0.009), (0.012, 0.01), (0.011, 0.009)], 5, BONE)


def skull(mb, jaw=True, teeth=True, glow="glow_amber", eye_r=0.011):
    rigid(mb, "Head")
    cz = 1.742
    F.ell(mb, (0, 0.018, cz), (0.088, 0.106, 0.094), 14, 8, BONE)
    F.ell(mb, (0, -0.03, cz - 0.03), (0.08, 0.075, 0.07), 12, 6, BONE_L)
    F.ell(mb, (0, -0.066, cz - 0.05), (0.05, 0.036, 0.046), 10, 5, BONE)
    F.sweep(mb, [(-0.082, -0.058, cz + 0.002), (-0.045, -0.092, cz + 0.016), (0.045, -0.092, cz + 0.016), (0.082, -0.058, cz + 0.002)],
            [(0.012, 0.012), (0.016, 0.014), (0.016, 0.014), (0.012, 0.012)], 6, [BONE_L, BONE_L, BONE_L, BONE_L])
    for s in (1, -1):
        F.ell(mb, (s * 0.039, -0.082, cz - 0.016), (0.026, 0.012, 0.028), 10, 5, DARK)
        F.ell(mb, (s * 0.039, -0.091, cz - 0.016), (eye_r, 0.006, eye_r * 1.15), 8, 4, glow)
        F.sweep(mb, [(s * 0.08, -0.03, cz - 0.03), (s * 0.075, -0.075, cz - 0.045), (s * 0.052, -0.1, cz - 0.05)],
                [(0.014, 0.011), (0.013, 0.011), (0.011, 0.009)], 5, BONE_L)
        F.ell(mb, (s * 0.087, 0.03, cz - 0.04), (0.01, 0.018, 0.026), 6, 3, BONE_D)
    F.prism(mb, [(-0.011, 0.0), (0.011, 0.0), (0.0, -0.034)], (0, -0.1, cz - 0.047), (1, 0, 0), (0, 0, 1), 0.01, DARK)
    if teeth:
        for k in range(-3, 4):
            x = k * 0.0105
            y = -0.098 + 0.0016 * k * k
            mb.box((x, y, cz - 0.092), (0.0088, 0.008, 0.013), BONE_L)
    if jaw:
        path = [(0.084, 0.032, cz - 0.02), (0.079, 0.0, cz - 0.075), (0.054, -0.07, cz - 0.118), (0, -0.098, cz - 0.126),
                (-0.054, -0.07, cz - 0.118), (-0.079, 0.0, cz - 0.075), (-0.084, 0.032, cz - 0.02)]
        F.sweep(mb, path, [(0.012, 0.011), (0.015, 0.012), (0.014, 0.012), (0.017, 0.013), (0.014, 0.012), (0.015, 0.012),
                           (0.012, 0.011)], 6, [BONE, BONE, BONE_L, BONE_L, BONE_L, BONE, BONE], up=(0, 0, 1))
        if teeth:
            for k in range(-3, 4):
                mb.box((k * 0.0098, -0.094 + 0.0016 * k * k, cz - 0.1), (0.0082, 0.0075, 0.012), BONE_L)


def arm(mb, s, thin=1.0):
    side = "Left" if s > 0 else "Right"
    sh, elbow, wrist, _ = h._arm_pts(s)
    sh, elbow, wrist = Vector(sh), Vector(elbow), Vector(wrist)
    rigid(mb, f"{side}UpperArm")
    knob(mb, sh + Vector((0, 0, 0.0)), 0.04 * thin, BONE_L)
    shaft(mb, sh + Vector((0, 0.0, 0)), elbow, 0.021 * thin, 1.5, bow=(0, 0.01, 0))
    knob(mb, elbow, 0.03 * thin, BONE_L)
    rigid(mb, f"{side}LowerArm")
    knob(mb, elbow, 0.03 * thin, BONE_L)
    shaft(mb, elbow + Vector((0, 0.012, 0)), wrist + Vector((0, 0.008, 0)), 0.014 * thin, 1.5, bow=(0, 0.008, 0))
    shaft(mb, elbow + Vector((0, -0.012, 0)), wrist + Vector((0, -0.01, 0)), 0.012 * thin, 1.5, bow=(0, -0.006, 0))
    knob(mb, wrist, 0.022 * thin, BONE_L)


def hand(mb, s, curl=1.0, splay=1.0):
    side = "Left" if s > 0 else "Right"
    wrist, tip = h.hand_p(s)
    wrist, tip = Vector(wrist), Vector(tip)
    d = (tip - wrist).normalized()
    palm = -(Vector((0, 1, 0)).cross(d)).normalized() * s
    if palm.dot(Vector((-s, 0, 0))) < 0:
        palm = -palm
    rigid(mb, f"{side}Hand")
    F.ell(mb, wrist + d * 0.03, (0.034, 0.03, 0.018), 8, 4, BONE, (Vector((0, 1, 0)), d.cross(Vector((0, 1, 0))).normalized(), d))
    lens = {0: (0.062, 0.034, 0.026, 0.02), 1: (0.07, 0.04, 0.03, 0.022), 2: (0.066, 0.038, 0.028, 0.02), 3: (0.056, 0.03, 0.024, 0.018)}
    for k, y in enumerate((-0.03, -0.01, 0.01, 0.028)):
        base = wrist + d * 0.02 + Vector((0, y * splay, 0))
        pts = [base]
        p = Vector(base)
        dirv = Vector(d)
        for i, ln in enumerate(lens[k]):
            bend = (0.12 + 0.2 * i) * curl
            dirv = (d * (1 - bend) + palm * bend + Vector((0, y * 1.2 * splay, 0))).normalized()
            p = p + dirv * ln
            pts.append(p)
        rad = [(0.0065, 0.0065), (0.0058, 0.0058), (0.0052, 0.0052), (0.0044, 0.0044), (0.003, 0.003)]
        F.sweep(mb, pts, rad, 5, [BONE, BONE_L, BONE, BONE, BONE_D])
    base = wrist + d * 0.015 + Vector((0, -0.028, 0))
    pts = [base, base + d * 0.03 + Vector((0, -0.025, 0)), base + d * 0.055 + Vector((0, -0.04, 0)) + palm * 0.012 * curl,
           base + d * 0.07 + Vector((0, -0.045, 0)) + palm * 0.025 * curl]
    F.sweep(mb, pts, [(0.0085, 0.0085), (0.0072, 0.0072), (0.006, 0.006), (0.0035, 0.0035)], 5, [BONE, BONE_L, BONE, BONE_D])


def leg(mb, s, thick=1.0):
    side = "Left" if s > 0 else "Right"
    hip = Vector((s * h.LEG_XH, 0.0, h.LEG_TOP))
    knee = Vector((s * h.leg_x(0.5), 0.0, 0.5))
    ankle = Vector((s * h.LEG_XA, h.FOOT_DY, h.LEG_ANKLE))
    rigid(mb, f"{side}UpperLeg")
    F.sweep(mb, [hip + Vector((-s * 0.03, 0.0, 0.012)), hip + Vector((-s * 0.012, 0.0, 0.0)), hip + Vector((s * 0.022, 0.0, -0.035))],
            [(0.014, 0.014), (0.017, 0.017), (0.02, 0.02)], 6, BONE_L)
    knob(mb, hip + Vector((-s * 0.028, 0.0, 0.01)), 0.033 * thick, BONE_L)
    knob(mb, hip + Vector((s * 0.04, 0.015, -0.03)), 0.036 * thick, BONE_L)
    shaft(mb, hip + Vector((s * 0.015, 0.0, -0.03)), knee, 0.027 * thick, 1.45, bow=(0, -0.018, 0), n=8)
    for dx in (-0.017, 0.017):
        knob(mb, knee + Vector((dx * 1.2, 0.006, 0.012)), 0.032 * thick, BONE_L)
    rigid(mb, f"{side}LowerLeg")
    knob(mb, knee + Vector((0, -0.04, -0.02)), 0.027 * thick, BONE_L, 0.8)
    shaft(mb, knee + Vector((0, 0.0, -0.01)), ankle, 0.021 * thick, 1.5, bow=(0, -0.012, 0))
    shaft(mb, knee + Vector((s * 0.034, 0.02, -0.02)), ankle + Vector((s * 0.036, 0.02, 0.01)), 0.0105 * thick, 1.5, bow=(0, 0.004, 0))
    knob(mb, ankle + Vector((0, 0.0, 0.0)), 0.03 * thick, BONE_L)


def foot(mb, s, toes=True):
    side = "Left" if s > 0 else "Right"
    x = s * h.LEG_XA
    y0 = h.FOOT_DY
    rigid(mb, f"{side}Foot")
    F.ell(mb, (x, y0 + 0.062, 0.05), (0.03, 0.05, 0.034), 9, 4, BONE)
    F.ell(mb, (x, y0 - 0.035, 0.055), (0.036, 0.055, 0.03), 9, 4, BONE_L)
    for k, dx in enumerate((-0.028, -0.014, 0.0, 0.014, 0.028)):
        F.sweep(mb, [(x + s * dx * 0.7, y0 - 0.05, 0.05 - abs(dx) * 0.2), (x + s * dx * 1.3, y0 - 0.11, 0.04),
                     (x + s * dx * 1.9, y0 - 0.16, 0.03)],
                [(0.008, 0.007), (0.0065, 0.006), (0.0075, 0.007)], 5, [BONE, BONE_L, BONE])
    if toes:
        rigid(mb, f"{side}Toes")
        for k, dx in enumerate((-0.028, -0.014, 0.0, 0.014, 0.028)):
            ln = 0.1 if k != 2 else 0.11
            x1 = x + s * dx * 2.0
            F.sweep(mb, [(x1, y0 - 0.165, 0.03), (x1 + s * dx * 0.2, y0 - 0.165 - ln * 0.5, 0.026),
                         (x1 + s * dx * 0.4, y0 - 0.165 - ln, 0.021)],
                    [(0.0065, 0.006), (0.0058, 0.0055), (0.0038, 0.0038)], 5, [BONE, BONE_L, BONE_D])


def full(mb, ribs=8, thin=1.0, jaw=True, glow="glow_amber", thick=1.0):
    skull(mb, jaw=jaw, glow=glow)
    spine(mb)
    ribcage(mb, ribs)
    pelvis(mb)
    for _, s in SIDES:
        arm(mb, s, thin)
        hand(mb, s)
        leg(mb, s, thick)
        foot(mb, s)
