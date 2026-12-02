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
