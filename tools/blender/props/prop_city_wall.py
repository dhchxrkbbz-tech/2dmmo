"""prop_city_wall: 4 x 1.2 m crenellated stone city wall segment, 4.2 m tall."""
from hae import architecture as a
from hae import common as c

mb, rng = a.new(42)
a.courses(mb, rng, -2.0, 2.0, 0.0, 4.0, 1.2, 0.5)
a.block(mb, (0, 0, 4.02), (4.0, 1.4, 0.2), "#7E7566")
a.crenellations(mb, rng, -2.0, 2.0, -0.55, 4.12, 0.3, 6, 0.6)
a.crenellations(mb, rng, -2.0, 2.0, 0.55, 4.12, 0.3, 6, 0.6)
c.finish_static(mb, "prop_city_wall", 2048, 10.0, pbr="full")
