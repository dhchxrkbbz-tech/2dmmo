"""prop_tower_round: round stone tower, radius 1.95 at the base tapering to 1.62 at z = 6.2 (effective 1.8 at wall height),
9.5 m tall with a conical tiled roof; door on the -Y side. Pairs with prop_city_wall (see its docstring)."""
import math

from hae import architecture as a
from hae import common as c

mb, rng = a.new(41)
a.tube(mb, (0, 0, 0), (0, 0, 6.2),
       [(0, 1.95, 1.95), (.05, 1.85, 1.85), (.6, 1.72, 1.72), (1, 1.62, 1.62)], 18,
       [(0.2, "#8A8070"), (0.55, "#9C9182"), (1.0, "#A89E8E")], 3)
for z, r in ((1.9, 1.78), (3.9, 1.7)):
    a.tube(mb, (0, 0, z), (0, 0, z + 0.18), [(0, r + .08, r + .08), (1, r + .08, r + .08)], 18, "#7E7566")
a.tube(mb, (0, 0, 6.1), (0, 0, 6.5), [(0, 1.62, 1.62), (.5, 1.95, 1.95), (1, 2.0, 2.0)], 18, "#8A8070")
a.tube(mb, (0, 0, 6.4), (0, 0, 6.5), [(0, 1.7, 1.7), (1, 1.7, 1.7)], 18, "#54331C")
a.tube(mb, (0, 0, 6.5), (0, 0, 9.5),
       [(0, 2.6, 2.6), (.1, 2.35, 2.35), (.4, 1.6, 1.6), (.8, .6, .6), (1, 0, 0)], 18,
       [(0.3, "#94362A"), (0.7, "#A6402F"), (1.0, "#B24A36")], 3)
a.tube(mb, (0, 0, 9.4), (0, 0, 10.2), [(0, .08, .08), (1, .04, .04)], 6, "#D9A441")
for ang, z in ((0, 4.8), (120, 3.2), (240, 5.0)):
    r = 1.62
    x, y = r * math.cos(math.radians(ang - 90)), r * math.sin(math.radians(ang - 90))
    a.block(mb, (x, y, z), (0.5, 0.3, 0.8), "#2B3A4A", taper=0.04, yaw=ang)
    a.block(mb, (x * 1.03, y * 1.03, z - 0.45), (0.7, 0.34, 0.1), "#54331C", yaw=ang)
a.block(mb, (0, -1.72, 0.9), (1.0, 0.3, 1.7), "#7B4A2A", taper=0.03)
a.block(mb, (0, -1.8, 0.95), (1.3, 0.22, 1.9), "#7E7566", taper=0.05)
c.finish_static(mb, "prop_tower_round", 2048, 10.0, pbr="full")
