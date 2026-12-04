"""prop_well: stone well with a small roof; footprint circle radius 1.3 m."""
from hae import architecture as a
from hae import common as c

mb, rng = a.new(35)
a.stone_ring(mb, rng, 0.95, 14, (0.62, 0.42, 0.9), 0.45)
a.tube(mb, (0, 0, 0.2), (0, 0, 0.75), [(0, .8, .8), (1, .8, .8)], 16, "#26323A")
for sy in (-1, 1):
    a.block(mb, (0, sy * 1.15, 1.2), (0.16, 0.16, 2.4), "#6E4526")
a.obox(mb, (0, -1.15, 2.3), (0, 1.15, 2.3), 0.16, 0.16, "#54331C", side=(1, 0, 0))
a.tube(mb, (0, -0.3, 2.3), (0, 0.3, 2.3), [(0, .12, .12), (1, .12, .12)], 8, "#8B5A2B")
a.block(mb, (0, 0.25, 1.65), (0.04, 0.04, 1.2), "#C9B27C")
a.block(mb, (0, 0.25, 1.0), (0.3, 0.3, 0.26), "#7B4A2A", taper=0.03)
for sx in (-1, 1):
    a.obox(mb, (sx * 1.3, 0, 2.45), (sx * 0.05, 0, 3.25), 2.9, 0.14, "#A6402F", side=(0, 1, 0))
a.block(mb, (0, 0, 3.3), (0.2, 2.95, 0.18), "#7E2D22")
c.finish_static(mb, "prop_well", 1024, 10.0, pbr="full")
