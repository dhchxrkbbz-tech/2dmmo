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
torso = [(0.90, 0, 0), (0.93, .15, .12), (1.00, .22, .15), (1.10, .21, .15), (1.20, .23, .16),
         (1.32, .30, .18), (1.44, .34, .19), (1.52, .25, .15), (1.57, .12, .09), (1.60, 0, 0)]
tz = lambda z: (z - 0.90) / 0.70
mb.tube((0, 0, 0.90), (0, 0, 1.60), [((z - 0.90) / 0.70, rx, ry) for z, rx, ry in torso], N + 8,
        [(tz(0.95), "Hips"), (tz(1.12), "Spine"), (tz(1.30), "Chest"), (tz(1.45), "UpperChest")],
        [(0.2, PANTS), (0.27, BOOT), (0.85, TUNIC), (1.0, SKIN)], 2)
mb.tube((0, 0, 1.50), (0, 0, 1.64), [(0, .08, .08), (1, .075, .075)], 10,
        [(0.0, "UpperChest"), (0.4, "Neck")], SKIN, 2)

# Head.
mb.ellipsoid((0, 0, 1.70), (.16, .17, .17), 24, 14, [(0, "Head")], SKIN)
mb.tube((0, .03, 1.67), (0, .03, 1.87),
        [(0, .17, .19), (.25, .175, .2), (.5, .168, .195), (.75, .13, .145), (.92, .07, .08), (1, 0, 0)],
        24, [(0, "Head")], HAIR, 2)
for s in (1, -1):
    mb.ellipsoid((s * .066, -.157, 1.71), (.026, .022, .032), 8, 4, [(0, "Head")], "darkest")
    mb.ellipsoid((s * .162, 0, 1.70), (.022, .033, .045), 8, 4, [(0, "Head")], SKIN)
mb.ellipsoid((0, -.17, 1.67), (.03, .035, .04), 8, 4, [(0, "Head")], SKIN)

for side, s in (("Left", 1), ("Right", -1)):
    # Arm: shoulder to wrist as one tube so the elbow bends smoothly.
    mb.ellipsoid((s * 0.23, 0, 1.47), (.14, .13, .14), 16, 8, [(0, f"{side}UpperArm")], TUNIC)
    mb.tube((s * 0.2, 0, 1.48), (s * 0.61, 0, 1.07),
            [(0, .1, .1), (.2, .1, .1), (.45, .082, .082), (.55, .078, .078), (.8, .07, .07), (1, .06, .06)],
            N, [(0.44, f"{side}UpperArm"), (0.58, f"{side}LowerArm")], [(0.3, TUNIC), (1.0, SKIN)], 3)
    mb.tube((s * 0.60, 0, 1.08), (s * 0.725, 0, 0.955),
            [(0, .06, .07), (.25, .06, .08), (.65, .052, .086), (.9, .038, .06), (1, 0, 0)],
            16, [(0, f"{side}Hand")], SKIN, 2)
    # Leg: hip to ankle, pants above a leather boot cuff.
    leg = [(0.97, .135, .135), (0.75, .125, .125), (0.52, .105, .105), (0.40, .088, .088),
           (0.30, .085, .085), (0.28, .105, .105), (0.14, .095, .095), (0.08, .09, .09)]
    lt = lambda z: (0.97 - z) / 0.89
    mb.tube((s * 0.11, 0, 0.97), (s * 0.11, 0, 0.08), [(lt(z), rx, ry) for z, rx, ry in leg], N,
            [(lt(0.58), f"{side}UpperLeg"), (lt(0.46), f"{side}LowerLeg")],
            [(lt(0.29), PANTS), (1.0, BOOT)], 2)
    mb.tube((s * 0.11, 0.11, 0.07), (s * 0.11, -0.32, 0.05),
            [(0, .06, .065), (.15, .075, .08), (.55, .07, .09), (.85, .055, .075), (1, .035, .05)],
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


h.animate(rig)

scene.frame_set(0)
print(f"[hae] tris={c.tri_count()}")
c.export_glb(c.parse_out(), "NLA_TRACKS")
