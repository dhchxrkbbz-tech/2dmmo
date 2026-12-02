"""terrain_grass_01: 4 x 4 m tileable grass tile (periodic procedural albedo, 1024 px). Soft low-contrast
patches and isotropic dabs only, so the repeated tile never reads as stripes."""
import numpy as np

from hae import common as c
from hae import terrain as t

c.reset_scene()
rng = np.random.default_rng(11)
tone = 0.5 + 0.55 * t.periodic_noise(rng, [(2, 0.3), (5, 0.45), (12, 0.45), (28, 0.3)], waves=12)
img = t.ramp(tone, ["#5C8A33", "#6E9A3D", "#86A745", "#A7B54A"])
img = t.soft_dabs(img, rng, 5000, 3.0, 0.07)
img = t.soft_dabs(img, rng, 900, 9.0, 0.05)
t.write_tile("terrain_grass_01", img)
