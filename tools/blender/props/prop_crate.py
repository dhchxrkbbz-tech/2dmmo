"""prop_crate: 0.9 m wooden crate, footprint 0.9 x 0.9 m."""
from hae import architecture as a
from hae import common as c

mb, rng = a.new(31, bevel=True)
a.block(mb, (0, 0, 0.45), (0.84, 0.84, 0.84), "#8B5A2B", taper=0.01)
for sx in (-1, 1):
    for sy in (-1, 1):
        a.block(mb, (sx * 0.4, sy * 0.4, 0.45), (0.12, 0.12, 0.9), "#6E4526")
for z in (0.06, 0.84):
    a.block(mb, (0, 0, z), (0.9, 0.9, 0.12), "#7B4A2A")
for sy in (-1, 1):
    a.obox(mb, (-0.36, sy * 0.44, 0.14), (0.36, sy * 0.44, 0.76), 0.1, 0.05, "#6E4526", side=(0, 0, 1))
    a.obox(mb, (sy * 0.44, -0.36, 0.14), (sy * 0.44, 0.36, 0.76), 0.1, 0.05, "#6E4526", side=(0, 0, 1))
c.finish_static(mb, "prop_crate", 512, 12.0, pbr="full")
