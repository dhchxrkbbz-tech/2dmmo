"""prop_city_gate: 12 x 3 m gatehouse, 4 m wide arched passage (walkable); collision = two 4 x 3 m tower boxes."""
from hae import architecture as a
from hae import common as c

mb, rng = a.new(43)
for sx in (-1, 1):
    cx = sx * 4.0
    for k in range(4):
        x = cx - 2.0
        while x < cx + 1.99:
            w = min(rng.uniform(0.9, 1.4), cx + 2.0 - x)
            if cx + 2.0 - x - w < 0.5:
                w = cx + 2.0 - x
            a.block(mb, (x + w / 2, 0, 2.0 * k + 1.0), (w - 0.03, 3.0 - 0.1 * k, 1.98), rng.choice(a.STONE), taper=0.02)
            x += w
    a.block(mb, (cx, 0, 8.1), (4.4, 3.4, 0.3), "#7E7566")
    a.crenellations(mb, rng, cx - 2.2, cx + 2.2, -1.55, 8.25, 0.4, 6, 0.7)
    a.crenellations(mb, rng, cx - 2.2, cx + 2.2, 1.55, 8.25, 0.4, 6, 0.7)
    a.block(mb, (cx, -1.35, 5.0), (0.5, 0.2, 1.0), "#2B3A4A", taper=0.04)
    a.block(mb, (cx, -1.4, 4.4), (0.8, 0.3, 0.1), "#54331C")
    a.block(mb, (cx, -1.45, 0.9), (1.0, 0.1, 1.8), "#7B4A2A", taper=0.03)
a.arch(mb, rng, 3.2, 2.0, 0.8, 3.0, 11)
a.block(mb, (0, 0, 6.8), (5.6, 3.0, 1.6), "#8A8070", taper=0.02)
a.block(mb, (0, 0, 7.75), (4.6, 3.4, 0.3), "#7E7566")
for sx in (-1, 1):
    a.block(mb, (sx * 1.3, -1.58, 5.9), (0.9, 0.06, 1.6), "#A6402F")
    a.block(mb, (sx * 1.3, -1.62, 5.05), (0.9, 0.06, 0.12), "#D9A441")
c.finish_static(mb, "prop_city_gate", 1024, 10.0)
