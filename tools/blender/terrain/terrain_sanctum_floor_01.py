"""terrain_sanctum_floor_01: 4 x 4 m tileable dark ash stone with glowing ember cracks."""
import numpy as np

from hae import common as c
from hae import terrain as t

c.reset_scene()
rng = np.random.default_rng(23)
edge, cell = t.voronoi(rng, 6, 0.3)
tone = rng.uniform(0, 1, 36)[cell]
slab = t.ramp(tone * 0.8 + 0.2 * t.periodic_noise(rng, [(3, 1.0), (12, 0.6)]), ["#2E2A2A", "#3C3836", "#4A4442", "#58504C"])
shade = 0.8 + 0.3 * np.clip(edge * 2.2, 0, 1) ** 0.6
img = slab * (shade * (1.0 + 0.09 * t.periodic_noise(rng, [(30, 1.0), (70, 0.8)])))[..., None]
ash = np.clip(t.periodic_noise(rng, [(6, 1.0), (16, 0.6)]) * 2.0, 0, 1)
img = img * (1.0 - 0.25 * ash)[..., None] + np.array([0.10, 0.09, 0.09]) * (ash * 0.4)[..., None]
lava = np.clip(1.0 - edge * 5.0, 0, 1)
vein = np.abs(t.periodic_noise(rng, [(3, 1.0), (7, 0.8), (15, 0.4)]))
lava = np.maximum(lava * (t.periodic_noise(rng, [(4, 1.0)]) > -0.1), np.clip(1.0 - vein * 14.0, 0, 1) * 0.9)
core = np.clip((lava - 0.55) * 2.2, 0, 1)
glow = t.ramp(core, ["#8A2A18", "#FF5A3C", "#FFB030", "#FFE08A"])
halo = np.clip(lava * 1.2, 0, 1)[..., None]
img = img * (1 - 0.55 * halo) + np.array([0.28, 0.07, 0.03]) * halo * 0.6
m = np.clip(lava * 1.8, 0, 1)[..., None]
img = img * (1 - m) + glow * m
t.write_tile("terrain_sanctum_floor_01", img)
