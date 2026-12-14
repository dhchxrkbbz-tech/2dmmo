"""C-070 image 2: the capital tree seen from a clearing."""
import sys, os, math, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from cl_core import *
from cl_tree import *
import cl_city as K
from cl_capital import build_capital
from cl_world import *

OUT = args()[0]
EXPO = float(os.environ.get("EXPO", "1.0"))
WS = float(os.environ.get("WS", "1.0"))
W, Hh, SAMP = int(args()[1]), int(args()[2]), int(args()[3])
t0 = time.time()
clear_scene()
world("#1d2c4c", "#4f3c5a", "#0b0f18", strength=WS)
sun((58, 0, 30), "#98a4e6", 2.2, 6)
sun((75, 0, 200), "#ff9d6a", 0.8, 8, "rim", shadow=False)


def hfn(x, y):
    a = smooth(60, 150, math.hypot(x, y))
    return a * (3.0 * fbm(x, y, 0.011, 3, 4.0) + 1.0 * fbm(x, y, 0.05, 2, 9.0)) + 0.35 * (1 - a) * fbm(x, y, 0.08, 2, 2.0)


T, objs, mb, pts, arcs, sats, info = build_capital((0, 0, 0), 7, ground=hfn)
terrain_patch("ground", 0, -120, 900, 4.0, hfn)
road_pts = [(10, -50), (14, -90), (24, -125), (30, -170), (22, -215), (10, -260)]
rd, sm = ribbon("road", road_pts, 5.2, hfn, "dirt", seed=3)
rng = random.Random(5)
rm = MB(9)


def near_road(x, y, d=26):
    return any((x - p[0]) ** 2 + (y - p[1]) ** 2 < d * d for p in sm[::2])


for i in range(0, len(sm), 7):
    p = sm[i]
    nx = 1 if (i // 7) % 2 else -1
    q = (p[0] + nx * 3.6, p[1])
    K.lamp_post(rm, (q[0], q[1], hfn(*q)), 3.3, watts=140)
K.signpost(rm, (17, -118, hfn(17, -118)), 0.6, 3, rng)
for q in ((14, -150), (37, -150)):
    K.torch_post(rm, (q[0], q[1], hfn(*q)), 2.4, watts=170)
rm.build("roadside")
print("city", time.time() - t0, info["hall"]["center"], info["hall"]["angle"], info["plaza"]["center"], info["plaza"]["angle"])
def in_view_corridor(x, y):
    d = Vector((-cam.x, -cam.y))
    L = d.length
    d.normalize()
    px, py = x - cam.x, y - cam.y
    t = px * d.x + py * d.y
    lat = abs(px * -d.y + py * d.x)
    return -10 < t < L + 40 and lat < 52


vs = forest_variants(6, 11, leaf_sub=2, Hrange=(60, 82), Drange=(6.5, 12.0))
cam = Vector((34, -170, 6))
placed, tr = scatter_forest(vs, hfn, rng, 520, lambda x, y: math.hypot(x, y) > 112 and not near_road(x, y, 24)
                            and math.hypot(x - cam.x, y - cam.y) > 85 and not in_view_corridor(x, y), spacing=(46, 80), cx=0, cy=-90)
print("trees", len(placed), time.time() - t0)
ug = Undergrowth(3)
keep = lambda x, y: not near_road(x, y, 3.4) and math.hypot(x, y) > 40
ug.scatter(-10, -140, 75, hfn, 700, 60, 40, 30, keep, giants=1)
ug.scatter(0, -80, 60, hfn, 200, 30, 20, 14, keep, giants=0)
for c0 in ((-50, -170), (30, -150), (-30, -120)):
    litter_patch("lit", c0, 18, 500, hfn, seed=int(c0[0]))
a, _ = import_hero((22, -135, hfn(22, -135)), math.radians(100), "idle")
b, _ = import_hero((25.5, -138, hfn(25.5, -138)), math.radians(160), "idle_2")
K.add_light((24, -134, hfn(24, -134) + 2.4), "#ff9a50", 140, 0.3)
K.emit_lights(70, 0, center=(0, -150, 15))
A = args()
if len(A) > 4:
    v = [float(x) for x in A[4:11]]
    camera(tuple(v[:3]), tuple(v[3:6]), lens=v[6])
else:
    camera(tuple(cam), (0, 0, 56), lens=19)
setup_render(OUT, W, Hh, SAMP, exposure=EXPO)
render()
print("done", time.time() - t0)
