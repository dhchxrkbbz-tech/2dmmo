"""humanoid_base: 1.85 m stylized male-neutral human, shared rig, 7 animations (ART-003)."""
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
mb.tube(*h.TORSO_P, h.TORSO_ROWS, N + 8, h.TORSO_BONES,
        [(0.2, PANTS), (0.27, BOOT), (0.85, TUNIC), (1.0, SKIN)], 2)
mb.tube((0, 0, 1.50), (0, 0, 1.64), [(0, .08, .08), (1, .075, .075)], 10,
        [(0.0, "UpperChest"), (0.4, "Neck")], SKIN, 2)

# Head.
mb.ellipsoid(h.HEAD_C, h.HEAD_R, 24, 14, [(0, "Head")], SKIN)
mb.tube(*h.HAIR_P, h.HAIR_ROWS, 24, [(0, "Head")], HAIR, 2)
for s in (1, -1):
    mb.ellipsoid((s * .07, -.168, 1.70), (.03, .024, .036), 8, 4, [(0, "Head")], "darkest")
    mb.ellipsoid((s * .173, 0, 1.69), (.024, .036, .048), 8, 4, [(0, "Head")], SKIN)
mb.ellipsoid((0, -.182, 1.66), (.034, .038, .044), 8, 4, [(0, "Head")], SKIN)

for side, s in (("Left", 1), ("Right", -1)):
    # Arm: shoulder to wrist as one tube so the elbow bends smoothly.
    mb.ellipsoid((s * h.SHOULDER_C[0], 0, h.SHOULDER_C[1]), h.SHOULDER_R, 16, 8, [(0, f"{side}UpperArm")], TUNIC)
    mb.tube(*h.arm_p(s), h.ARM_ROWS, N, h.arm_bones(side), [(0.3, TUNIC), (1.0, SKIN)], 3)
    mb.tube(*h.hand_p(s), h.HAND_ROWS, 18, [(0, f"{side}Hand")], SKIN, 2)
    # Leg: hip to ankle, pants above a leather boot cuff.
    lt = lambda z: (0.97 - z) / 0.89
    mb.tube(*h.leg_p(s), h.LEG_ROWS, N, h.leg_bones(side), [(lt(0.29), PANTS), (1.0, BOOT)], 2)
    mb.tube(*h.foot_p(s), h.FOOT_ROWS, 16, h.foot_bones(side), BOOT, 2)

body = mb.to_object("Body")
body.data.materials.append(c.painted_vertex_material("mat_humanoid_base"))
c.finalize(body)
c.smart_uv(body)
c.bake_albedo(body, 1024, wear="body")
body.data.color_attributes.remove(body.data.color_attributes["Col"])

rig = h.make_rig()
c.bind_mesh(body, rig)
bpy.context.view_layer.objects.active = rig


h.animate(rig)

scene.frame_set(0)
print(f"[hae] tris={c.tri_count()}")
c.export_glb(c.parse_out(), "NLA_TRACKS")
