"""terrain_grass_02: 4 x 4 m tileable lush meadow tile: darker clumps, light patches, tiny flower specks."""
import numpy as np

from hae import common as c
from hae import terrain as t

c.reset_scene()
rng = np.random.default_rng(23)
tone = 0.5 + 0.55 * t.periodic_noise(rng, [(2, 0.3), (4, 0.5), (10, 0.5), (24, 0.35)], waves=12)
img = t.ramp(tone, ["#3F7330", "#5C8A33", "#78A83F", "#A9BC4E"])
img = t.soft_dabs(img, rng, 6000, 3.0, 0.09)
img = t.soft_dabs(img, rng, 700, 10.0, 0.07)
for _ in range(260):
    px, py = rng.integers(0, t.SIZE, 2)
    col = np.array(c.rgba(rng.choice(["#F2D04A", "#FFF4E0", "#D86A9A", "#B58CFF"]))[:3])
    for k in range(9):
        dx, dy = rng.integers(-3, 4, 2)
        t.wrap_pixel(img, px + dx, py + dy, 1.0)
        img[(py + dy) % t.SIZE, (px + dx) % t.SIZE] = col * rng.uniform(0.85, 1.0)
t.write_tile("terrain_grass_02", img)
