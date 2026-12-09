"""Shared quadruped rig and pose vocabulary (ART-010). Faces -Y (glTF +Z), left is +X, Z up.

Bones: Hips (root), Spine, Chest, Neck, Head, Jaw, Tail1, Tail2, FL/FR/HL/HR x Upper/Lower/Paw, plus the
non-deforming Socket_Head. Animation names match the humanoid set: idle, run, attack, hit, death.
"""
import math

from hae import common as c

LEG_X = .14


def _leg(prefix, s, pts):
    names = ("Upper", "Lower", "Paw")
    parent = None
    out = []
    for i, nm in enumerate(names):
        out.append((f"{prefix}_{nm}", parent or ("Chest" if prefix[0] == "F" else "Hips"),
                    (s * LEG_X, *pts[i][:]), (s * LEG_X, *pts[i + 1][:]), True))
        parent = f"{prefix}_{nm}"
    return out


FRONT = [(-.30, .74), (-.27, .46), (-.31, .22), (-.40, .04)]
HIND = [(.34, .74), (.46, .46), (.34, .25), (.22, .04)]

BONES = [
    ("Hips", None, (0, .30, .70), (0, .15, .72), True),
    ("Spine", "Hips", (0, .15, .72), (0, -.10, .76), True),
    ("Chest", "Spine", (0, -.10, .76), (0, -.38, .80), True),
    ("Neck", "Chest", (0, -.38, .80), (0, -.55, .90), True),
    ("Head", "Neck", (0, -.55, .90), (0, -.80, .84), True),
    ("Jaw", "Head", (0, -.68, .80), (0, -.90, .75), True),
    ("Tail1", "Hips", (0, .38, .76), (0, .62, .68), True),
    ("Tail2", "Tail1", (0, .62, .68), (0, .88, .50), True),
]
for _side, _s, _p in (("L", 1, "L"), ("R", -1, "R")):
    BONES += _leg("F" + _p, _s, FRONT)
    BONES += _leg("H" + _p, _s, HIND)
BONES.append(("Socket_Head", "Head", (0, -.62, 1.02), (0, -.62, 1.12), False))


def make_rig(scale=(1, 1, 1)):
    """Wolf-layout rig; scale=(x, y, z) resizes the bone layout for other species."""
    sx, sy, sz = scale
    bones = [(n, p, (h[0] * sx, h[1] * sy, h[2] * sz), (t[0] * sx, t[1] * sy, t[2] * sz), d)
             for n, p, h, t, d in BONES]
    return c.make_armature("Armature", bones)


def pose(lean=0, head=0, jaw=0, tail=0, tailz=0, twist=0, fl=0, fr=0, hl=0, hr=0,
         kfl=0, kfr=0, khl=0, khr=0, hx=0, hy=0, hz=0, pitch=0, roll=0, yaw=0):
    """Degrees and metres. Positive lean/head/jaw = nose down/open; positive leg swing = paw forward;
    k* = lower-leg flex (paw lifts back); hy positive = backward."""
    rot = {
        "Hips": (pitch, roll, yaw),
        "Spine": (lean * .4, 0, twist * .5),
        "Chest": (lean * .6, 0, twist * .5),
        "Neck": (head * .5, 0, -twist * .4),
        "Head": (head * .5, 0, -twist * .2),
        "Jaw": (jaw, 0, 0),
        "Tail1": (tail, 0, tailz),
        "Tail2": (tail * .6, 0, tailz * 1.3),
    }
    for nm, sw, kn in (("FL", fl, kfl), ("FR", fr, kfr), ("HL", hl, khl), ("HR", hr, khr)):
        rot[f"{nm}_Upper"] = (-sw, 0, 0)
        rot[f"{nm}_Lower"] = (kn, 0, 0)
        rot[f"{nm}_Paw"] = ((sw - kn) * .6, 0, 0)
    return rot, {"Hips": (hx, hy, hz)}


def animate(rig):
    def hold(name, keys, interp="BEZIER"):
        clip = c.Clip(rig, name, interp)
        for frame, kw in keys:
            rot, loc = pose(**kw)
            clip.key(frame, rot, loc)
        clip.push()

    keys = []
    for i in range(11):
        p = 2 * math.pi * i / 10
        keys.append((i * 6, dict(lean=2 * math.sin(p), head=3 * math.sin(p + 1), tailz=14 * math.sin(p + 2), tail=-4,
                                 hz=.008 * math.sin(p) - .005, jaw=3 + 2 * math.sin(p))))
    hold("idle", keys, "LINEAR")

    keys = []
    for i in range(13):
        p = 2 * math.pi * i / 12
        sn, cs = math.sin(p), math.cos(p)
        keys.append((i * 2, dict(fl=42 * sn, hr=42 * sn, fr=-42 * sn, hl=-42 * sn,
                                 kfl=65 * max(0, cs), khr=65 * max(0, cs), kfr=65 * max(0, -cs), khl=65 * max(0, -cs),
                                 lean=6 + 7 * math.sin(2 * p), head=-4 - 5 * math.sin(2 * p), tail=-22, tailz=10 * sn,
                                 hz=-.03 + .045 * math.cos(2 * p), jaw=6)))
    hold("run", keys, "LINEAR")

    bite = [
        (0, {}),
        (5, dict(lean=-14, head=-22, jaw=38, hy=.08, hz=.03, fl=-20, fr=-20, hl=-8, hr=-8, tail=-10)),
        (8, dict(lean=22, head=16, jaw=40, hy=-.3, hz=-.06, fl=40, fr=35, hl=-20, hr=-25, khl=25, khr=25, tail=-18)),
        (10, dict(lean=26, head=22, jaw=0, hy=-.32, hz=-.08, fl=38, fr=34, hl=-22, hr=-26, khl=28, khr=28, tail=-18)),
        (18, {}),
    ]
    hold("attack", bite)
    hold("bite", bite)

    keys = []
    for i in range(17):
        p = 2 * math.pi * i / 16
        sn, cs = math.sin(p), math.cos(p)
        keys.append((i * 2, dict(fl=26 * sn, hr=26 * sn, fr=-26 * sn, hl=-26 * sn,
                                 kfl=40 * max(0, cs), khr=40 * max(0, cs), kfr=40 * max(0, -cs), khl=40 * max(0, -cs),
                                 lean=2 + 2 * math.sin(2 * p), head=-2 - 2 * math.sin(2 * p), tail=-8, tailz=14 * sn,
                                 hz=-.01 + .015 * math.cos(2 * p), jaw=2)))
    hold("walk", keys, "LINEAR")

    hold("pounce", [  # 0.9 s crouch, leap, land
        (0, {}),
        (6, dict(lean=-6, head=14, jaw=6, hy=.1, hz=-.14, fl=-26, fr=-26, hl=24, hr=24, khl=50, khr=50, tail=-6)),
        (10, dict(lean=18, head=-6, jaw=36, hy=-.55, hz=.26, fl=52, fr=52, hl=-34, hr=-34, khl=10, khr=10, tail=-20)),
        (15, dict(lean=26, head=10, jaw=40, hy=-.7, hz=.12, fl=34, fr=34, hl=-18, hr=-18, tail=-18)),
        (20, dict(lean=22, head=16, jaw=10, hy=-.5, hz=-.1, fl=40, fr=38, hl=-12, hr=-12, khl=30, khr=30)),
        (27, {}),
    ])

    hold("howl", [  # 2 s: rear the head back, hold, lower
        (0, {}),
        (12, dict(lean=-16, head=-36, jaw=34, hz=.02, fl=-10, fr=-10, hl=6, hr=6, tail=14)),
        (20, dict(lean=-18, head=-42, jaw=38, hz=.03, fl=-10, fr=-10, hl=6, hr=6, tail=16)),
        (42, dict(lean=-18, head=-42, jaw=34, hz=.03, fl=-10, fr=-10, hl=6, hr=6, tail=16)),
        (54, dict(lean=-6, head=-12, jaw=10)),
        (60, {}),
    ])

    hold("hit", [
        (0, {}),
        (2, dict(lean=-16, head=-20, jaw=24, hy=.12, hz=-.03, fl=-12, fr=-12, hl=10, hr=10, tailz=0, tail=14)),
        (5, dict(lean=-6, head=-8, jaw=8, hy=.05, tail=6)),
        (9, {}),
    ])

    lying = dict(roll=90, hz=-.42, hy=.0, lean=-4, head=-8, jaw=14, fl=18, fr=26, hl=-14, hr=-22, kfl=30, kfr=40,
                 khl=34, khr=26, tail=-10, tailz=8)
    hold("death", [
        (0, {}),
        (4, dict(lean=-14, head=-18, jaw=26, hy=.08, hz=-.03, fl=-10, fr=-10, tail=10)),
        (12, dict(lean=-10, head=-14, jaw=20, hz=-.2, roll=40, kfl=45, kfr=50, khl=45, khr=40, hy=.1)),
        (22, dict(lying, roll=95, hz=-.43)),
        (28, dict(lying)),
        (36, dict(lying, jaw=10)),
    ])
