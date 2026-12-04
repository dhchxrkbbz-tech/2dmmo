"""Shared humanoid rig and pose vocabulary (docs/ART_GUIDE.md section 6).

Character faces -Y in Blender (glTF +Z), left is +X. Rest pose is the A-pose.
Sockets point along their local +Y: weapon forward (-Y), shield outward (+X), helmet and back up (+Z).
"""
import math

from hae import common as c

ARM_DIR = math.sin(math.radians(45))

# Heroic proportions fitted to the reference turnaround (tools/blender/reference/fit_check.py): 1.85 m, head 0.25 m
# (~7.4 heads), body width incl. arms ~0.62 m at the chest, waist ~0.30 m, crotch at 0.82, legs splayed
# (hip, knee, ankle centres at x = 0.11, 0.155, 0.20).
SHOULDER = 0.215, 1.455
ELBOW_LEN, FOREARM_LEN, HAND_LEN = 0.285, 0.245, 0.18
LEG_XH, LEG_XA = 0.11, 0.212
FOOT_DY = -0.02
LEG_TOP, LEG_ANKLE = 0.93, 0.09


def leg_x(z):
    return LEG_XH + (LEG_TOP - z) / (LEG_TOP - LEG_ANKLE) * (LEG_XA - LEG_XH)


def _arm_pts(s):
    sx, sz = SHOULDER
    k = ARM_DIR
    elbow = (s * (sx + ELBOW_LEN * k), 0, sz - ELBOW_LEN * k)
    wrist = (elbow[0] + s * FOREARM_LEN * k, 0, elbow[2] - FOREARM_LEN * k)
    tip = (wrist[0] + s * HAND_LEN * k, 0, wrist[2] - HAND_LEN * k)
    return (s * sx, 0, sz), elbow, wrist, tip


def _bones():
    b = [
        ("Hips", None, (0, 0, 0.93), (0, 0, 1.02), True),
        ("Spine", "Hips", (0, 0, 1.02), (0, 0, 1.16), True),
        ("Chest", "Spine", (0, 0, 1.16), (0, 0, 1.34), True),
        ("UpperChest", "Chest", (0, 0, 1.34), (0, 0, 1.50), True),
        ("Neck", "UpperChest", (0, 0, 1.50), (0, 0, 1.59), True),
        ("Head", "Neck", (0, 0, 1.59), (0, 0, 1.85), True),
    ]
    for side, s in (("Left", 1), ("Right", -1)):
        sh, elbow, wrist, tip = _arm_pts(s)
        b += [
            (f"{side}Shoulder", "UpperChest", (s * 0.06, 0, 1.50), sh, True),
            (f"{side}UpperArm", f"{side}Shoulder", sh, elbow, True),
            (f"{side}LowerArm", f"{side}UpperArm", elbow, wrist, True),
            (f"{side}Hand", f"{side}LowerArm", wrist, tip, True),
            (f"{side}UpperLeg", "Hips", (s * LEG_XH, 0, LEG_TOP), (s * leg_x(0.50), 0, 0.50), True),
            (f"{side}LowerLeg", f"{side}UpperLeg", (s * leg_x(0.50), 0, 0.50), (s * LEG_XA, FOOT_DY, LEG_ANKLE), True),
            (f"{side}Foot", f"{side}LowerLeg", (s * LEG_XA, FOOT_DY, LEG_ANKLE), (s * LEG_XA, FOOT_DY - 0.15, 0.04), True),
            (f"{side}Toes", f"{side}Foot", (s * LEG_XA, FOOT_DY - 0.15, 0.04), (s * LEG_XA, FOOT_DY - 0.26, 0.03), True),
        ]
    _, _, wrist, tip = _arm_pts(-1)
    grip = tuple(a + (c - a) * 0.5 for a, c in zip(wrist, tip))
    _, elbow, wrist_l, _ = _arm_pts(1)
    mid = tuple((a + c) / 2 for a, c in zip(elbow, wrist_l))
    b += [
        ("Socket_WeaponR", "RightHand", grip, (grip[0], -0.10, grip[2]), False),
        ("Socket_ShieldL", "LeftLowerArm", mid, (mid[0] + 0.10, 0, mid[2]), False),
        ("Socket_Helmet", "Head", (0, 0, 1.72), (0, 0, 1.82), False),
        ("Socket_Back", "UpperChest", (0, 0.16, 1.35), (0, 0.16, 1.50), False),
    ]
    return b


BONES = _bones()


def _smooth(rows, per=3):
    """Monotone cubic (Fritsch-Carlson) resampling of [(t, rx, ry)] so the tubes read as organic, not stacked."""
    out = []
    n = len(rows)
    ts = [r[0] for r in rows]

    def tangents(vals):
        d = [(vals[i + 1] - vals[i]) / (ts[i + 1] - ts[i]) for i in range(n - 1)]
        m = [d[0]] + [0.0 if d[i - 1] * d[i] <= 0 else (d[i - 1] + d[i]) / 2 for i in range(1, n - 1)] + [d[-1]]
        for i in range(n - 1):
            if abs(d[i]) < 1e-9:
                m[i] = m[i + 1] = 0.0
            else:
                a, bb = m[i] / d[i], m[i + 1] / d[i]
                hh = math.hypot(a, bb)
                if hh > 3:
                    m[i], m[i + 1] = 3 * a / hh * d[i], 3 * bb / hh * d[i]
        return m

    mx, my = tangents([r[1] for r in rows]), tangents([r[2] for r in rows])
    for i in range(n - 1):
        h = ts[i + 1] - ts[i]
        for k in range(per):
            u = k / per
            h00, h10, h01, h11 = 2 * u**3 - 3 * u**2 + 1, u**3 - 2 * u**2 + u, -2 * u**3 + 3 * u**2, u**3 - u**2
            vals = [h00 * rows[i][c] + h10 * h * m[i] + h01 * rows[i + 1][c] + h11 * h * m[i + 1]
                    for c, m in ((1, mx), (2, my))]
            out.append((ts[i] + u * h, max(0.0, vals[0]), max(0.0, vals[1])))
    out.append(rows[-1])
    return out


def _zrows(z_rows, z0, z1, per=3, flip=False):
    span = z1 - z0
    rows = [((z - z0) / span, rx, ry) for z, rx, ry in z_rows]
    return _smooth(rows, per)


TORSO_Z0, TORSO_Z1 = 0.84, 1.59
TORSO_ROWS = _zrows([
    (0.84, 0, 0), (0.86, .13, .1), (0.885, .185, .13), (0.915, .205, .14), (1.00, .198, .142), (1.10, .16, .132), (1.16, .148, .128),
    (1.25, .166, .146), (1.33, .19, .165), (1.40, .2, .168), (1.45, .2, .156), (1.50, .19, .13),
    (1.54, .15, .102), (1.57, .085, .075), (1.59, 0, 0)], TORSO_Z0, TORSO_Z1, 1)
TORSO_P = ((0, 0, TORSO_Z0), (0, 0, TORSO_Z1))
TORSO_BONES = [((z - TORSO_Z0) / (TORSO_Z1 - TORSO_Z0), b) for z, b in
               ((0.93, "Hips"), (1.09, "Spine"), (1.25, "Chest"), (1.42, "UpperChest"))]

HEAD_C = (0, 0.005, 1.712)
HEAD_R = (.101, .12, .128)
NECK_P = ((0, 0.004, 1.47), (0, 0.006, 1.66))
NECK_ROWS = [(0, .09, .085), (.3, .07, .068), (1, .06, .062)]


def head_rows(z0, z1, off=0.0, per=1, k=8):
    """Tube (p, rows) for the head ellipsoid inflated by off between z0 and z1 (a dome when z1 is the top)."""
    cz, (a, b, c) = HEAD_C[2], HEAD_R
    top = cz + c + off
    zs = [z0 + (min(z1, top) - z0) * i / k for i in range(k + 1)]
    rows = []
    for z in zs:
        f = max(0.0, 1 - ((z - cz) / (c + off)) ** 2) ** 0.5
        rows.append(((z - z0) / (zs[-1] - z0), (a + off) * f, (b + off) * f))
    if z1 >= top - 1e-6:
        rows[-1] = (1.0, 0.0, 0.0)
    return ((0, HEAD_C[1], z0), (0, HEAD_C[1], zs[-1])), rows


HAIR_P, HAIR_ROWS = head_rows(1.74, 1.9, 0.014, k=6)
SHOULDER_C = SHOULDER
SHOULDER_R = (.08, .078, .082)
ARM_ROWS = _smooth([(0, .066, .07), (.06, .075, .08), (.14, .078, .082), (.26, .072, .077), (.36, .068, .073),
                    (.43, .06, .064), (.47, .06, .064), (.50, .055, .059), (.545, .062, .066), (.58, .058, .062),
                    (.625, .065, .067), (.7, .06, .062), (.84, .05, .053), (.9, .05, .055), (.915, .045, .049),
                    (1, .035, .042)], 1)
HAND_ROWS = [(0, .021, .036), (1, .02, .047)]
LEG_Z0, LEG_Z1 = 0.93, 0.085
LEG_ROWS = _smooth([((LEG_Z0 - z) / (LEG_Z0 - LEG_Z1), rx, ry) for z, rx, ry in (
    (0.93, .104, .128), (0.86, .108, .136), (0.74, .1, .13), (0.62, .085, .112), (0.53, .074, .102), (0.50, .072, .1),
    (0.44, .074, .098), (0.38, .082, .092), (0.30, .074, .086), (0.22, .067, .08), (0.14, .066, .078), (0.085, .07, .08))], 1)
FOOT_ROWS = [(0, .056, .056), (.18, .068, .06), (.4, .064, .064), (.62, .056, .068), (.82, .048, .066), (.95, .034, .052), (1, 0, 0)]


def arm_p(s):
    sh, _, wrist, _ = _arm_pts(s)
    return sh, wrist


def arm_bones(side):
    return [(0.525, f"{side}UpperArm"), (0.6, f"{side}LowerArm")]


def hand_p(s):
    _, _, wrist, tip = _arm_pts(s)
    return wrist, tip


def leg_p(s):
    return (s * leg_x(LEG_Z0), -0.008, LEG_Z0), (s * leg_x(LEG_Z1), FOOT_DY - 0.012, LEG_Z1)


def leg_bones(side):
    return [((LEG_Z0 - 0.58) / (LEG_Z0 - LEG_Z1), f"{side}UpperLeg"), ((LEG_Z0 - 0.45) / (LEG_Z0 - LEG_Z1), f"{side}LowerLeg")]


def foot_p(s):
    return (s * LEG_XA, 0.12 + FOOT_DY, 0.062), (s * LEG_XA, -0.245 + FOOT_DY, 0.05)


def foot_bones(side):
    return [(0.66, f"{side}Foot"), (0.78, f"{side}Toes")]


def make_rig():
    return c.make_armature("Armature", BONES)


def pose(lean=0, twist=0, head=0, tilt=0, al=(0, 0), el=0, ar=(0, 0), er=0,
         ll=0, kl=0, lr=0, kr=0, hx=0, hy=0, hz=0, pitch=0, yaw=0, roll=0, sl=0, sr=0):
    """Pose in body terms (degrees, metres). Positive lean/head/arm/leg = forward; arms are
    (forward raise, adduction); el/er = elbow flex; kl/kr = knee flex; hy positive = backward."""
    rot = {
        "Hips": (pitch, roll, yaw),
        "Spine": (lean * 0.3, tilt * 0.3, twist * 0.3),
        "Chest": (lean * 0.4, tilt * 0.4, twist * 0.4),
        "UpperChest": (lean * 0.3, tilt * 0.3, twist * 0.3),
        "Neck": (head * 0.4, 0, -twist * 0.2),
        "Head": (head * 0.6, 0, -twist * 0.2),
        "LeftUpperArm": (-al[0], al[1], 0),
        "RightUpperArm": (-ar[0], -ar[1], 0),
        "LeftLowerArm": (-el, 0, 0),
        "RightLowerArm": (-er, 0, 0),
        "LeftUpperLeg": (-ll, -sl, 0),
        "RightUpperLeg": (-lr, sr, 0),
        "LeftLowerLeg": (kl, 0, 0),
        "RightLowerLeg": (kr, 0, 0),
        "LeftFoot": ((ll - kl) * 0.7, 0, 0),
        "RightFoot": ((lr - kr) * 0.7, 0, 0),
    }
    return rot, {"Hips": (hx, hy, hz)}


def animate(rig):
    """Key and push the seven standard clips (idle, run, attack, cast, roll, hit, death) on the rig."""
    def hold(clip_name, keys, interpolation="BEZIER"):
        clip = c.Clip(rig, clip_name, interpolation)
        for frame, kw in keys:
            rot, loc = pose(**kw)
            clip.key(frame, rot, loc)
        clip.push()

    REST = dict(al=(0, 6), ar=(0, 6), el=8, er=8)

    # idle: 2 s breathing loop.
    keys = []
    for i in range(11):
        p = 2 * math.pi * i / 10
        keys.append((i * 6, dict(al=(3 * math.sin(p), 8), ar=(3 * math.sin(p + 1), 8), el=10 + 4 * math.sin(p),
                                 er=10 + 4 * math.sin(p + 1), lean=3 + 2 * math.sin(p), twist=2 * math.sin(p + 1),
                                 head=-2 * math.sin(p), hz=0.015 * math.sin(p) - 0.01, hx=0.01 * math.sin(p + 2))))
    hold("idle", keys, "LINEAR")

    # run: 0.8 s loop, opposite arm/leg swing, forward lean, bounce lowest at contact.
    keys = []
    for i in range(13):
        p = 2 * math.pi * i / 12
        sn, cs = math.sin(p), math.cos(p)
        keys.append((i * 2, dict(
            ll=45 * sn, lr=-45 * sn, kl=75 * max(0, cs), kr=75 * max(0, -cs),
            al=(-45 * sn + 10, 18), ar=(45 * sn + 10, 18), el=75, er=75,
            lean=20, twist=12 * sn, hz=-0.04 + 0.04 * math.cos(2 * p), head=-8, yaw=-5 * sn)))
    hold("run", keys, "LINEAR")

    # attack: 0.6 s overhead right-hand slash with a lunge (attack_1 is the same clip, combo name).
    attack_keys = [
        (0, dict(REST)),
        (5, dict(ar=(165, -10), er=85, al=(35, 20), el=30, lean=-14, twist=-28, head=6, hz=-0.05,
                 ll=-15, lr=18, kr=10, kl=10)),
        (8, dict(ar=(45, 10), er=18, al=(-15, 25), el=40, lean=32, twist=34, head=-12, hz=-0.14, hy=-0.1,
                 lr=48, kr=28, ll=-32, kl=22)),
        (11, dict(ar=(35, 14), er=20, al=(-10, 20), el=35, lean=26, twist=28, head=-10, hz=-0.13, hy=-0.1,
                  lr=46, kr=26, ll=-30, kl=20)),
        (18, dict(REST)),
    ]
    hold("attack", attack_keys)
    hold("attack_1", attack_keys)

    # cast: 0.8 s gather, raise, thrust.
    hold("cast", [
        (0, dict(REST)),
        (7, dict(al=(95, -18), ar=(95, -18), el=105, er=105, lean=-8, head=-8, hz=-0.04, ll=-8, lr=8)),
        (13, dict(al=(150, -30), ar=(150, -30), el=20, er=20, lean=-20, head=-22, hz=-0.04, ll=-10, lr=10)),
        (17, dict(al=(85, -4), ar=(85, -4), el=8, er=8, lean=14, head=6, hz=-0.08, ll=-18, lr=20, kr=14)),
        (24, dict(REST)),
    ])

    # roll: 0.5 s forward somersault, tucked, hips pivot; no root motion.
    tuck = dict(al=(70, -10), ar=(70, -10), el=95, er=95, ll=115, lr=115, kl=135, kr=135, lean=60, head=30)
    hold("roll", [
        (0, dict(REST)),
        (3, dict(al=(55, 0), ar=(55, 0), el=40, er=40, ll=55, lr=55, kl=95, kr=95, lean=28, hz=-0.3)),
        (5, dict(tuck, hz=-0.36, pitch=75)),
        (8, dict(tuck, hz=-0.38, pitch=180)),
        (11, dict(tuck, hz=-0.36, pitch=285)),
        (13, dict(al=(55, 0), ar=(55, 0), el=40, er=40, ll=55, lr=55, kl=95, kr=95, lean=28, hz=-0.3, pitch=350)),
        (15, dict(REST, pitch=360)),
    ])

    # hit: 0.3 s recoil.
    hold("hit", [
        (0, dict(REST)),
        (2, dict(lean=-24, head=-26, al=(35, -22), ar=(35, -22), el=30, er=30, hz=-0.04, hy=0.07, ll=-10, lr=12, kr=10)),
        (5, dict(lean=-10, head=-10, al=(15, -8), ar=(15, -8), el=15, er=15, hz=-0.02, hy=0.03)),
        (9, dict(REST)),
    ])

    # death: 1.2 s stagger, knees buckle, fall onto the back and hold.
    lying = dict(pitch=-92, hz=-0.80, hy=0.0, al=(8, -26), ar=(8, -26), el=12, er=12, kl=8, kr=14, ll=-2, lr=2, head=-6)
    hold("death", [
        (0, dict(REST)),
        (4, dict(lean=-16, head=-18, al=(30, -20), ar=(30, -20), el=25, er=25, hz=-0.04, hy=0.05, lr=8, ll=-8)),
        (12, dict(lean=-8, head=-12, al=(20, -15), ar=(25, -15), el=40, er=40, hz=-0.3, hy=0.1,
                  ll=25, lr=15, kl=80, kr=70)),
        (20, dict(lean=-6, head=-12, al=(15, -25), ar=(15, -25), el=20, er=20, pitch=-48, hz=-0.52, hy=0.18,
                  ll=20, lr=10, kl=50, kr=40)),
        (28, dict(lying)),
        (36, dict(lying, hy=0.01)),
    ])

    from hae import anim_extra
    anim_extra.animate_extra(hold, REST)
