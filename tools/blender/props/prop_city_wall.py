"""prop_city_wall: 4 x 1.2 m crenellated stone city wall segment, 4.2 m tall."""
from hae import architecture as a
from hae import common as c

mb, rng = a.new(42)
x = -2.0
while x < 1.99:
    w = min(rng.uniform(0.7, 1.1), 2.0 - x)
    if 2.0 - x - w < 0.4:
        w = 2.0 - x
    a.block(mb, (x + w / 2, 0, 1.0), (w - 0.03, 1.2, 2.0), rng.choice(a.STONE), taper=0.02)
    a.block(mb, (x + w / 2, 0, 3.0), (w - 0.03, 1.1, 2.0), rng.choice(a.STONE), taper=0.02)
    x += w
a.block(mb, (0, 0, 4.02), (4.0, 1.4, 0.2), "#7E7566")
a.crenellations(mb, rng, -2.0, 2.0, -0.55, 4.12, 0.3, 6, 0.6)
a.crenellations(mb, rng, -2.0, 2.0, 0.55, 4.12, 0.3, 6, 0.6)
c.finish_static(mb, "prop_city_wall", 1024, 10.0)
