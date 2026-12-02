"""terrain_dirt_road_01: 4 x 4 m tileable packed-earth road tile with cart ruts along Y and pebbles."""
import numpy as np

from hae import common as c
from hae import terrain as t

c.reset_scene()
rng = np.random.default_rng(9)
ys, xs = t.grid()
base = 0.62 + 0.45 * t.periodic_noise(rng, [(3, 1.0), (7, 0.8), (16, 0.6), (40, 0.4)], waves=8)
rut = sum(np.exp(-(((xs - x0 + 0.5) % 1 - 0.5) / 0.06) ** 2) for x0 in (0.28, 0.72))
rut = rut * (0.5 + 0.3 * t.periodic_noise(rng, [(5, 1.0)]))
tone = base - 0.16 * rut
img = t.ramp(tone, ["#7A5535", "#946A42", "#AD8553", "#BE9A6C"])
for _ in range(1600):
    px, py = rng.integers(0, t.SIZE, 2)
    r = rng.integers(2, 6)
    col = np.array(c.rgba(rng.choice(["#9C9182", "#A89E8E", "#7A5C3C"]))[:3])
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            q = dx * dx + dy * dy
            if q <= r * r:
                lit = 1.12 - 0.35 * ((dx + dy) / (2 * r + 1) + 0.5)
                tx, ty = (px + dx) % t.SIZE, (py + dy) % t.SIZE
                img[ty, tx] = np.clip(col * lit, 0, 1)
for _ in range(4000):
    px, py = rng.integers(0, t.SIZE, 2)
    for k in range(rng.integers(4, 10)):
        t.wrap_pixel(img, px + k // 3, py - k, rng.choice([0.85, 1.12]))
t.write_tile("terrain_dirt_road_01", img)
