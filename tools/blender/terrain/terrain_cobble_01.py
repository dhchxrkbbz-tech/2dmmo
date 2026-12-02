"""terrain_cobble_01: 4 x 4 m tileable cobblestone tile (periodic Voronoi stones with mortar, 1024 px)."""
import numpy as np

from hae import common as c
from hae import terrain as t

c.reset_scene()
rng = np.random.default_rng(5)
N = 11
ys, xs = t.grid()
pts = (np.stack(np.meshgrid(np.arange(N), np.arange(N)), -1) + rng.uniform(0.15, 0.85, (N, N, 2))) / N
d1 = np.full(xs.shape, 9.0)
d2 = np.full(xs.shape, 9.0)
cell = np.zeros(xs.shape, int)
for gy in range(N):
    for gx in range(N):
        px, py = pts[gy, gx]
        dx = np.abs(xs - px)
        dy = np.abs(ys - py)
        dx = np.minimum(dx, 1 - dx)
        dy = np.minimum(dy, 1 - dy)
        sx = 1.0 + 0.25 * np.sin(gx + 2 * gy)
        d = np.sqrt((dx * sx) ** 2 + (dy / sx) ** 2) * N
        closer = d < d1
        d2 = np.where(closer, d1, np.minimum(d2, d))
        cell = np.where(closer, gy * N + gx, cell)
        d1 = np.where(closer, d, d1)
edge = d2 - d1
tone = rng.uniform(0, 1, N * N)[cell]
stone = t.ramp(tone * 0.9 + 0.1 * t.periodic_noise(rng, [(4, 1.0), (12, 0.6)]), ["#7E7566", "#9C9182", "#A89E8E", "#B3A48A"])
dome = np.clip(edge * 2.4, 0, 1)
shade = 0.82 + 0.3 * dome ** 0.6
grain = 1.0 + 0.07 * t.periodic_noise(rng, [(30, 1.0), (60, 0.8)])
img = stone * (shade * grain)[..., None]
mortar = t.ramp(0.5 + 0.5 * t.periodic_noise(rng, [(20, 1.0)]), ["#3F3A33", "#5A5247"])
m = np.clip(1.0 - edge * 7.0, 0, 1)[..., None]
img = img * (1 - m) + mortar * m
t.write_tile("terrain_cobble_01", img)
