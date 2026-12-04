"""mob_skeleton_warrior: bony stylized skeleton on the shared humanoid rig, 7 animations (ART-004)."""
import math

import bpy

from hae import common as c
from hae import humanoid as h

BONE, SHADOW, DARK, EYE = "#E3D5B0", "#A89A78", "darkest", "#E0A030"
N = 12

c.reset_scene()
scene = bpy.context.scene
scene.frame_start = 0
mb = c.MeshBuilder()


def joint(centre, r, bone, color=BONE):
    mb.ellipsoid(centre, (r, r, r), N, 6, [(0, bone)], color)


# Pelvis and spine column.
mb.tube((0, 0, 0.92), (0, 0, 1.06), [(0, .12, .08), (.5, .2, .1), (1, .15, .09)], N + 4, [(0, "Hips")], BONE, 2)
mb.tube((0, 0.03, 1.02), (0, 0.03, 1.54),
        [(0, .05, .05), (.5, .04, .04), (1, .05, .05)], 10,
        [(0.0, "Hips"), (0.3, "Spine"), (0.6, "Chest"), (1.0, "UpperChest")], SHADOW, 6)

# Ribcage: six flattened rings plus a breastbone.
for i, z in enumerate((1.18, 1.25, 1.32, 1.39, 1.46)):
    w = (.17, .21, .24, .26, .24)[i]
    bone = "Spine" if i == 0 else ("Chest" if i < 3 else "UpperChest")
    ry = w * .62
    for sx in (1, -1):
        prev = None
        for k in range(6):
            th = .2 + (2.85 - .2) * k / 5
            pt = (sx * w * math.sin(th), .0 - ry * math.cos(th), z - .03 * math.sin(th * .5))
            if prev:
                rr = .016 + .012 * math.sin(math.pi * k / 5)
                mb.tube(prev, pt, [(0, rr, rr), (1, rr, rr)], 5, [(0, bone)], BONE if k < 4 else SHADOW)
            prev = pt
mb.tube((0, -.13, 1.20), (0, -.15, 1.48), [(0, .03, .02), (.5, .04, .025), (1, .03, .02)], 8,
        [(0, "Chest"), (1, "UpperChest")], BONE, 2)
mb.tube((-.22, 0, 1.51), (.22, 0, 1.51), [(0, .035, .035), (.5, .04, .04), (1, .035, .035)], 8,
        [(0, "UpperChest")], BONE, 2)

# Neck and skull.
mb.tube((0, 0, 1.50), (0, 0, 1.64), [(0, .04, .04), (1, .035, .035)], 8, [(0, "Neck")], SHADOW, 2)
mb.ellipsoid((0, 0.01, 1.73), (.175, .185, .185), 20, 10, [(0, "Head")], BONE)
mb.ellipsoid((0, -.07, 1.61), (.11, .11, .055), 16, 6, [(0, "Head")], SHADOW)
for s in (1, -1):
    mb.ellipsoid((s * .07, -.145, 1.75), (.052, .04, .06), 12, 6, [(0, "Head")], DARK)
    mb.ellipsoid((s * .07, -.17, 1.75), (.018, .012, .022), 8, 4, [(0, "Head")], EYE)
mb.ellipsoid((0, -.17, 1.69), (.022, .02, .04), 8, 4, [(0, "Head")], DARK)

for side, s in (("Left", 1), ("Right", -1)):
    joint((s * .22, 0, 1.49), .1, f"{side}UpperArm")
    mb.tube((s * 0.22, 0, 1.47), (s * 0.61, 0, 1.07),
            [(0, .05, .05), (.3, .036, .036), (.44, .034, .034), (.5, .05, .05), (.56, .036, .036),
             (.8, .032, .032), (1, .042, .042)],
            N, [(0.44, f"{side}UpperArm"), (0.58, f"{side}LowerArm")], [(0.5, BONE), (1.0, SHADOW)], 2)
    joint((s * .412, 0, 1.268), .062, f"{side}LowerArm")
    mb.tube((s * 0.60, 0, 1.08), (s * 0.715, 0, 0.965),
            [(0, .062, .045), (.3, .078, .04), (.7, .07, .035), (1, 0, 0)], 12, [(0, f"{side}Hand")], BONE, 2)
    for k in (-1, 0, 1):
        mb.tube((s * (0.67 + k * .02), k * .035, 1.01), (s * (0.74 + k * .02), k * .035, 0.93),
                [(0, .014, .014), (1, .008, .008)], 6, [(0, f"{side}Hand")], BONE)
    # Pelvis joint, thigh, shin.
    joint((s * .11, 0, .95), .09, f"{side}UpperLeg")
    leg = [(0.95, .055, .055), (0.82, .042, .042), (0.56, .042, .042), (0.52, .066, .066), (0.48, .042, .042),
           (0.20, .038, .038), (0.12, .06, .06)]
    lt = lambda z: (0.95 - z) / 0.85
    mb.tube((s * 0.11, 0, 0.95), (s * 0.11, 0, 0.10), [(lt(z), rx, ry) for z, rx, ry in leg], N,
            [(lt(0.56), f"{side}UpperLeg"), (lt(0.48), f"{side}LowerLeg")], [(0.55, BONE), (1.0, SHADOW)], 3)
    mb.tube((s * 0.11, 0.07, 0.06), (s * 0.11, -0.30, 0.04),
            [(0, .06, .06), (.2, .072, .072), (.65, .062, .072), (.9, .042, .055), (1, .025, .035)],
            12, [(0.6, f"{side}Foot"), (0.75, f"{side}Toes")], BONE, 2)

body = mb.to_object("Body")
body.data.materials.append(c.painted_vertex_material("mat_mob_skeleton_warrior"))
c.finalize(body)
c.smart_uv(body)
c.bake_albedo(body, 1024, wear="bone", pbr="full")
body.data.color_attributes.remove(body.data.color_attributes["Col"])

rig = h.make_rig()
c.bind_mesh(body, rig)
bpy.context.view_layer.objects.active = rig
h.animate(rig)

scene.frame_set(0)
print(f"[hae] tris={c.tri_count()}")
c.export_glb(c.parse_out(), "NLA_TRACKS")
