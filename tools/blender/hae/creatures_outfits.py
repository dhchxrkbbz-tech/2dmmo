"""Recipes for hae/creatures_living.build: bandit, goblins, cultist and the merchant / blacksmith / mage NPCs."""
import math

import numpy as np

from hae import creatures_living as cl
from hae import hero_body as hb
from hae import humanoid as h
from hae.creatures_living import chain_w, w_arm, w_bone, w_leg, w_skirt, w_torso

HAND = "RightHand"
HEAD_CHAIN = [(1.45, "UpperChest"), (1.58, "Neck"), (1.68, "Head")]
w_head = lambda p: chain_w(p[2], HEAD_CHAIN)


def zshell(ctx, z0, z1, off, color, wfn=w_torso, field=None, rows=6, n=22, rmax=0.24, cy=0.008):
    return ctx.shell(field or ctx.F, (0, cy, z0), (0, cy, z1), 0.0, 1.0, off, color, wfn, rows=rows, n=n, rmax=rmax)


def arm_shell(ctx, side, s, t0, t1, off, color, rows=4, n=14):
    sh, _, wr, _ = h._arm_pts(s)
    return ctx.shell(ctx.F, sh, wr, t0, t1, off, color, w_arm(side, s), rows=rows, n=n, rmax=0.12)


def leg_shell(ctx, side, s, lower, t0, t1, off, color, rows=4, n=14):
    hip, knee, ankle = hb.leg_pts(s)
    a, b = (knee, ankle) if lower else (hip, knee)
    return ctx.shell(ctx.F, a, b, t0, t1, off, color, w_leg(side, s), rows=rows, n=n, rmax=0.14)


def hood(ctx, col, trim=None, off=0.02, back=0.035):
    cy = 0.012
    ctx.shell(ctx.F, (0, 0.008, 1.45), (0, 0.008, 1.60), 0.0, 1.0, lambda t, q: 0.02 + 0.05 * (1 - t), col, w_head,
              rows=4, n=22, rmax=0.26)
    ctx.shell(ctx.HF, (0, cy, 1.57), (0, cy, 1.83), 0.0, 1.0,
              lambda t, q: off + back * max(0.0, -math.sin(q)) * (1 - 0.4 * t) + 0.01 * t,
              lambda t, q: (trim or col) if t < 0.05 else col, w_head, rows=7, n=24, rmax=0.2)
    ctx.blob((0, cy, 1.835), (0.06, 0.075, 0.032), col, "Head")
    ctx.blob((0, 0.1, 1.56), (0.13, 0.08, 0.09), col, "UpperChest")
    cl.drop_front_faces(ctx.mb, lambda p: p.y < -0.025 and 1.605 < p.z < 1.82 and abs(p.x) < 0.082)


def band(ctx, z0, z1, off, col, wfn=w_head):
    ctx.shell(ctx.HF, (0, 0.012, z0), (0, 0.012, z1), 0.0, 1.0, off, col, wfn, rows=3, n=24, rmax=0.2)


def pauldron(ctx, side, s, col, trim=None, size=1.0):
    bone = f"{side}UpperArm"
    ctx.blob((s * 0.235, 0.0, 1.505), (0.095 * size, 0.085 * size, 0.05 * size), col, bone, 12, 6)
    if trim:
        ctx.blob((s * 0.25, 0.0, 1.47), (0.1 * size, 0.09 * size, 0.018), trim, bone, 12, 3)


def studs(ctx, pts, col, bone, r=0.012):
    for p in pts:
        ctx.blob(p, (r, r, r), col, bone, 6, 3)


def spikes(ctx, pts, dirs, col, bone, r=0.016, ln=0.07):
    for p, d in zip(pts, dirs):
        d = np.asarray(d, float) / np.linalg.norm(d)
        ctx.cone(p, np.asarray(p) + d * ln, r, col, bone)


def belt_extras(ctx, pouch="#4A3624", col_buckle="#8A8F99"):
    ctx.box((0.21, -0.04, 0.99), (0.07, 0.09, 0.11), pouch, "Hips")
    ctx.box((0.21, -0.04, 1.045), (0.075, 0.095, 0.03), pouch, "Hips")


def dagger(ctx, blade="#B9BEC6", curved=False, length=0.34, hilt="#3A2A1C"):
    gx, gz = cl.grip()
    ctx.rod((gx, 0, gz - 0.07), (gx, 0, gz + 0.07), 0.021, 0.023, hilt, HAND)
    ctx.box((gx, 0, gz + 0.085), (0.02, 0.1, 0.024), "#6B6F76", HAND)
    ctx.mb.tube((gx, 0, gz + 0.095), (gx, 0, gz + 0.095 + length), [(0, 0.012, 0.042), (0.5, 0.009, 0.036), (1, 0, 0)],
                6, [(0, HAND)], blade)
    return gx, gz


def club(ctx, big=False):
    gx, gz = cl.grip()
    k = 1.3 if big else 1.0
    wood, iron = "#5A4028", "#6B6F76"
    ctx.mb.tube((gx, 0, gz - 0.2), (gx, 0, gz + 0.62 * k),
                [(0, 0.024, 0.024), (0.45, 0.03, 0.03), (0.8, 0.062 * k, 0.062 * k), (1, 0.07 * k, 0.07 * k)], 10,
                [(0, HAND)], [(0.5, "#3A2A1C"), (1, wood)])
    top = gz + 0.62 * k
    for i in range(7):
        a = i * 0.9
        z = top - 0.12 * k + 0.045 * (i % 3)
        p = (gx + 0.065 * k * math.cos(a), 0.065 * k * math.sin(a), z)
        ctx.cone(p, (gx + 0.13 * k * math.cos(a), 0.13 * k * math.sin(a), z + 0.012), 0.014 * k, iron, HAND)
    return gx, gz


def spear(ctx, ln=1.0):
    gx, gz = cl.grip()
    ctx.rod((gx, 0, gz - 0.55), (gx, 0, gz + ln), 0.019, 0.017, "#6B4A2A", HAND)
    ctx.mb.tube((gx, 0, gz + ln - 0.02), (gx, 0, gz + ln + 0.3), [(0, 0.012, 0.05), (0.35, 0.011, 0.07), (1, 0, 0)], 6,
                [(0, HAND)], "#A8ADB5")
    ctx.rod((gx, 0, gz + ln - 0.08), (gx, 0, gz + ln + 0.0), 0.03, 0.03, "#8A3A2A", HAND)


def sword(ctx, blade="#9AA0A6", length=0.5):
    gx, gz = cl.grip()
    ctx.rod((gx, 0, gz - 0.08), (gx, 0, gz + 0.08), 0.021, 0.022, "#2E2118", HAND)
    ctx.box((gx, 0, gz + 0.09), (0.03, 0.3, 0.035), "#4B4F5C", HAND)
    ctx.mb.tube((gx, 0, gz + 0.1), (gx, 0, gz + 0.1 + length), [(0, 0.014, 0.075), (0.15, 0.015, 0.082), (0.85, 0.012, 0.07), (1, 0, 0)],
                4, [(0, HAND)], blade)


def hammer(ctx):
    gx, gz = cl.grip()
    ctx.rod((gx, 0, gz - 0.14), (gx, 0, gz + 0.55), 0.024, 0.028, "#5A4028", HAND)
    ctx.box((gx, 0, gz + 0.6), (0.15, 0.13, 0.12), "#5A5F68", HAND)
    ctx.box((gx, -0.085, gz + 0.6), (0.1, 0.04, 0.09), "#7A7F88", HAND)


def staff_druid(ctx):
    gx, gz = cl.grip()
    wood, leaf = "#6B4A2A", "#6FB04A"
    ctx.mb.tube((gx, 0, gz - 0.7), (gx, 0, gz + 0.95), [(0, 0.022, 0.022), (0.4, 0.019, 0.02), (0.8, 0.026, 0.024), (1, 0.034, 0.034)], 8,
                [(0, HAND)], wood)
    top = gz + 0.95
    for k in range(5):
        a = k * 1.256
        ctx.mb.tube((gx, 0, top), (gx + 0.085 * math.cos(a), 0.085 * math.sin(a), top + 0.24),
                    [(0, 0.017, 0.017), (1, 0.006, 0.006)], 6, [(0, HAND)], wood)
    ctx.blob((gx, 0, top + 0.1), (0.046, 0.046, 0.065), "#8FF0D0", HAND, 8, 5)
    for k in range(3):
        a = k * 2.1
        ctx.blob((gx + 0.06 * math.cos(a), 0.06 * math.sin(a), top - 0.05 - 0.04 * k), (0.03, 0.012, 0.05), leaf, HAND, 6, 3)


def robe(ctx, col, col2, trim, sash, hem=0.08, flare=0.2, sleeves=True):
    zshell(ctx, 0.96, 1.42, 0.014, lambda t, q: col2 if t > 0.75 else col)
    n = 22
    waist = ctx.radii(ctx.F, (0, 0.01, 0.9), (0, 0.01, 1.0), [0.9], np.arange(n) * 2 * math.pi / n, 0.3)[4][0]
    rings = []
    zs = np.linspace(1.0, hem, 9)
    x, y = np.array([-1.0, 0, 0]), np.array([0, -1.0, 0])
    for z in zs:
        u = (1.0 - z) / (1.0 - hem)
        pts = []
        for k in range(n):
            q = k * 2 * math.pi / n
            r = waist[k] + 0.03 + flare * u ** 1.2 + 0.012 * math.sin(q * 5 + u * 3) * u
            pos = np.array([0.0, 0.01, z]) + r * (math.cos(q) * x + math.sin(q) * y)
            colr = trim if u > 0.93 else col
            pts.append(cl._vert(ctx.mb, pos, w_skirt(pos), colr))
        rings.append(pts)
    for r0, r1 in zip(rings, rings[1:]):
        ctx.mb._bridge(r0, r1, n)
    if sleeves:
        for side, s in (("Left", 1), ("Right", -1)):
            arm_shell(ctx, side, s, 0.05, 0.92, lambda t, q: 0.014 + 0.07 * max(0.0, (t - 0.55) / 0.4) ** 1.6,
                      lambda t, q: trim if t > 0.9 else col, rows=7, n=14)
    zshell(ctx, 0.99, 1.075, 0.03, sash, rows=2, n=24)
    ctx.slab((0.0, -0.215, 1.07), (0.03, -0.22, 0.7), 0.03, 0.026, 0.012, sash, w_skirt, rows=3, sway=0.01)


def leather_harness(ctx, col="#4A3A2A", strap="#6B4F32"):
    zshell(ctx, 1.07, 1.38, 0.012, lambda t, q: col)
    for sgn in (1, -1):
        path = []
        for t in np.linspace(0, 1, 9):
            ang = math.radians(sgn * (-35 + 150 * t) + 270)
            path.append(((0, 0.008, 1.40 - 0.32 * t), (math.cos(ang), math.sin(ang), 0.0)))
        ctx.ribbon(path, 0.022, 0.014, strap, w_torso)


def torso_plate(ctx, col, rim, z0=1.07, z1=1.38):
    zshell(ctx, z0, z1, 0.02, lambda t, q: rim if t < 0.1 or t > 0.9 else col, rows=7)


# ---------------------------------------------------------------------------------------------------- bandit
def bandit(ctx):
    lea, dk = "#4A3A2A", "#2E2118"
    leather_harness(ctx, lea, "#6B4F32")
    hood(ctx, "#2F2A25", trim="#1E1A17", off=0.022, back=0.04)
    band(ctx, 1.612, 1.69, 0.008, "#2C2A30")
    pauldron(ctx, "Left", 1, "#5A4630", "#2E2118", 1.05)
    for side, s in (("Left", 1), ("Right", -1)):
        arm_shell(ctx, side, s, 0.62, 0.9, 0.012, "#3A2A1C")
        leg_shell(ctx, side, s, True, 0.1, 0.5, 0.012, "#3A2A1C")
    belt_extras(ctx)
    ctx.cone((-0.22, -0.03, 0.9), (-0.25, -0.03, 0.62), 0.022, "#3A2A1C", "Hips")
    ctx.rod((-0.23, -0.03, 0.98), (-0.23, -0.03, 0.86), 0.013, 0.014, "#6B6F76", "Hips")
    for i in range(3):
        ctx.rod((0.05 - 0.07 * i, -0.2, 1.28 - 0.07 * i), (0.05 - 0.07 * i, -0.2, 1.36 - 0.07 * i), 0.008, 0.008, "#B9BEC6", "Chest")
    dagger(ctx, curved=True)


# ---------------------------------------------------------------------------------------------------- goblins
def goblin_rags(ctx, col, col2, n=7, ln=0.3):
    zshell(ctx, 0.99, 1.07, 0.03, "#4A3A28", rows=2, n=24)
    for i in range(n):
        a = math.radians(-100 + 200 * i / (n - 1) + 90)
        top = (0.21 * math.cos(a - math.pi / 2), 0.17 * math.sin(a - math.pi / 2) + 0.01, 1.02)
        L = ln * (0.7 + 0.3 * ((i * 5) % 3) / 2)
        ctx.slab(top, (top[0] * 1.15, top[1] * 1.2, 1.02 - L), 0.032, 0.022, 0.006, col if i % 2 else col2, w_skirt, rows=3, sway=0.012)


def scrapper(ctx):
    goblin_rags(ctx, "#6B5A3E", "#5A4A30")
    band(ctx, 1.755, 1.795, 0.008, "#8A3A2A")
    ctx.cone((0.07, 0.1, 1.79), (0.1, 0.17, 1.92), 0.014, "#C9B98A", "Head", r_tip=0.002)
    for s in (1, -1):
        arm_shell(ctx, "Left" if s > 0 else "Right", s, 0.7, 0.88, 0.01, "#5A4A30")
    leg_shell(ctx, "Left", 1, True, 0.2, 0.3, 0.012, "#6B5A3E")
    ctx.rod((-0.2, -0.04, 1.045), (-0.27, -0.04, 0.78), 0.012, 0.012, "#6B5A3E", "Hips")
    dagger(ctx, blade="#8A8F94", length=0.28, hilt="#5A4028")


def raider(ctx):
    leather_harness(ctx, "#5A4630", "#3A2A1C")
    goblin_rags(ctx, "#4A5A3A", "#3A4A2E", n=5, ln=0.26)
    pauldron(ctx, "Right", -1, "#5A4630", "#3A2A1C", 1.0)
    spikes(ctx, [(-0.26, 0.0, 1.54), (-0.22, 0.04, 1.545)], [(-0.5, 0, 1), (-0.3, 0.3, 1)], "#B9BEC6", "RightUpperArm", 0.012, 0.06)
    ctx.shell(ctx.HF, (0, 0.012, 1.72), (0, 0.012, 1.83), 0.0, 1.0, 0.016, "#5A4630", w_head, rows=5, n=22, rmax=0.2)
    ctx.blob((0, 0.012, 1.835), (0.08, 0.09, 0.045), "#5A4630", "Head")
    ctx.cone((0, 0.012, 1.86), (0.0, 0.012, 1.96), 0.014, "#B9BEC6", "Head")
    sh, el, wr, _ = h._arm_pts(1)
    mid = tuple((a + b) / 2 for a, b in zip(el, wr))
    ctx.blob((mid[0] + 0.07, 0.0, mid[2]), (0.045, 0.17, 0.17), "#6B4A2A", "LeftLowerArm", 14, 6)
    ctx.blob((mid[0] + 0.1, 0.0, mid[2]), (0.02, 0.05, 0.05), "#9AA0A6", "LeftLowerArm", 8, 4)
    spear(ctx, 1.0)


def brute(ctx):
    hide, fur = "#5A4430", "#7A6A55"
    zshell(ctx, 1.05, 1.40, 0.03, lambda t, q: "#3A2A1C" if t < 0.12 else hide, rows=5, n=18)
    for z, x in ([(1.1, 0.0), (1.2, 0.09), (1.2, -0.09), (1.3, 0.0), (1.3, 0.14), (1.3, -0.14)]):
        studs(ctx, [(x, -0.19 - 0.0, z)], "#B9BEC6", "Chest", 0.016)
    for side, s in (("Left", 1), ("Right", -1)):
        ctx.blob((s * 0.25, 0.0, 1.52), (0.14, 0.13, 0.085), fur, f"{side}UpperArm", 12, 6)
        ctx.blob((s * 0.30, 0.0, 1.5), (0.14, 0.13, 0.05), "#8A7A65", f"{side}UpperArm", 12, 4)
        arm_shell(ctx, side, s, 0.6, 0.92, 0.016, "#3A2A1C")
        spikes(ctx, [(s * 0.3, 0.0, 1.6), (s * 0.34, 0.06, 1.57)], [(s * 0.3, 0, 1), (s * 0.5, 0.4, 0.8)], "#D8CDB0", f"{side}UpperArm", 0.025, 0.12)
    ctx.shell(ctx.F, (0, 0.008, 1.45), (0, 0.008, 1.6), 0.0, 1.0, lambda t, q: 0.03 + 0.06 * (1 - t), fur, w_head, rows=4, n=22, rmax=0.26)
    goblin_rags(ctx, "#5A4430", "#3A2A1C", n=4, ln=0.32)
    ctx.shell(ctx.HF, (0, 0.012, 1.74), (0, 0.012, 1.84), 0.0, 1.0, 0.014, "#6B6F76", w_head, rows=4, n=22, rmax=0.2)
    ctx.blob((0, 0.012, 1.845), (0.065, 0.075, 0.034), "#6B6F76", "Head")
    for s in (1, -1):
        ctx.mb.tube((s * 0.07, 0.0, 1.84), (s * 0.17, -0.02, 1.98), [(0, 0.032, 0.032), (0.6, 0.02, 0.02), (1, 0, 0)], 8, [(0, "Head")], "#D8CDB0")
    club(ctx, big=True)


# ---------------------------------------------------------------------------------------------------- cultist
def cultist(ctx):
    robe(ctx, "#47355F", "#5E4580", "#9560C8", "#15101C", hem=0.06, flare=0.14)
    hood(ctx, "#47355F", trim="#9560C8", off=0.03, back=0.05)
    zshell(ctx, 1.15, 1.42, 0.03, lambda t, q: "#1E1628", rows=4, n=22)
    ctx.blob((0, -0.19, 1.27), (0.05, 0.012, 0.05), "#B070FF", "Chest", 10, 5)
    ctx.mb.tube((0, -0.19, 1.27), (0, -0.2, 1.27), [(0, 0.08, 0.08), (1, 0.08, 0.08)], 18, [(0, "Chest")], "#15101C")
    dagger(ctx, blade="#C8B8E8", curved=True, length=0.3, hilt="#1E1628")
    gx, gz = cl.grip()
    ctx.blob((gx, -0.05, gz + 0.05), (0.03, 0.03, 0.03), "#B070FF", HAND, 8, 4)


# ---------------------------------------------------------------------------------------------------- NPCs
def beard(ctx, col, length=0.0, mustache=True):
    ctx.shell(ctx.HF, (0, 0.012, 1.585), (0, 0.012, 1.655), 0.0, 1.0,
              lambda t, q: 0.012 + 0.02 * max(0.0, math.sin(q)) * (1 - t), col, w_head, rows=4, n=24, rmax=0.2)
    if mustache:
        ctx.blob((0, -0.112, 1.655), (0.045, 0.02, 0.014), col, "Head", 10, 4)
    if length:
        ctx.mb.tube((0, -0.085, 1.61), (0, -0.115, 1.61 - length), [(0, 0.075, 0.05), (0.5, 0.07, 0.05), (1, 0.01, 0.01)], 12,
                    [(0, "Head"), (0.5, "Neck"), (1, "UpperChest")], col)


def w_apron(p):
    return w_torso(p) if p[2] > 0.93 else w_skirt(p)


def merchant(ctx):
    zshell(ctx, 1.07, 1.40, 0.016, lambda t, q: "#7A2F2A", rows=5)
    ctx.drape(1.06, 0.56, 62, 0.022, "#C9B98A", w_apron, folds=5, amp=0.011, rows=9, cols=11, flare=0.07, sag=0.01)
    ctx.box((0.22, -0.05, 0.96), (0.08, 0.1, 0.12), "#7A5530", "Hips")
    ctx.blob((0.22, -0.1, 1.03), (0.034, 0.03, 0.03), "#C9A24A", "Hips")
    ctx.blob((-0.22, -0.06, 0.95), (0.05, 0.05, 0.07), "#7A5530", "Hips")
    ctx.blob((0.0, 0.2, 1.3), (0.21, 0.12, 0.24), "#6B4A2A", "UpperChest", 14, 7)
    ctx.blob((0.0, 0.27, 1.5), (0.2, 0.1, 0.06), "#A58A5A", "UpperChest", 12, 4)
    ctx.blob((0.1, 0.3, 1.15), (0.07, 0.06, 0.08), "#8A8F99", "UpperChest", 8, 4)
    # soft hat
    ctx.shell(ctx.HF, (0, 0.012, 1.745), (0, 0.012, 1.83), 0.0, 1.0, 0.016, "#5A3A28", w_head, rows=4, n=24, rmax=0.2)
    ctx.blob((0, 0.012, 1.84), (0.075, 0.09, 0.05), "#5A3A28", "Head", 12, 5)
    ctx.mb.tube((0, 0.0, 1.775), (0, 0.0, 1.79), [(0, 0.2, 0.2), (1, 0.19, 0.19)], 24, [(0, "Head")], "#4A2E20")
    ctx.rod((0.07, 0.04, 1.85), (0.16, 0.12, 1.95), 0.005, 0.003, "#E8E0C8", "Head")
    ctx.blob((0.12, 0.08, 1.9), (0.016, 0.03, 0.07), "#D84A3A", "Head", 6, 4)
    beard(ctx, "#6B4A30", 0.04)


def blacksmith(ctx):
    lea = "#5A3720"
    ctx.drape(1.37, 0.46, 52, 0.018, lea, w_apron, folds=4, amp=0.01, rows=12, cols=11, flare=0.06, sag=0.012, taper=0.12)
    for s in (1, -1):
        ctx.rod((s * 0.1, -0.17, 1.42), (s * 0.12, 0.12, 1.5), 0.012, 0.012, "#33241A", "UpperChest")
    for side, s in (("Left", 1), ("Right", -1)):
        arm_shell(ctx, side, s, 0.55, 0.93, 0.014, "#3A2A1C", rows=5)
    ctx.box((0.2, -0.05, 0.97), (0.05, 0.05, 0.2), "#6B6F76", "Hips")
    ctx.box((0.2, -0.05, 0.84), (0.04, 0.04, 0.09), "#6B6F76", "Hips", 0.012)
    ctx.shell(ctx.HF, (0, 0.012, 1.74), (0, 0.012, 1.8), 0.0, 1.0, 0.01, "#2A2018", w_head, rows=3, n=24, rmax=0.2)
    beard(ctx, "#3A2616", 0.18)
    ctx.cone((0, -0.1, 1.77), (0, -0.115, 1.775), 0.001, "#2A2018", "Head")
    hammer(ctx)


def mage(ctx):
    robe(ctx, "#2E5A3A", "#3F7A4A", "#8A6A3A", "#6B4A2A", hem=0.06, flare=0.16)
    leaf = ("#4F9A4A", "#6FB04A", "#3B7A3E")
    for i in range(10):
        a = math.radians(i * 36)
        p = (0.24 * math.cos(a), 0.2 * math.sin(a) + 0.01, 1.5)
        side = "Left" if p[0] > 0 else "Right"
        ctx.blob(p, (0.05, 0.03, 0.09), leaf[i % 3], "UpperChest", 6, 3)
    for k in range(9):
        a = math.radians(k * 40)
        ctx.blob((0.082 * math.cos(a), 0.012 + 0.092 * math.sin(a), 1.8), (0.014, 0.02, 0.03), leaf[k % 3], "Head", 6, 3)
    ctx.shell(ctx.HF, (0, 0.012, 1.775), (0, 0.012, 1.795), 0.0, 1.0, 0.007, "#8A6A3A", w_head, rows=2, n=24, rmax=0.2)
    ctx.blob((0, -0.1, 1.79), (0.014, 0.012, 0.018), "#8FF0D0", "Head", 8, 4)
    staff_druid(ctx)


GOBLIN_MOUTH = [dict(kind="line", a=(-0.05, -0.108, 1.6425), b=(0.05, -0.108, 1.6425), w=0.0035, color="#2A1410", k=0.9)]


def _spec(i, **kw):
    kw["id"] = i
    return kw


SPECS = {
    "mob_bandit_cutthroat": _spec(
        "mob_bandit_cutthroat", skin="#B98458", outfit=bandit,
        cols=dict(tunic="#4B4A40", cuff="#3A2A1C", pants="#3A3630", belt="#2E2118", boot="#2E2118", boot_top="#3A2A1E"),
        head=dict(nose=dict(len=0.004, w=0.002, drop=0.0), brow=0.8, jaw=0.8, cheek=-0.5),
        marks=[dict(kind="line", a=(0.04, -0.1, 1.76), b=(0.02, -0.098, 1.66), w=0.0035, color="#C9A08A", k=0.8)],
        warp=dict(torso_x=1.03, arm_r=0.95), body_faces=1400, head_tris=2300),
    "mob_goblin_scrapper": _spec(
        "mob_goblin_scrapper", skin="#7F9A4C", outfit=scrapper, lip="#5A3A30", iris="#E8D040", eye_vertex="#E8D040",
        cols=dict(tunic="#6B5A3E", cuff="#4A3A28", pants="#5A4A32", belt="#4A3A28", boot="#4A3A28", boot_top="#5A4A32", pouch="#4A3A28"),
        boot_cols=dict(strap="#5A4A32", cap="#4A3A28", brass="#6E6A60"),
        head=dict(ears=dict(len=0.23, w=0.05, rise=6, back=0.12), nose=dict(len=0.06, w=0.004, drop=0.022), brow=1.6, jaw=0.2,
                  chin=0.8, cheek=-0.8, tusks=0.022, mouth=1.8),
        skin_vary=dict(olive="#8A8A3C", dark="#3E5A2E", warts=0.02, wart="#4E5A2A", hand_dark=0.35, ear_dark=0.35),
        marks=GOBLIN_MOUTH + [dict(kind="dot", at=(0.03, -0.1, 1.70), w=0.005, color="#4E5A2A", k=0.8)],
        warp=dict(head=1.35, hunch=0.2, hump=0.06, sink=0.07, belly=0.06, torso_x=0.88, arm_r=0.78, leg_r=0.82, arm_len=1.16,
                  hand_s=1.4, foot_s=1.3, bow=0.025, leg_short=0.09, head_shift=(0, -0.05, -0.02)),
        height=1.35, body_faces=1400, head_tris=2300),
    "mob_goblin_raider": _spec(
        "mob_goblin_raider", skin="#6E8C4E", outfit=raider, lip="#5A3A30", iris="#E0A030", eye_vertex="#E0A030",
        cols=dict(tunic="#4A5A3A", cuff="#3A2A1C", pants="#3A4A2E", belt="#3A2A1C", boot="#3A2A1C", boot_top="#4A3A28", pouch="#3A2A1C"),
        boot_cols=dict(strap="#4A3A28", cap="#3A2A1C", brass="#6E6A60"),
        head=dict(ears=dict(len=0.22, w=0.05, rise=4, back=0.14), nose=dict(len=0.05, w=0.006, drop=0.018), brow=1.8, jaw=0.6,
                  chin=0.4, cheek=-0.6, tusks=0.022, mouth=1.7),
        skin_vary=dict(olive="#7C7A3A", dark="#34502A", warts=0.018, wart="#46522A", hand_dark=0.35, ear_dark=0.3),
        marks=GOBLIN_MOUTH + [dict(kind="line", a=(-0.04, -0.1, 1.74), b=(-0.02, -0.098, 1.66), w=0.003, color="#4A5A38", k=0.8)],
        warp=dict(head=1.33, hunch=0.18, hump=0.05, sink=0.06, belly=0.04, torso_x=0.95, arm_r=0.9, leg_r=0.88, arm_len=1.14,
                  hand_s=1.35, foot_s=1.3, bow=0.022, leg_short=0.09, head_shift=(0, -0.05, -0.02)),
        height=1.35, body_faces=1400, head_tris=2300),
    "mob_goblin_brute": _spec(
        "mob_goblin_brute", skin="#6A7A52", outfit=brute, lip="#5A3A30", iris="#D04A30", eye_vertex="#D04A30",
        cols=dict(tunic="#5A4430", cuff="#3A2A1C", pants="#3A2A1C", belt="#2E2118", boot="#2E2118", boot_top="#3A2A1C", pouch="#3A2A1C"),
        boot_cols=dict(strap="#3A2A1C", cap="#2E2118", brass="#6E6A60"),
        head=dict(ears=dict(len=0.2, w=0.055, rise=2, back=0.18), nose=dict(len=0.04, w=0.01, drop=0.012), brow=2.0, jaw=1.4,
                  chin=1.0, cheek=-0.3, tusks=0.034, mouth=1.8),
        skin_vary=dict(olive="#78763A", dark="#38502C", warts=0.03, wart="#4A5228", hand_dark=0.4, ear_dark=0.35),
        marks=GOBLIN_MOUTH + [dict(kind="line", a=(0.05, -0.098, 1.76), b=(0.01, -0.1, 1.69), w=0.004, color="#C9A08A", k=0.7)],
        warp=dict(head=1.25, hunch=0.16, hump=0.08, sink=0.08, belly=0.1, torso_x=1.12, torso_y=1.12, arm_r=1.12, leg_r=1.0,
                  arm_len=1.14, hand_s=1.4, foot_s=1.3, bow=0.03, leg_short=0.08, head_shift=(0, -0.05, -0.02)),
        height=1.35, body_faces=1400, head_tris=2300),
    "mob_cultist_acolyte": _spec(
        "mob_cultist_acolyte", skin="#9C8C84", outfit=cultist, lip="#7A5A5A", iris="#8A5CC8", eye_vertex="#8A5CC8",
        cols=dict(tunic="#47355F", cuff="#9560C8", pants="#2E2342", belt="#15101C", boot="#1E1628", boot_top="#2E2342", pouch="#15101C"),
        boot_cols=dict(strap="#47355F", cap="#1E1628", brass="#9560C8"),
        head=dict(cheek=-1.8, brow=1.0, chin=0.6, jaw=-0.3, nose=dict(len=0.014, w=-0.003, drop=0.004)),
        marks=[dict(kind="dot", at=(s * 0.0315, -0.1, 1.7225), w=0.03, color="#2E2438", k=0.75) for s in (1, -1)]
        + [dict(kind="dot", at=(s * 0.055, -0.085, 1.672), w=0.032, color="#4A3A48", k=0.55) for s in (1, -1)]
        + [dict(kind="line", a=(-0.02, -0.108, 1.6425), b=(0.02, -0.108, 1.6425), w=0.003, color="#3A2024", k=0.7)],
        warp=dict(torso_x=0.94, arm_r=0.92), body_faces=1400, head_tris=2300),
    "npc_merchant": _spec(
        "npc_merchant", skin="#C98E64", outfit=merchant, hair_color="#5A3820",
        cols=dict(tunic="#B8A275", cuff="#8A6A3A", pants="#5B4630", belt="#5A3A22", boot="#5A3A22", boot_top="#6B4A2A", pouch="#7A5530"),
        head=dict(nose=dict(len=0.012, w=0.012, drop=0.004), cheek=1.2, chin=-0.2, jaw=0.4),
        warp=dict(belly=0.1, torso_x=1.08, torso_y=1.08), body_faces=1400, head_tris=2300),
    "npc_blacksmith": _spec(
        "npc_blacksmith", skin="#B27850", outfit=blacksmith, hair_color="#3A2616",
        cols=dict(tunic="#7A6A58", cuff="#3A2A1C", pants="#3E342C", belt="#33241A", boot="#3A2A1C", boot_top="#4A3626", pouch="#33241A"),
        head=dict(brow=1.2, jaw=1.2, chin=0.8, nose=dict(len=0.008, w=0.006, drop=0.0)),
        marks=[dict(kind="dot", at=(0.025, -0.1, 1.74), w=0.012, color="#3A3028", k=0.5), dict(kind="dot", at=(-0.04, -0.09, 1.7), w=0.01, color="#3A3028", k=0.4)],
        warp=dict(torso_x=1.1, torso_y=1.08, arm_r=1.14, belly=0.03), body_faces=1400, head_tris=2300),
    "npc_mage": _spec(
        "npc_mage", skin="#E6C4A0", outfit=mage, hair=True, hair_color="#C9CBD8", iris="#4FB08A", eye_vertex="#4FB08A",
        cols=dict(tunic="#2E5A3A", cuff="#8A6A3A", pants="#2A4A30", belt="#6B4A2A", boot="#3A2A1C", boot_top="#4A3626", pouch="#6B4A2A"),
        head=dict(ears=dict(len=0.11, w=0.016, rise=38, back=0.22, thick=0.003), brow=-0.3, cheek=-0.4, chin=0.2),
        warp=dict(torso_x=0.93, arm_r=0.94), body_faces=1400, head_tris=2300, hair_tris=800),
}
