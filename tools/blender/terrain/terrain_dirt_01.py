"""terrain_dirt_01: 4 x 4 m tileable bare earth tile: soft clods, pebbles, fine cracks."""
import numpy as np

from hae import common as c
from hae import terrain as t

c.reset_scene()
rng = np.random.default_rng(31)
tone = 0.5 + 0.5 * t.periodic_noise(rng, [(3, 0.5), (8, 0.6), (20, 0.5), (50, 0.3)], waves=10)
img = t.ramp(tone, ["#5C3F28", "#76502F", "#8F6A3F", "#A77F4E"])
img = t.soft_dabs(img, rng, 5000, 3.5, 0.1)
img = t.soft_dabs(img, rng, 500, 11.0, 0.08)
for _ in range(900):
    px, py = rng.integers(0, t.SIZE, 2)
    r = rng.integers(2, 6)
    col = np.array(c.rgba(rng.choice(["#8A8272", "#A89E8E", "#6A5640"]))[:3])
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            q = dx * dx + dy * dy
            if q <= r * r:
                lit = 0.78 + 0.35 * (1 - (dx + dy) / (2.0 * r + 1e-6)) * 0.5 + (0.18 if q < r * r * 0.4 else 0)
                img[(py + dy) % t.SIZE, (px + dx) % t.SIZE] = np.clip(col * lit, 0, 1)
for _ in range(2500):
    px, py = rng.integers(0, t.SIZE, 2)
    for k in range(rng.integers(5, 14)):
        t.wrap_pixel(img, px + k // 2, py + int(2 * np.sin(k)), 0.7)
t.write_tile("terrain_dirt_01", img)
