"""C-070 image 7: inside the great hall, eye level, looking toward the open gate."""
import sys, os, math, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from cl_core import *
from cl_tree import *
import cl_city as K
from cl_world import *

OUT = args()[0]
EXPO = float(os.environ.get("EXPO", "1.0"))
WS = float(os.environ.get("WS", "1.0"))
W, Hh, SAMP = int(args()[1]), int(args()[2]), int(args()[3])
t0 = time.time()
clear_scene()
world("#1d2c4c", "#6a4a62", "#0b0f18", strength=WS)
sun((58, 0, 200), "#98a4e6", 1.6, 6)
rng = random.Random(14)
L, Wd = 25.0, 12.0
mb = MB(3)
zf = 0.0
mb.box("plank", (4.0, 0, -0.15), (L + 22.0, Wd + 8.0, 0.3), jit=0.3)
mb.box("beam", (4.0, 0, -0.5), (L + 22.0, Wd + 8.0, 0.4))
for sy in (-1, 1):
    K.rail_run(mb, (L / 2 + 4.0, sy * (Wd + 8) / 2, 0.1), (L / 2 + 15.0, sy * (Wd + 8) / 2, 0.1))
K.rail_run(mb, (L / 2 + 15.0, -(Wd + 8) / 2, 0.1), (L / 2 + 15.0, (Wd + 8) / 2, 0.1))
for sy in (-1, 1):
    K.lamp_post(mb, (L / 2 + 9.0, sy * 6.0, 0.1), 3.6, watts=200)
top = K.great_hall(mb, (0, 0, 0.1), 0.0, L, Wd, 5.8, True, rng)
K.bridge(mb, (L / 2 + 15.0, 0, 0.1), (L / 2 + 52.0, 6.0, 4.0), width=2.6, sag=2.0, rng=rng)
mb.build("hall")
hfn = lambda x, y: -22.0 + 1.5 * fbm(x, y, 0.03, 3, 4.0)
terrain_patch("ground", 0, 0, 500, 3.0, hfn)
vs = forest_variants(6, 37, leaf_sub=2, Hrange=(70, 100))
placed, tr = scatter_forest(vs, hfn, rng, 220, lambda x, y: math.hypot(x - 10, y) > 34 and not (-14 < y < 14 and x < 0), spacing=(34, 60), cx=10, cy=0)
hero, _ = import_hero(Vector((-1.5, 1.0, 0.1)), math.pi, "idle")
K.add_light((-2.0, 1.2, 2.8), "#ff9a50", 140, 0.2)
K.add_light((-9.0, 0.0, 2.8), "#ffa050", 260, 0.3)
K.emit_lights(40)
A = args()
if len(A) > 4:
    v = [float(x) for x in A[4:11]]
    camera(tuple(v[:3]), tuple(v[3:6]), lens=v[6])
else:
    camera((-L / 2 + 2.2, -1.4, 1.75), (6.0, 0.4, 2.3), lens=17)
setup_render(OUT, W, Hh, SAMP, exposure=EXPO)
render()
print("done", time.time() - t0)
