"""prop_ruin_wall: broken stone wall; footprint 6.0 x 1.0 m (X x Y) to match the region box collision at scale 1."""
import random

from hae import common as c
from hae import settlement_kit as K

c.reset_scene()
rng = random.Random(7)
mb = c.MeshBuilder()
mb.bevel_boxes = False
LEN, DEPTH = 6.0, 0.94
ROWS = [(0.0, 0.5), (0.5, 0.5), (1.0, 0.5), (1.5, 0.5), (2.0, 0.5)]
HEIGHT = [2.5, 2.5, 2.0, 1.5, 1.0, 1.0, 2.0, 2.5, 1.5, 0.5, 0.5, 1.0]
STONES = K.STONE
x = -LEN / 2
col = 0
while x < LEN / 2 - 0.05:
    w = min(rng.uniform(0.45, 0.9), LEN / 2 - x)
    top = HEIGHT[col % len(HEIGHT)] if col < 12 else 1.0
    if x + w > LEN / 2 - .1:
        w = LEN / 2 - x
    for row, (z0, hh) in enumerate(ROWS):
        if z0 >= top:
            continue
        off = 0.0 if row % 2 else 0.18
        mb.box((x + w / 2 + off * 0, 0, z0 + hh / 2 - 0.005), (w - 0.03, DEPTH - rng.uniform(0, 0.1), hh - 0.03),
               rng.choice(STONES), taper=0.025 if z0 + hh >= top else 0.0)
    x += w
    col += 1
mb.box((-LEN / 2 - 0.0 + 0.55, 0.0, 0.05), (0.7, 0.8, 0.1), "#7E7566")
mb.box((0.9, 0.0, 0.2), (0.6, 0.55, 0.4), "#8A8070", taper=0.03, yaw=20)
for _ in range(7):
    rx = rng.uniform(-2.8, 2.8)
    mb.box((rx, rng.choice((-0.36, 0.36)), 0.1), (rng.uniform(0.25, 0.45), rng.uniform(0.2, 0.28), 0.2), rng.choice(STONES), taper=0.03, yaw=rng.uniform(0, 90))
for rx in (-2.2, -0.4, 1.4, 2.6):
    mb.box((rx, rng.uniform(-0.2, 0.2), 0.04), (0.5, 0.5, 0.08), rng.choice(K.MOSS), taper=0.04, yaw=rng.uniform(0, 90))
c.finish_static(mb, "prop_ruin_wall", 1024, 12.0, wear=("ruin", {"moss": 0.35}), pbr="full")
