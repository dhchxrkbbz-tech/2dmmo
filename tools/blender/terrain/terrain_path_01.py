"""terrain_path_01: 4 x 4 m tileable worn forest path: light packed sand, pebbles, sparse grass blades."""
import numpy as np

from hae import common as c
from hae import terrain as t

c.reset_scene()
rng = np.random.default_rng(41)
tone = 0.5 + 0.5 * t.periodic_noise(rng, [(3, 0.4), (9, 0.6), (22, 0.5)], waves=10)
img = t.ramp(tone, ["#9A7A4C", "#B49463", "#C9AD7C", "#D8C08F"])
img = t.soft_dabs(img, rng, 5000, 3.0, 0.07)
img = t.soft_dabs(img, rng, 600, 9.0, 0.06)
for _ in range(1300):
    px, py = rng.integers(0, t.SIZE, 2)
    r = rng.integers(2, 5)
    col = np.array(c.rgba(rng.choice(["#9C9182", "#B3A48A", "#7A6A58"]))[:3])
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r:
                img[(py + dy) % t.SIZE, (px + dx) % t.SIZE] = np.clip(col * (0.8 + 0.3 * (r - dy) / (2.0 * r)), 0, 1)
for _ in range(700):
    px, py = rng.integers(0, t.SIZE, 2)
    col = np.array(c.rgba(rng.choice(["#5C8A33", "#7BA040", "#A7B54A"]))[:3])
    for k in range(rng.integers(6, 14)):
        img[(py - k) % t.SIZE, (px + k // 5) % t.SIZE] = col * (0.8 + 0.02 * k)
t.write_tile("terrain_path_01", img)
