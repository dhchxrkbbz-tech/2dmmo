"""weapon_mace_iron: 0.8 m flanged mace. Origin = grip centre, shaft along +Z."""
import math

from hae import common as c

c.reset_scene()
mb = c.MeshBuilder()
B = [(0, "x")]
mb.tube((0, 0, -0.08), (0, 0, 0.56), [(0, .024, .024), (.5, .026, .026), (1, .03, .03)], 10, B,
        [(0.3, "leather"), (1.0, "wood")], 3)
mb.ellipsoid((0, 0, -0.09), (.04, .04, .035), 12, 6, B, "gold")
mb.ellipsoid((0, 0, 0.65), (.095, .095, .105), 14, 8, B, "#A5AAB4")
for i in range(8):
    a = 2 * math.pi * i / 8
    mb.tube((.07 * math.cos(a), .07 * math.sin(a), 0.65), (.17 * math.cos(a), .17 * math.sin(a), 0.65),
            [(0, .035, .045), (1, .0, .0)], 6, B, "metal_shadow")
mb.tube((0, 0, 0.74), (0, 0, 0.83), [(0, .03, .03), (1, 0, 0)], 6, B, "metal_shadow")
mb.tube((0, 0, 0.54), (0, 0, 0.58), [(0, .045, .045), (1, .045, .045)], 10, B, "gold")
c.finish_static(mb, "weapon_mace_iron")
