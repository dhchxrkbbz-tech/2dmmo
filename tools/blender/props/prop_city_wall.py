"""prop_city_wall: crenellated stone city wall segment, 4.2 m tall to the merlon tops, 1.2 m thick (Y).
Wall body 4.0 m along X (x = -2..2) plus 0.35 m end caps each side (total 4.7 m, x = -2.35..2.35) that sink into
the towers: prop_tower_round has radius 1.95 at the base and 1.62 at the wall top (effective 1.8), so towers whose
centres are 4.0 + 2 x 1.8 = 7.6 m apart leave no visible gap (caps overlap >= 0.1 m at the 1.2 m wide end)."""
from hae import architecture as a
from hae import common as c

mb, rng = a.new(42)
a.courses(mb, rng, -2.35, 2.35, 0.0, 4.0, 1.2, 0.5)
a.block(mb, (0, 0, 4.02), (4.7, 1.4, 0.2), "#7E7566")
a.crenellations(mb, rng, -2.35, 2.35, -0.55, 4.12, 0.3, 7, 0.6)
a.crenellations(mb, rng, -2.35, 2.35, 0.55, 4.12, 0.3, 7, 0.6)
c.finish_static(mb, "prop_city_wall", 2048, 10.0, pbr="full")
