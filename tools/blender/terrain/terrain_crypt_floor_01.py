"""terrain_crypt_floor_01: 4 x 4 m tileable crypt flagstones (large grey-green slabs, moss in the joints, cracks)."""
import numpy as np

from hae import common as c
from hae import terrain as t

c.reset_scene()
rng = np.random.default_rng(21)
edge, cell = t.voronoi(rng, 6, 0.2)
tone = rng.uniform(0, 1, 36)[cell]
slab = t.ramp(tone * 0.8 + 0.2 * t.periodic_noise(rng, [(3, 1.0), (10, 0.6)]), ["#5F685E", "#6E776C", "#7C8478", "#889084"])
shade = 0.8 + 0.3 * np.clip(edge * 2.2, 0, 1) ** 0.6
img = slab * (shade * (1.0 + 0.08 * t.periodic_noise(rng, [(30, 1.0), (70, 0.8)])))[..., None]
joint = np.clip(1.0 - edge * 6.0, 0, 1)[..., None]
moss = t.ramp(0.5 + 0.5 * t.periodic_noise(rng, [(14, 1.0), (30, 0.5)]), ["#2E3A2A", "#4E6A32", "#5E7A3A"])
mossy = (t.periodic_noise(rng, [(5, 1.0), (14, 0.5)]) > 0.1)[..., None]
img = img * (1 - joint) + (np.where(mossy, moss, t.ramp(np.full(edge.shape, 0.3), ["#2A2F2A", "#3E463E"]))) * joint
crack = np.abs(t.periodic_noise(rng, [(4, 1.0), (9, 0.7)]))
img = img * (1.0 - 0.4 * np.clip(1.0 - crack * 16.0, 0, 1))[..., None]
t.write_tile("terrain_crypt_floor_01", img)
