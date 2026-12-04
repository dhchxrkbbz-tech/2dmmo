"""prop_lantern_post: 3.2 m street lantern on a stone foot, footprint radius 0.3 m."""
from hae import architecture as a
from hae import common as c

mb, rng = a.new(33)
a.block(mb, (0, 0, 0.2), (0.56, 0.56, 0.4), "#9C9182", taper=0.06)
a.tube(mb, (0, 0, 0.35), (0, 0, 3.1), [(0, .13, .13), (.08, .1, .1), (1, .07, .07)], 10, "#54331C")
a.obox(mb, (0, 0, 2.95), (0.75, 0, 2.95), 0.1, 0.1, "#54331C", side=(0, 1, 0))
a.obox(mb, (0, 0, 2.3), (0.7, 0, 2.9), 0.07, 0.07, "#54331C", side=(0, 1, 0))
a.block(mb, (0.75, 0, 2.87), (0.12, 0.12, 0.1), a.IRON)
a.block(mb, (0.75, 0, 2.55), (0.34, 0.34, 0.46), "#F6D27A", taper=0.03)
for sx in (-1, 1):
    for sy in (-1, 1):
        a.block(mb, (0.75 + sx * 0.16, sy * 0.16, 2.55), (0.05, 0.05, 0.5), a.IRON)
a.block(mb, (0.75, 0, 2.31), (0.4, 0.4, 0.06), a.IRON)
a.obox(mb, (0.75, 0, 2.86), (0.75, 0, 2.74), 0.46, 0.46, a.IRON, side=(1, 0, 0), taper=0.1)
c.finish_static(mb, "prop_lantern_post", 512, 12.0, pbr="full")
