"""weapon_shield_wood: 0.7 m round wooden shield. Origin = attach point on the back, face outward along +Z."""
from hae import common as c

c.reset_scene()
mb = c.MeshBuilder()
B = [(0, "x")]
r = 0.35
mb.tube((0, 0, 0.0), (0, 0, 0.1),
        [(0, r * .86, r * .86), (.12, r, r), (.3, r, r), (.6, r * .94, r * .94), (.85, r * .5, r * .5), (1, 0, 0)],
        22, B, [(0.3, "metal_shadow"), (0.62, "wood"), (1.0, "#A8703A")], 1)
mb.ellipsoid((0, 0, 0.1), (.1, .1, .06), 16, 8, B, "gold")
mb.tube((0, 0, 0.0), (0, 0, 0.1), [(0, .02, .02), (1, .02, .02)], 6, B, "leather")
mb.tube((0, -.17, -0.03), (0, .17, -0.03), [(0, .03, .018), (.5, .04, .022), (1, .03, .018)], 8, B, "leather", 2)
mb.tube((-.17, 0, 0.0), (.17, 0, 0.0), [(0, .02, .012), (1, .02, .012)], 6, B, "metal_shadow")
c.finish_static(mb, "weapon_shield_wood")
