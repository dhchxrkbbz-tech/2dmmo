"""humanoid_base: 1.85 m stylized male-neutral human, shared rig, 7 animations (ART-003)."""
import math

import bpy

from hae import common as c
from hae import humanoid as h

PANTS, TUNIC, SKIN, BOOT, HAIR = "#6E5338", "cloth_blue", "skin_mid", "leather", "#3B2A20"
N = 20

c.reset_scene()
scene = bpy.context.scene
scene.frame_start = 0

mb = c.MeshBuilder()


# Torso: pelvis to shoulders, blended through Hips/Spine/Chest/UpperChest.
torso = [(0.90, 0, 0), (0.93, .13, .10), (1.00, .18, .12), (1.10, .17, .12), (1.20, .19, .13),
         (1.32, .25, .15), (1.44, .27, .15), (1.52, .20, .12), (1.57, .09, .07), (1.60, 0, 0)]
tz = lambda z: (z - 0.90) / 0.70
mb.tube((0, 0, 0.90), (0, 0, 1.60), [((z - 0.90) / 0.70, rx, ry) for z, rx, ry in torso], N + 8,
        [(tz(0.95), "Hips"), (tz(1.12), "Spine"), (tz(1.30), "Chest"), (tz(1.45), "UpperChest")],
        [(0.2, PANTS), (0.27, BOOT), (0.85, TUNIC), (1.0, SKIN)], 2)
mb.tube((0, 0, 1.50), (0, 0, 1.64), [(0, .062, .062), (1, .058, .058)], 10,
        [(0.0, "UpperChest"), (0.4, "Neck")], SKIN, 2)

# Head.
mb.ellipsoid((0, 0, 1.70), (.14, .15, .155), 24, 14, [(0, "Head")], SKIN)
mb.tube((0, .03, 1.68), (0, .03, 1.86),
        [(0, .152, .17), (.25, .155, .18), (.5, .148, .175), (.75, .115, .13), (.92, .06, .07), (1, 0, 0)],
        24, [(0, "Head")], HAIR, 2)
for s in (1, -1):
    mb.ellipsoid((s * .058, -.138, 1.715), (.022, .02, .026), 8, 4, [(0, "Head")], "darkest")
    mb.ellipsoid((s * .142, 0, 1.70), (.02, .03, .04), 8, 4, [(0, "Head")], SKIN)
mb.ellipsoid((0, -.15, 1.68), (.025, .03, .035), 8, 4, [(0, "Head")], SKIN)

for side, s in (("Left", 1), ("Right", -1)):
    # Arm: shoulder to wrist as one tube so the elbow bends smoothly.
    mb.ellipsoid((s * 0.215, 0, 1.47), (.1, .095, .1), 16, 8, [(0, f"{side}UpperArm")], TUNIC)
    mb.tube((s * 0.2, 0, 1.48), (s * 0.61, 0, 1.07),
            [(0, .075, .075), (.2, .078, .078), (.45, .064, .064), (.55, .06, .06), (.8, .055, .055), (1, .048, .048)],
            N, [(0.44, f"{side}UpperArm"), (0.58, f"{side}LowerArm")], [(0.3, TUNIC), (1.0, SKIN)], 3)
    mb.tube((s * 0.60, 0, 1.08), (s * 0.725, 0, 0.955),
            [(0, .042, .05), (.25, .042, .058), (.65, .036, .062), (.9, .026, .045), (1, 0, 0)],
            16, [(0, f"{side}Hand")], SKIN, 2)
    # Leg: hip to ankle, pants above a leather boot cuff.
    leg = [(0.97, .105, .105), (0.75, .095, .095), (0.52, .082, .082), (0.40, .068, .068),
           (0.30, .066, .066), (0.28, .08, .08), (0.14, .072, .072), (0.08, .07, .07)]
    lt = lambda z: (0.97 - z) / 0.89
    mb.tube((s * 0.11, 0, 0.97), (s * 0.11, 0, 0.08), [(lt(z), rx, ry) for z, rx, ry in leg], N,
            [(lt(0.58), f"{side}UpperLeg"), (lt(0.46), f"{side}LowerLeg")],
            [(lt(0.29), PANTS), (1.0, BOOT)], 2)
    mb.tube((s * 0.11, 0.09, 0.058), (s * 0.11, -0.28, 0.04),
            [(0, .045, .05), (.15, .055, .062), (.55, .05, .07), (.85, .04, .06), (1, .025, .04)],
            16, [(0.6, f"{side}Foot"), (0.75, f"{side}Toes")], BOOT, 2)

body = mb.to_object("Body")
body.data.materials.append(c.painted_vertex_material("mat_humanoid_base"))
c.finalize(body)
c.smart_uv(body)
c.bake_albedo(body, 1024)
body.data.color_attributes.remove(body.data.color_attributes["Col"])

rig = h.make_rig()
c.bind_mesh(body, rig)
bpy.context.view_layer.objects.active = rig


def hold(clip_name, keys, interpolation="BEZIER"):
    clip = c.Clip(rig, clip_name, interpolation)
    for frame, kw in keys:
        rot, loc = h.pose(**kw)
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

scene.frame_set(0)
print(f"[hae] tris={c.tri_count()}")
c.export_glb(c.parse_out(), "NLA_TRACKS")
