"""terrain_bastion_floor_01: 4 x 4 m tileable wet blue-grey flagstones with puddle sheen and green slime in the joints."""
import numpy as np

from hae import common as c
from hae import terrain as t

c.reset_scene()
rng = np.random.default_rng(22)
edge, cell = t.voronoi(rng, 7, 0.25)
tone = rng.uniform(0, 1, 49)[cell]
slab = t.ramp(tone * 0.8 + 0.2 * t.periodic_noise(rng, [(3, 1.0), (11, 0.6)]), ["#46566A", "#566679", "#6A7A8C", "#7A8898"])
shade = 0.8 + 0.3 * np.clip(edge * 2.2, 0, 1) ** 0.6
img = slab * (shade * (1.0 + 0.07 * t.periodic_noise(rng, [(30, 1.0), (70, 0.8)])))[..., None]
wet = np.clip((t.periodic_noise(rng, [(3, 1.0), (7, 0.7)]) - 0.0) * 4.0, 0, 1)
img = img * (1.0 - 0.28 * wet)[..., None] + np.array([0.04, 0.10, 0.13]) * (wet * 0.55)[..., None]
sheen = np.clip((t.periodic_noise(rng, [(9, 1.0), (22, 0.6)]) - 0.55) * 5.0, 0, 1) * wet
img = img + np.array([0.18, 0.24, 0.28]) * sheen[..., None]
joint = np.clip(1.0 - edge * 6.0, 0, 1)[..., None]
slime = t.ramp(0.5 + 0.5 * t.periodic_noise(rng, [(14, 1.0)]), ["#1E3A36", "#2E5A4A", "#3E6A5A"])
img = img * (1 - joint) + slime * joint
t.write_tile("terrain_bastion_floor_01", img)
