"""Shared humanoid rig and pose vocabulary (docs/ART_GUIDE.md section 6).

Character faces -Y in Blender (glTF +Z), left is +X. Rest pose is the A-pose.
Sockets point along their local +Y: weapon forward (-Y), shield outward (+X), helmet and back up (+Z).
"""
import math

from hae import common as c

ARM_DIR = math.sin(math.radians(45))


def _bones():
    b = [
        ("Hips", None, (0, 0, 0.95), (0, 0, 1.05), True),
        ("Spine", "Hips", (0, 0, 1.05), (0, 0, 1.20), True),
        ("Chest", "Spine", (0, 0, 1.20), (0, 0, 1.38), True),
        ("UpperChest", "Chest", (0, 0, 1.38), (0, 0, 1.52), True),
        ("Neck", "UpperChest", (0, 0, 1.52), (0, 0, 1.60), True),
        ("Head", "Neck", (0, 0, 1.60), (0, 0, 1.85), True),
    ]
    for side, s in (("Left", 1), ("Right", -1)):
        elbow = (s * 0.412, 0, 1.268)
        wrist = (s * 0.61, 0, 1.07)
        b += [
            (f"{side}Shoulder", "UpperChest", (s * 0.06, 0, 1.50), (s * 0.2, 0, 1.48), True),
            (f"{side}UpperArm", f"{side}Shoulder", (s * 0.2, 0, 1.48), elbow, True),
            (f"{side}LowerArm", f"{side}UpperArm", elbow, wrist, True),
            (f"{side}Hand", f"{side}LowerArm", wrist, (s * 0.71, 0, 0.97), True),
            (f"{side}UpperLeg", "Hips", (s * 0.11, 0, 0.95), (s * 0.11, 0, 0.52), True),
            (f"{side}LowerLeg", f"{side}UpperLeg", (s * 0.11, 0, 0.52), (s * 0.11, 0, 0.10), True),
            (f"{side}Foot", f"{side}LowerLeg", (s * 0.11, 0, 0.10), (s * 0.11, -0.16, 0.04), True),
            (f"{side}Toes", f"{side}Foot", (s * 0.11, -0.16, 0.04), (s * 0.11, -0.27, 0.03), True),
        ]
    b += [
        ("Socket_WeaponR", "RightHand", (-0.66, 0, 1.02), (-0.66, -0.10, 1.02), False),
        ("Socket_ShieldL", "LeftLowerArm", (0.51, 0, 1.17), (0.61, 0, 1.17), False),
        ("Socket_Helmet", "Head", (0, 0, 1.70), (0, 0, 1.80), False),
        ("Socket_Back", "UpperChest", (0, 0.2, 1.35), (0, 0.2, 1.50), False),
    ]
    return b


BONES = _bones()

TORSO_ROWS = [((z - 0.90) / 0.70, rx, ry) for z, rx, ry in (
    (0.90, 0, 0), (0.93, .15, .12), (1.00, .22, .15), (1.10, .21, .15), (1.20, .23, .16),
    (1.32, .31, .18), (1.44, .36, .19), (1.52, .27, .15), (1.57, .12, .09), (1.60, 0, 0))]
TORSO_P = ((0, 0, 0.90), (0, 0, 1.60))
TORSO_BONES = [((z - 0.90) / 0.70, b) for z, b in ((0.95, "Hips"), (1.12, "Spine"), (1.30, "Chest"), (1.45, "UpperChest"))]
HAIR_ROWS = [(0, .185, .205), (.25, .19, .216), (.5, .182, .21), (.75, .14, .157), (.92, .075, .086), (1, 0, 0)]
HAIR_P = ((0, .03, 1.655), (0, .03, 1.875))
HEAD_C = (0, 0, 1.69)
HEAD_R = (.175, .185, .185)
SHOULDER_C = 0.23, 1.47
SHOULDER_R = (.165, .155, .165)
ARM_ROWS = [(0, .115, .115), (.2, .11, .11), (.45, .08, .08), (.6, .088, .088), (.85, .07, .07), (1, .056, .056)]
HAND_ROWS = [(0, .068, .078), (.2, .082, .098), (.6, .072, .108), (.88, .05, .075), (1, 0, 0)]
LEG_ROWS = [((0.97 - z) / 0.89, r, r) for z, r in (
    (0.97, .15), (0.75, .138), (0.52, .108), (0.40, .092), (0.30, .088), (0.28, .118), (0.14, .11), (0.08, .106))]
FOOT_ROWS = [(0, .07, .075), (.15, .09, .095), (.55, .085, .11), (.85, .065, .09), (1, .045, .06)]


def arm_p(s):
    return (s * 0.2, 0, 1.48), (s * 0.61, 0, 1.07)


def arm_bones(side):
    return [(0.44, f"{side}UpperArm"), (0.58, f"{side}LowerArm")]


def hand_p(s):
    return (s * 0.60, 0, 1.08), (s * 0.725, 0, 0.955)


def leg_p(s):
    return (s * 0.11, 0, 0.97), (s * 0.11, 0, 0.08)


def leg_bones(side):
    return [((0.97 - 0.58) / 0.89, f"{side}UpperLeg"), ((0.97 - 0.46) / 0.89, f"{side}LowerLeg")]


def foot_p(s):
    return (s * 0.11, 0.11, 0.07), (s * 0.11, -0.32, 0.05)


def foot_bones(side):
    return [(0.6, f"{side}Foot"), (0.75, f"{side}Toes")]



def make_rig():
    return c.make_armature("Armature", BONES)


def pose(lean=0, twist=0, head=0, tilt=0, al=(0, 0), el=0, ar=(0, 0), er=0,
         ll=0, kl=0, lr=0, kr=0, hx=0, hy=0, hz=0, pitch=0, yaw=0):
    """Pose in body terms (degrees, metres). Positive lean/head/arm/leg = forward; arms are
    (forward raise, adduction); el/er = elbow flex; kl/kr = knee flex; hy positive = backward."""
    rot = {
        "Hips": (pitch, 0, yaw),
        "Spine": (lean * 0.3, tilt * 0.3, twist * 0.3),
        "Chest": (lean * 0.4, tilt * 0.4, twist * 0.4),
        "UpperChest": (lean * 0.3, tilt * 0.3, twist * 0.3),
        "Neck": (head * 0.4, 0, -twist * 0.2),
        "Head": (head * 0.6, 0, -twist * 0.2),
        "LeftUpperArm": (-al[0], al[1], 0),
        "RightUpperArm": (-ar[0], -ar[1], 0),
        "LeftLowerArm": (-el, 0, 0),
        "RightLowerArm": (-er, 0, 0),
        "LeftUpperLeg": (-ll, 0, 0),
        "RightUpperLeg": (-lr, 0, 0),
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

    # attack: 0.6 s overhead right-hand slash with a lunge.
    hold("attack", [
        (0, dict(REST)),
        (5, dict(ar=(165, -10), er=85, al=(35, 20), el=30, lean=-14, twist=-28, head=6, hz=-0.05,
                 ll=-15, lr=18, kr=10, kl=10)),
        (8, dict(ar=(45, 10), er=18, al=(-15, 25), el=40, lean=32, twist=34, head=-12, hz=-0.14, hy=-0.1,
                 lr=48, kr=28, ll=-32, kl=22)),
        (11, dict(ar=(35, 14), er=20, al=(-10, 20), el=35, lean=26, twist=28, head=-10, hz=-0.13, hy=-0.1,
                  lr=46, kr=26, ll=-30, kl=20)),
        (18, dict(REST)),
    ])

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
