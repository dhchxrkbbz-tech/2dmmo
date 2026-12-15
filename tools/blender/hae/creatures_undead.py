"""Undead creatures on the hero rig (C-054): skeleton warrior, grave knight, whisper lich boss.

Bones are rigid explicit-weight pieces (hae/undead_bones.py); cloth, plate and robes are fitted to the hero body with
the armor kit (hae/armor_kit.py) and skinned by weight transfer. One skinned mesh, one material, the seven standard
clips (hae/humanoid.py animate); the client applies the mobs.json scale. Dev: HAE_UNDEAD_TEX=256 for a quick bake.
"""
import math
import os

import bpy
from mathutils import Vector

from hae import armor_fit as F
from hae import armor_kit as K
from hae import armor_sets as S
from hae import common as c
from hae import humanoid as h
from hae import undead_bones as B

RUST, RUST_D = "#8C5530", "#5A341F"
PL, PL_D, PL_L = "#6A6C68", "#3F4143", "#8A8C86"
RAG, RAG_D, RAG_L = "#5A4C38", "#3A3024", "#76664A"
LEA, LEA_D = "#4A3322", "#2B1D14"
CLOTH, CLOTH_D = "#2C2536", "#1A1622"
TARN = "#8C7A4C"
IRON_B, IRON_BD = "#33303A", "#211F27"
VIOLET, CYAN, AMBER = "glow_violet", "glow_cyan", "glow_amber"


def hand_c(s):
    w, t = h.hand_p(s)
    return tuple((p + q) / 2 for p, q in zip(w, t))


def bone_w(mb, bone):
    B.rigid(mb, bone)


def cape_weights(mb):
    """Hanging cape: follows the chest at the top, the spine / hips lower down (no cloak rig on mobs)."""
    def w(co):
        if co.z > 1.36:
            return {"UpperChest": 1.0}
        if co.z > 1.1:
            k = (1.36 - co.z) / 0.26
            return {"UpperChest": 1 - k, "Spine": k}
        k = min(1.0, (1.1 - co.z) / 0.3)
        return {"Spine": 1 - k * 0.5, "Hips": k * 0.5}
    mb.parts[-1]["wfun"] = w


def sword(mb, length=0.8, width=0.058, col=PL_L, guard=TARN, broken=False, hilt=LEA_D):
    """Blade standing vertically through the right fist, grip at the hand."""
    gx, _, gz = hand_c(-1)
    bone_w(mb, "RightHand")
    z_guard = gz + 0.13
    F.sweep(mb, [(gx, 0, gz - 0.14), (gx, 0, gz + 0.12)], [(0.022, 0.022), (0.02, 0.02)], 7, hilt)
    for k in range(4):
        F.sweep(mb, [(gx, 0, gz - 0.1 + k * 0.06), (gx, 0, gz - 0.07 + k * 0.06)], [(0.025, 0.025), (0.025, 0.025)], 7, LEA)
    F.ell(mb, (gx, 0, gz - 0.16), (0.032, 0.032, 0.03), 8, 4, guard)
    F.sweep(mb, [(gx, -0.115, z_guard + 0.015), (gx, -0.06, z_guard), (gx, 0.06, z_guard), (gx, 0.115, z_guard + 0.015)],
            [(0.014, 0.012), (0.016, 0.014), (0.016, 0.014), (0.014, 0.012)], 6, guard, up=(0, 0, 1))
    tip = length
    top = tip if not broken else tip * 0.9
    pts = [(-width / 2, 0), (width / 2, 0), (width * 0.46, tip * 0.55), (width * 0.3, top * 0.95), (-width * 0.1, top),
           (-width * 0.4, tip * 0.72), (-width * 0.5, tip * 0.4)] if broken else \
        [(-width / 2, 0), (width / 2, 0), (width * 0.46, tip * 0.8), (0, tip), (-width * 0.46, tip * 0.8)]
    F.prism(mb, pts, (gx, 0, z_guard + 0.01), (0, 1, 0), (0, 0, 1), 0.014, col, bulge=0.006)
    F.prism(mb, [(-0.006, 0.02), (0.006, 0.02), (0.005, tip * 0.78), (-0.005, tip * 0.78)], (gx + 0.0, 0, z_guard + 0.01),
            (0, 1, 0), (0, 0, 1), 0.026, PL_D)


def shield(mb, s, outline, col, rim, boss=None, size=1.0, glow=None, gap=0.13):
    """Shield plate on the left forearm, face outward (Socket_ShieldL)."""
    side = "Left" if s > 0 else "Right"
    _, elbow, wrist, _ = h._arm_pts(s)
    mid = Vector(((a + b) / 2 for a, b in zip(elbow, wrist)))
    n = Vector((s * 0.9, 0, 0.42)).normalized()
    ey = Vector((-s * 0.42, 0, 0.9)).normalized()
    ex = Vector((0, 1, 0))
    ctr = mid + n * gap + Vector((0, 0, 0.03))
    bone_w(mb, f"{side}LowerArm")
    pts = [(x * size, y * size) for x, y in outline]
    F.prism(mb, pts, ctr, ex, ey, 0.026, col, bulge=0.012)
    m = len(pts)
    for i in range(m):
        a, b = pts[i], pts[(i + 1) % m]
        pa = ctr + ex * a[0] + ey * a[1] + n * 0.016
        pb = ctr + ex * b[0] + ey * b[1] + n * 0.016
        F.sweep(mb, [pa, pb], [(0.011, 0.01), (0.011, 0.01)], 5, rim)
    if boss:
        F.ell(mb, ctr + n * 0.022, (boss, boss, boss * 0.5), 10, 4, rim, (ex, ey, n))
    for k in (-1, 1):
        F.sweep(mb, [ctr - n * 0.02 + ey * 0.1 * k + ex * 0.03, ctr - n * 0.06 + ey * 0.04 * k - ex * 0.01],
                [(0.008, 0.01), (0.008, 0.01)], 5, LEA_D)
    if glow:
        F.ell(mb, ctr + n * 0.02, (0.016, 0.016, 0.006), 8, 3, glow, (ex, ey, n))
    return ctr, n, ex, ey


# ---------------------------------------------------------------- skeleton warrior

def skeleton_warrior(mb, H):
    B.full(mb, ribs=8, glow=AMBER, thin=1.25, thick=1.3)
    for s_, s in K.SIDES:
        right = s < 0
        K.pauldron(mb, H, s, [(0.7, 1.0, 0.03)] if right else [], RUST if right else LEA_D, RUST_D if right else None,
                   dome=(0.1, 0.74, 0.028), rivet=RUST_D if right else None, n=9, spike=([2, 5], 0.05, RUST_D) if right else None)
        K.skirt(mb, H, s, 0.99, 0.66, -28, 40, 0.03, RAG, rows=4, cols=4, zigzag=0.035, flare=0.03)
        K.skirt(mb, H, s, 0.99, 0.72, 140, 215, 0.03, RAG_D, rows=4, cols=4, zigzag=0.035, flare=0.03)
    K.belt(mb, H, 1.0, 0.05, 0.034, LEA, buckle=TARN, n=16, studs=TARN)
    K.strap(mb, H, [(1.48, -62), (1.34, -20), (1.15, 20), (1.02, 62)], 0.03, 0.05, LEA_D)
    sword(mb, 0.78, 0.062, broken=True)
    shield(mb, 1, [(-0.15, 0.13), (0.0, 0.18), (0.15, 0.13), (0.13, -0.02), (0.06, -0.05), (0.03, -0.12), (-0.07, -0.18),
                   (-0.13, -0.1)], LEA, RUST_D, boss=0.04, gap=0.075)


# ---------------------------------------------------------------- grave knight

def _helm(mb, H):
    rim = S._rim(130, 118, 112)
    P, ctr = K.helm_shell(mb, H, rim, 0.02, PL, rows=10, n=22, extra=lambda i, j, phi, b: 0.006 * F.gauss(math.sin(b), 0.15),
                          thick=0.008)
    rows = len(P)
    K.rim(mb, K.rowpath(P, ctr, rows - 1, 0.003) + [K.rowpath(P, ctr, rows - 1, 0.003)[0]], 0.007, RUST_D, n=4)
    brow = 4
    band = K.rowpath(P, ctr, brow, 0.004)
    K.rim(mb, band + [band[0]], 0.009, RUST, n=4, flat=0.5)
    mb.part("head", rigid=1.0)
    slit_i = 5
    for j in list(range(19, 22)) + list(range(0, 4)):
        a, b = P[slit_i][j], P[slit_i][(j + 1) % 22]
        n = K.nrm(P, ctr, slit_i, j)
        F.bar(mb, a + n * 0.002, b + n * 0.002, 0.014, B.DARK, n)
        F.bar(mb, a.lerp(b, 0.2) + n * 0.003, a.lerp(b, 0.8) + n * 0.003, 0.0045, CYAN, n)
    for j in (19, 20, 2, 3):
        for i in (7, 8):
            n = K.nrm(P, ctr, i, j)
            F.ell(mb, P[i][j] + n * 0.001, (0.004, 0.004, 0.002), 6, 2, B.DARK, (*S.tangent_frame(n), n))
    n = K.nrm(P, ctr, 1, 11)
    base = P[1][11] + n * 0.004
    F.sweep(mb, [base, base + Vector((0, 0.05, 0.05)), base + Vector((0, 0.12, 0.04)), base + Vector((0, 0.17, -0.04))],
            [(0.03, 0.01), (0.032, 0.009), (0.028, 0.008), (0.005, 0.005)], 5, [PL_D, PL_D, RAG_D, CLOTH_D], up=(1, 0, 0))
    for sx in (1, -1):
        j = 5 if sx > 0 else 17
        n = K.nrm(P, ctr, 2, j)
        b0 = P[2][j] + n * 0.004
        F.sweep(mb, [b0, b0 + Vector((sx * 0.07, 0.0, 0.05)), b0 + Vector((sx * 0.1, 0.005, 0.11)),
                     b0 + Vector((sx * 0.09, 0.01, 0.17))],
                [(0.04, 0.034), (0.034, 0.03), (0.024, 0.02), (0.0, 0.0)], 6, [PL_D, PL, RUST, RUST_D])
    F.ell(mb, (0, 0.014, 1.716), (0.075, 0.085, 0.1), 10, 5, B.DARK)
    K.neck_guard(mb, H, 1.6, 1.5, 0.03, 0.055, PL_D, rows=3, n=18, front=True, z0b=1.68)


def grave_knight(mb, H):
    K.torso_layer(mb, H, 0.95, 1.575, 0.008, CLOTH_D, rows=8, n=16)
    P, ctr, od = K.torso_layer(mb, H, 1.0, 1.5, S.with_off(0.026, S.ridge(0.018)), PL, rows=8, n=20, plate=(1, 1, 2),
                               thick=0.008, ztop=S.ztop(1.37, 1.51), bands=(RUST_D, RUST_D), bw=0.045)
    K.rivets(mb, P, ctr, 2, range(1, 20, 3), 0.0058, TARN, out=0.001)
    mb.part("torso", rigid=1.0)
    F.ell(mb, P[6][0] + K.nrm(P, ctr, 6, 0) * 0.006, (0.034, 0.014, 0.034), 8, 4, B.DARK,
          (Vector((1, 0, 0)), Vector((0, 0, 1)), Vector((0, -1, 0))))
    K.torso_layer(mb, H, 1.53, 1.6, 0.018, PL_D, rows=3, n=16, plate=(1, 1, 2), thick=0.006, bands=(None, RUST_D), lip=1,
                  zone="neck", part_zone="neck+torso")
    for s_, s in K.SIDES:
        K.sleeve(mb, H, s, 0.0, 1.04, 0.012, CLOTH, rows=5, n=10)
        K.pauldron(mb, H, s, [(0.68, 1.0, 0.045), (0.95, 1.28, 0.052), (1.2, 1.5, 0.058)], PL, RUST_D,
                   dome=(0.1, 0.74, 0.04), rivet=TARN, n=10, spike=([2, 4, 7], 0.08, RUST_D))
        K.skirt(mb, H, s, 0.99, 0.56, -12, 105, 0.04, PL, rows=3, cols=5, plates=3, step=0.012, trim=RUST_D)
        K.skirt(mb, H, s, 0.99, 0.62, 105, 235, 0.04, PL_D, rows=3, cols=5, plates=2, step=0.012, trim=RUST_D)
        ax = K.arm_axis(H, s)
        K.glove_hand(mb, H, s, 0.006, lambda q: PL_D if q[0] > 0.1 else PL)
        P2, c2, _ = K.cuff(mb, H, s, ax.t_elbow * 0.96, ax.t_wrist + 0.012 / ax.L, 0.02, PL, flare=0.03, rows=5, trim=RUST_D)
        Ph, ch = K.hand_plate(mb, H, s, 0.0, 0.085, 0.04, 0.012, PL, trim=RUST_D)
        K.rivets(mb, Ph, ch, 2, [1, 3], 0.006, TARN, wrap=False)
        K.knee_cop(mb, H, s, 0.036, PL, RUST_D, size=1.1)
        K.boot_last(mb, H, s, 0.012, PL_D, toe_col=PL)
        K.shaft(mb, H, s, 0.53, 0.1, 0.022, lambda i, j: PL_D if i in (0, 5) else PL, flare=0.02, trim=RUST_D, rows=6)
        S._shin_plate(mb, H, s, 0.49, 0.16, PL_L, TARN, trim=RUST_D)
    K.belt(mb, H, 1.0, 0.055, 0.046, LEA_D, buckle=TARN, n=18, studs=TARN)
    K.tabard(mb, H, 0.985, 0.4, 0.085, 0.052, CLOTH, RUST_D, rows=6, cols=3)
    chain, P, ctr = K.cloak(mb, H, CLOTH, RUST_D, z_bottom=0.34, widen=0.55, tatter=0.09, back=0.22, lining=CLOTH_D,
                            cols=7, rows=7, folds=0.04)
    cape_weights(mb)
    K.cloak_clasps(mb, H, TARN, CYAN)
    _helm(mb, H)
    sword(mb, 0.98, 0.075, col=PL_L, guard=RUST, hilt=LEA_D)
    shield(mb, 1, [(-0.17, 0.2), (0.0, 0.23), (0.17, 0.2), (0.17, 0.0), (0.1, -0.12), (0.0, -0.21), (-0.1, -0.12), (-0.17, 0.0)],
           PL, RUST_D, boss=0.05, glow=CYAN)


# ---------------------------------------------------------------- whisper lich

def _crown(mb):
    B.rigid(mb, "Head")
    cz, ca, cb = 1.805, 0.082, 0.097
    ring = [Vector((ca * math.sin(a), 0.018 - cb * math.cos(a), cz + 0.006 * math.sin(3 * a)))
            for a in (2 * math.pi * k / 20 for k in range(20))]
    F.sweep(mb, ring, (0.011, 0.009), 5, IRON_B, closed=True)
    for k in range(9):
        a = 2 * math.pi * k / 9 + 0.35
        base = Vector((ca * math.sin(a), 0.018 - cb * math.cos(a), cz))
        out = Vector((math.sin(a), -math.cos(a) * cb / ca, 0)).normalized()
        ln = 0.1 if k % 2 == 0 else 0.065
        F.sweep(mb, [base, base + out * 0.012 + Vector((0, 0, ln * 0.55)), base + out * 0.03 + Vector((0, 0, ln))],
                [(0.014, 0.011), (0.0095, 0.008), (0.0, 0.0)], 5, [IRON_B, IRON_BD, TARN])
    for sx in (1, -1):
        b0 = Vector((sx * 0.085, 0.02, 1.8))
        F.sweep(mb, [b0, b0 + Vector((sx * 0.07, 0.0, 0.03)), b0 + Vector((sx * 0.14, -0.02, 0.1)),
                     b0 + Vector((sx * 0.17, -0.06, 0.2)), b0 + Vector((sx * 0.14, -0.1, 0.3))],
                [(0.028, 0.026), (0.026, 0.024), (0.021, 0.02), (0.014, 0.014), (0.0, 0.0)], 7,
                [IRON_BD, IRON_B, IRON_B, TARN, TARN])
    for dx in (-0.045, 0.0, 0.045):
        p = Vector((dx, 0.018 - cb * math.cos(math.asin(dx / ca)) - 0.004, cz + 0.002 + (0.012 if dx == 0 else 0.0)))
        F.ell(mb, p, (0.0125, 0.008, 0.0125), 8, 4, VIOLET)


def _lich_robe(mb, z_top=1.02, z_bot=0.1, rows=11, n=22):
    ss = lambda x: x * x * (3 - 2 * x)

    def wfun(co):
        k = 0.85 * ss(max(0.0, min(1.0, (0.96 - co.z) / 0.7)))
        wl = ss(max(0.0, min(1.0, (co.x + 0.13) / 0.26)))
        return F.norm4({"Hips": 1 - k + 1e-3, "LeftUpperLeg": k * wl, "RightUpperLeg": k * (1 - wl)})
    mb.part("hips", wfun=wfun)
    P, C = [], []
    for i in range(rows):
        u = i / (rows - 1)
        z = z_top - (z_top - z_bot) * u
        rx = 0.235 + 0.075 * math.sqrt(u) + 0.115 * u ** 1.6
        ry = 0.205 + 0.05 * math.sqrt(u) + 0.085 * u ** 1.6
        row, crow = [], []
        for j in range(n):
            th = 2 * math.pi * j / n
            fold = 1 + 0.055 * u * math.cos(5 * th + 0.6) + 0.03 * u * math.cos(9 * th)
            zz = z
            if i >= rows - 2:
                zz += (0.05 if j % 2 else -0.03) * (1 if i == rows - 1 else 0.3) + 0.03 * math.sin(3 * th)
            row.append(Vector((rx * fold * math.sin(th), 0.02 - ry * fold * math.cos(th), zz)))
            crow.append(S.SHROUD if i < rows - 2 else S.SHROUD_L)
        P.append(row)
        C.append(crow)
    F.surface(mb, P, C, True, 0.006, 1, [Vector((0, 0.02, p[0].z)) for p in P])
    return P


def _wisp(mb, p, tail, r=0.034):
    p, tail = Vector(p), Vector(tail)
    d = (tail - p).normalized()
    F.ell(mb, p, (r, r, r * 1.2), 8, 4, CYAN)
    F.sweep(mb, [p, p + d * 0.06 + Vector((0.012, 0, 0)), p + d * 0.13 - Vector((0.012, 0, 0)), tail],
            [(r * 0.8, r * 0.8), (r * 0.5, r * 0.5), (r * 0.25, r * 0.25), (0.0, 0.0)], 6, CYAN)


def _staff(mb):
    gx, _, gz = hand_c(-1)
    bone_w(mb, "RightHand")
    wood, ring = "#2D232B", S.BONE_D
    F.sweep(mb, [(gx, 0, 0.0), (gx, 0.004, 0.9), (gx, -0.004, 1.7), (gx, 0, 2.22)],
            [(0.028, 0.028), (0.021, 0.021), (0.021, 0.021), (0.03, 0.03)], 8, wood)
    for z, r in ((0.5, 0.032), (1.0, 0.03), (1.38, 0.032), (2.1, 0.04), (2.18, 0.036)):
        F.sweep(mb, [(gx, 0, z - 0.012), (gx, 0, z + 0.012)], [(r, r), (r, r)], 8, ring)
    F.ell(mb, (gx, 0, 0.02), (0.03, 0.03, 0.035), 8, 4, IRON_B)
    z0 = 2.3
    for k in range(4):
        a = k * math.pi / 2 + 0.4
        ca, sa = math.cos(a), math.sin(a)
        F.sweep(mb, [(gx + 0.02 * ca, 0.02 * sa, 2.2), (gx + 0.08 * ca, 0.08 * sa, 2.28), (gx + 0.115 * ca, 0.115 * sa, z0 + 0.1),
                     (gx + 0.085 * ca, 0.085 * sa, z0 + 0.24), (gx + 0.03 * ca, 0.03 * sa, z0 + 0.32)],
                [(0.02, 0.02), (0.017, 0.017), (0.014, 0.014), (0.01, 0.01), (0.0, 0.0)], 6, [IRON_B, IRON_B, IRON_BD, TARN, TARN])
    F.ell(mb, (gx, 0, z0 + 0.13), (0.058, 0.058, 0.07), 12, 6, VIOLET)
    return gx


def whisper_lich(mb, H):
    B.skull(mb, jaw=True, glow=CYAN, eye_r=0.0115)
    B.spine(mb)
    S.chest_lich_shroud(mb, H)
    cape_weights(mb)
    for s_, s in K.SIDES:
        ax = K.arm_axis(H, s)
        K.cuff(mb, H, s, ax.t_elbow * 0.9, ax.t_wrist + 0.03 / ax.L, 0.022, S.SHROUD_L, flare=0.075, rows=5, trim=S.SHROUD)
        B.rigid(mb, "LeftLowerArm" if s > 0 else "RightLowerArm")
        _, elbow, wrist, _ = h._arm_pts(s)
        B.knob(mb, Vector(wrist), 0.02, B.BONE_L)
        B.hand(mb, s, curl=1.15, splay=1.15)
    _lich_robe(mb)
    _crown(mb)
    gx = _staff(mb)
    bone_w(mb, "UpperChest")
    _wisp(mb, (0.5, -0.1, 1.78), (0.46, 0.0, 1.5), 0.03)
    bone_w(mb, "RightHand")
    _wisp(mb, (gx + 0.2, -0.1, 2.2), (gx + 0.14, 0.0, 1.9), 0.032)
    _wisp(mb, (gx - 0.18, 0.06, 1.7), (gx - 0.12, 0.0, 1.45), 0.026)


# ---------------------------------------------------------------- build

SPEC = {
    "mob_skeleton_warrior": (skeleton_warrior, 1024, ("bone", {"rust": 0.35, "moss": 0.15}), 1.8),
    "mob_grave_knight": (grave_knight, 1024, ("ruin", {"moss": 0.15, "rust": 0.5, "dirt": 0.4}), 1.8),
    "boss_whisper_lich": (whisper_lich, 2048, ("unique", {"dirt": 0.2, "chips": 0.15, "stain": 0.25}), 2.0),
}


def build(name):
    design, size, wear, glow = SPEC[name]
    c.reset_scene()
    scene = bpy.context.scene
    scene.frame_start = 0
    size = int(os.environ.get("HAE_UNDEAD_TEX", size))
    hero = F.Hero()
    mb = F.Builder(hero)
    mb.bevel_boxes = False
    design(mb, hero)
    obj = F.make_object(mb, "Body")
    obj.data.materials.append(c.painted_vertex_material(f"mat_{name}", noise_scale=9.0))
    c.finalize(obj)
    c.smart_uv(obj)
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    c.bake_albedo(obj, size, wear=wear, edge_wear=0.55, pbr="full")
    F.glow_map(obj, size, glow)
    for a in ("Col", "Glow"):
        if a in obj.data.color_attributes:
            obj.data.color_attributes.remove(obj.data.color_attributes[a])
    c.STATE.update(pbr=True, wind=False)
    rig = h.make_rig()
    c.bind_mesh(obj, rig)
    bpy.context.view_layer.objects.active = rig
    h.animate(rig)
    scene.frame_set(0)
    print(f"[hae] tris={tris} tex={size} glow={glow}")
    c.export_glb(c.parse_out(), "NLA_TRACKS")
