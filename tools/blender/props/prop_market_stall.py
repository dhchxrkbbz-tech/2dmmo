"""prop_market_stall: 3.0 x 2.0 m market stall with striped awning; footprint 3.2 x 2.2 m."""
from hae import architecture as a
from hae import common as c

mb, rng = a.new(34)
for sx in (-1, 1):
    a.block(mb, (sx * 1.45, 0.9, 1.15), (0.14, 0.14, 2.3), "#6E4526")
    a.block(mb, (sx * 1.45, -0.9, 0.95), (0.14, 0.14, 1.9), "#6E4526")
a.block(mb, (0, -0.55, 0.45), (2.8, 0.7, 0.9), "#8B5A2B", taper=0.02)
a.block(mb, (0, -0.55, 0.93), (2.95, 0.85, 0.1), "#6E4526")
a.block(mb, (0, 0.9, 1.0), (2.9, 0.1, 1.6), "#7B4A2A")
a.block(mb, (-1.0, 0.45, 0.22), (0.7, 0.7, 0.44), "#8B5A2B", taper=0.02)
for i in range(6):
    col = "#A6402F" if i % 2 == 0 else "#E4D2A8"
    x0, x1 = -1.65 + i * 0.55, -1.65 + (i + 1) * 0.55
    a.obox(mb, ((x0 + x1) / 2, 1.05, 2.32), ((x0 + x1) / 2, -1.2, 1.88), 0.55, 0.07, col, side=(1, 0, 0))
    a.block(mb, ((x0 + x1) / 2, -1.2, 1.78), (0.55, 0.06, 0.18), col, taper=0.02)
for x, col in ((-1.0, "#C8402E"), (-0.45, "#D9A441"), (0.1, "#7DA33B"), (0.65, "#C8402E")):
    mb.ellipsoid((x, -0.55, 1.1), (0.2, 0.2, 0.16), 8, 4, a.B, [(1.0, col)])
a.block(mb, (1.05, -0.55, 1.12), (0.5, 0.4, 0.14), "#F4EAD5", taper=0.03)
c.finish_static(mb, "prop_market_stall", 1024, 10.0, pbr="full")
