"""weapon_bow_wood: 1.3 m shortbow. Origin = grip, limbs along +Z, string side toward Blender +Y (Godot -Z)."""
import math

from hae import common as c

c.reset_scene()
mb = c.MeshBuilder()
B = [(0, "x")]
SEG, HALF, BULGE = 8, 0.65, 0.16


def pt(sign, k):
    t = k / SEG
    return (0.0, BULGE - BULGE * math.cos(t * math.pi / 2) ** 1.5 + 0.1 * t ** 3, sign * HALF * t)


for sign in (1, -1):
    for k in range(SEG):
        t = k / SEG
        r0, r1 = .026 - .014 * t, .026 - .014 * (t + 1 / SEG)
        mb.tube(pt(sign, k), pt(sign, k + 1), [(0, r0, r0), (1, r1, r1)], 6, B, "wood" if t > .15 else "leather")
tip_top, tip_bot = pt(1, SEG), pt(-1, SEG)
mb.tube(tip_bot, tip_top, [(0, .006, .006), (1, .006, .006)], 4, B, "#D8C9A0")
mb.tube((0, -.02, -0.07), (0, -.02, 0.07), [(0, .03, .03), (.5, .034, .034), (1, .03, .03)], 8, B,
        "leather", 2)
c.finish_static(mb, "weapon_bow_wood")
