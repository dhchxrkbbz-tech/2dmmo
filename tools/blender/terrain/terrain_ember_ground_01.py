"""terrain_ember_ground_01: 4 x 4 m tileable basalt / obsidian plates with glowing ember seams."""
import numpy as np

from hae import common as c
from hae import terrain as t

c.reset_scene()
rng = np.random.default_rng(25)
edge, cell = t.voronoi(rng, 8, 0.35)
tone = rng.uniform(0, 1, 64)[cell]
plate = t.ramp(tone * 0.8 + 0.2 * t.periodic_noise(rng, [(4, 1.0), (12, 0.6)]), ["#18161E", "#201D28", "#2C2836", "#3A3644"])
shade = 0.75 + 0.4 * np.clip(edge * 2.0, 0, 1) ** 0.7
img = plate * (shade * (1.0 + 0.1 * t.periodic_noise(rng, [(30, 1.0), (80, 0.8)])))[..., None]
gloss = np.clip((t.periodic_noise(rng, [(5, 1.0), (13, 0.6)]) - 0.4) * 4.0, 0, 1)
img = img + np.array([0.06, 0.06, 0.09]) * gloss[..., None]
seam = np.clip(1.0 - edge * 4.5, 0, 1) * (t.periodic_noise(rng, [(3, 1.0), (8, 0.6)]) > -0.35)
core = np.clip((seam - 0.45) * 2.0, 0, 1)
glow = t.ramp(core, ["#7A2210", "#E8481E", "#FFB030", "#FFD878"])
img = img + np.array([0.20, 0.05, 0.02]) * np.clip(seam * 1.4, 0, 1)[..., None]
m = np.clip(seam * 1.8, 0, 1)[..., None]
img = img * (1 - m) + glow * m
t.write_tile("terrain_ember_ground_01", img)
