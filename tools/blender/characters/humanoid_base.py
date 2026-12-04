"""humanoid_base: 1.85 m heroic stylized human (~7.4 heads, V-taper), shared rig, 7 animations (ART-003)."""
import math

import bpy

from hae import common as c
from hae import humanoid as h
from hae import human_parts as hp

PANTS, TUNIC, SKIN, BOOT, HAIR = "#6E5338", "cloth_blue", hp.SKIN, "#6B4426", "#3B2A20"
BELT, BUCKLE = "#5A3A22", "#C9A24A"
N = 20

c.reset_scene()
scene = bpy.context.scene
scene.frame_start = 0

mb = c.MeshBuilder()


# Torso: pelvis to shoulders (V-taper), blended through Hips/Spine/Chest/UpperChest.
t = lambda z: (z - h.TORSO_Z0) / (h.TORSO_Z1 - h.TORSO_Z0)
mb.tube(*h.TORSO_P, h.TORSO_ROWS, N, h.TORSO_BONES, [(t(1.0), PANTS), (t(1.58), TUNIC), (1.0, "#1F3F5C")], 1)
mb.tube((0, 0, 1.0), (0, 0, 1.075), [(0, .208, .15), (1, .178, .143)], N, [(0, "Hips"), (1, "Spine")], BELT, 1)
mb.tube((0, -.15, 1.018), (0, -.15, 1.062), [(0, 0, 0), (.15, .022, .007), (.85, .022, .007), (1, 0, 0)], 8, [(0, "Hips")], BUCKLE)
mb.tube((0, .006, 1.572), (0, .006, 1.608), [(0, .084, .08), (1, .066, .064)], 14, [(0, "UpperChest")], "#1F3F5C", 1)
mb.tube(*h.NECK_P, h.NECK_ROWS, 12, [(0.0, "UpperChest"), (0.3, "Neck"), (0.6, "Head")], SKIN, 2)

# Head: sculpted skull and painted face, hair volume.
hp.build_head(mb)
hp.build_hair(mb)

# Pelvis: crotch patch and glutes so the legs never open a gap.
mb.ellipsoid((0, 0.0, 0.875), (.115, .1, .075), 12, 5, [(0, "Hips")], PANTS)
for s in (1, -1):
    mb.ellipsoid((s * .085, .062, .93), (.105, .095, .1), 10, 5, [(0, "Hips")], PANTS)

CUFF = "#1F3F5C"
CAP = .05


def arm_tube(side, s):
    """Sleeve tube from a rounded deltoid cap (CAP metres behind the shoulder joint) to the wrist."""
    sh, wr = h.arm_p(s)
    d = [(b - a) for a, b in zip(sh, wr)]
    ln = math.sqrt(sum(x * x for x in d))
    p0 = tuple(a - x / ln * CAP for a, x in zip(sh, d))
    ln2 = ln + CAP
    tt = lambda t: (CAP + t * ln) / ln2
    rows = [(0, 0, 0), (.012 / ln2, .046, .05), (.028 / ln2, .064, .069)] + [(tt(r[0]), r[1], r[2]) for r in h.ARM_ROWS]
    rows[3] = (CAP / ln2, .071, .076)
    bones = [(tt(t), b) for t, b in h.arm_bones(side)]
    mb.tube(p0, wr, rows, 10, bones, [(tt(.8), TUNIC), (tt(.9), CUFF), (1.0, SKIN)], 1)


for side, s in (("Left", 1), ("Right", -1)):
    # Fitted long sleeve with a deltoid cap, elbow folds, cuff, then the hand.
    arm_tube(side, s)
    hp.build_hand(mb, side, s)
    # Leg: hip to boot cuff in pants, leather boot below.
    lt = lambda z: (h.LEG_Z0 - z) / (h.LEG_Z0 - h.LEG_Z1)
    mb.tube(*h.leg_p(s), h.LEG_ROWS, 12, h.leg_bones(side), [(lt(0.46), PANTS), (1.0, BOOT)], 1)
    hp.build_boot(mb, side, s)

hp.paint(mb, TUNIC, PANTS, BOOT)
body = mb.to_object("Body")
body.data.materials.append(c.painted_vertex_material("mat_humanoid_base"))
c.finalize(body)
c.smart_uv(body)
c.bake_albedo(body, 1024, ao=0.55, wear="body", island=0.15, pbr="full")
body.data.color_attributes.remove(body.data.color_attributes["Col"])

rig = h.make_rig()
c.bind_mesh(body, rig)
bpy.context.view_layer.objects.active = rig


h.animate(rig)

scene.frame_set(0)
print(f"[hae] tris={c.tri_count()}")
c.export_glb(c.parse_out(), "NLA_TRACKS")
