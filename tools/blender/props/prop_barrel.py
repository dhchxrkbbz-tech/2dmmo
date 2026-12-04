"""prop_barrel: 0.95 m oak barrel with iron hoops, footprint radius 0.46 m."""
from hae import architecture as a
from hae import common as c

mb, rng = a.new(32)
a.tube(mb, (0, 0, 0), (0, 0, 0.95), [(0, .36, .36), (.15, .42, .42), (.5, .47, .47), (.85, .42, .42), (1, .36, .36)],
       14, [(1.0, "#8B5A2B")], 2)
a.tube(mb, (0, 0, 0.9), (0, 0, 0.97), [(0, .33, .33), (1, .31, .31)], 14, "#6E4526")
for t in (0.17, 0.4, 0.62, 0.83):
    r = 0.36 + 0.11 * (1 - abs(t - 0.5) * 2) ** 0.7 + 0.01
    a.tube(mb, (0, 0, 0.95 * t - 0.03), (0, 0, 0.95 * t + 0.03), [(0, r + 0.015, r + 0.015), (1, r + 0.015, r + 0.015)],
           14, a.IRON)
c.finish_static(mb, "prop_barrel", 512, 12.0, pbr="full")
