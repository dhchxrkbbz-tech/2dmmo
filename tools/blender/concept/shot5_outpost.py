"""C-070 image 5: a zone outpost in a clearing by the road."""
import sys, os, math, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from cl_core import *
from cl_tree import *
import cl_city as K
from cl_outpost import build_outpost
from cl_world import *

OUT = args()[0]
EXPO = float(os.environ.get("EXPO", "1.0"))
WS = float(os.environ.get("WS", "1.0"))
W, Hh, SAMP = int(args()[1]), int(args()[2]), int(args()[3])
t0 = time.time()
clear_scene()
world("#1d2c4c", "#4f3c5a", "#0b0f18", strength=WS)
sun((58, 0, 20), "#98a4e6", 2.2, 6)
sun((75, 0, 190), "#ff9d6a", 0.9, 8, "rim", shadow=False)


def hfn(x, y):
    a = smooth(14, 40, math.hypot(x, y))
    return a * (2.2 * fbm(x, y, 0.02, 3, 4.0) + 0.6 * fbm(x, y, 0.09, 2, 9.0))


terrain_patch("ground", 0, -40, 520, 2.0, hfn)
rng = random.Random(8)
road = [(0, -18), (-3, -45), (14, -75), (6, -110), (-26, -150), (-30, -190)]
rd, sm = ribbon("road", road, 5.4, hfn, "dirt", seed=2)
mb = MB(5)
build_outpost(mb, 0, 0, hfn, rng, -math.pi / 2, R=21.0, lit=True)
mb.build("outpost")


def near_road(x, y, d):
    return any((x - p[0]) ** 2 + (y - p[1]) ** 2 < d * d for p in sm[::2])


vs = forest_variants(6, 19, leaf_sub=2)
cam = Vector((-16, -55, 14.0))
placed, tr = scatter_forest(vs, hfn, rng, 300, lambda x, y: math.hypot(x, y) > 46 and not near_road(x, y, 26)
                            and math.hypot(x - cam.x, y - cam.y) > 20, spacing=(40, 70), cx=0, cy=-60)
ug = Undergrowth(6)
keep = lambda x, y: not near_road(x, y, 3.6) and math.hypot(x, y) > 23.5
ug.scatter(0, -25, 60, hfn, 900, 90, 60, 34, keep, giants=0, fern_size=(0.7, 1.4))
ug.scatter(0, -100, 55, hfn, 300, 40, 30, 14, keep, giants=1)
for c0 in ((-14, -48), (16, -60), (-8, -30)):
    litter_patch("lit", c0, 12, 500, hfn, seed=int(abs(c0[0]) + 3))
hp = Vector((-3.0, -34, hfn(-3.0, -34)))
hero, _ = import_hero(hp, math.radians(80), "walk", frame=8)
K.add_light((hp.x + 0.4, hp.y, hp.z + 2.2), "#ff9a50", 110, 0.2)
K.emit_lights(60, 0, center=(0, -20, 4))
camera(tuple(cam), (0, -6, 3.0), lens=22)
setup_render(OUT, W, Hh, SAMP, exposure=EXPO)
render()
print("done", time.time() - t0)
