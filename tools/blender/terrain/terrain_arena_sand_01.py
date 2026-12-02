"""terrain_arena_sand_01: 4 x 4 m tileable arena sand: warm fine grain, raked ripples, scattered pebbles."""
import numpy as np

from hae import common as c
from hae import terrain as t

c.reset_scene()
rng = np.random.default_rng(24)
ys, xs = t.grid()
base = t.ramp(0.5 + 0.5 * t.periodic_noise(rng, [(3, 1.0), (9, 0.7), (24, 0.4)]), ["#A8946E", "#B8A47E", "#C6B48E", "#CDBB96"])
ripple = np.sin(2 * np.pi * (6 * xs + 2 * ys + 0.15 * t.periodic_noise(rng, [(3, 1.0)])))
img = base * (1.0 + 0.05 * ripple + 0.07 * t.periodic_noise(rng, [(60, 1.0), (120, 0.8)]))[..., None]
img = t.soft_dabs(img, rng, 40, 26, 0.09)
for _ in range(90):
    px, py = rng.integers(0, t.SIZE, 2)
    r = int(rng.integers(3, 7))
    ax = np.arange(-r, r + 1)
    k = np.clip(1.0 - (ax[None, :] ** 2 + ax[:, None] ** 2) / (r * r), 0, 1)
    tone = rng.uniform(0.7, 1.05)
    cols = (py + ax) % t.SIZE
    rows = (px + ax) % t.SIZE
    sub = img[np.ix_(cols, rows)]
    img[np.ix_(cols, rows)] = sub * (1 - 0.8 * k[..., None]) + np.array([0.52, 0.45, 0.34]) * tone * 0.8 * k[..., None]
t.write_tile("terrain_arena_sand_01", img)
