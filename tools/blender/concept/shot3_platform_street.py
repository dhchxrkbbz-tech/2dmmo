"""C-070 image 3: eye level on a platform street (level 2, z=21) looking along it toward the great hall."""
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
terrain_patch("ground", 0, 0, 700, 4.0, hfn)
rng = random.Random(5)
vs = forest_variants(6, 11, leaf_sub=2)
placed, tr = scatter_forest(vs, hfn, rng, 420, lambda x, y: math.hypot(x, y) > 112, spacing=(46, 80))
hall = info["hall"]
aH = hall["angle"]
c = info["cf"](21.0)
rin = info["rf"](21.0) + 1.0 + 3.4 + 0.9
# camera: on the street (inner strip), 24 m before the hall gate, looking along the street
gate = hall["center"] + Vector((math.sin(aH), -math.cos(aH), 0)) * 12.5
tgt = Vector((gate.x, gate.y, 21.0 + 3.0))
dg = bpy.context.evaluated_depsgraph_get()
dg.update()
sc = bpy.context.scene


def clear_dist(o, d, mx=60.0):
    hit, loc, nrm, idx, ob, mat = sc.ray_cast(dg, o, d.normalized(), distance=mx)
    return (loc - o).length if hit else mx


best = None
for ai in range(0, 40):
    ac = aH - 2.5 + ai * 0.012
    for rr in (1.2, 1.9, 2.6, 3.2):
        rc = rin + rr
        o = Vector((c.x + math.cos(ac) * rc, c.y + math.sin(ac) * rc, 21.0 + 1.7))
        d = tgt - o
        L = d.length
        if L < 26 or L > 46:
            continue
        free = min(clear_dist(o, d + Vector((0, 0, dz)), L) for dz in (-1.5, 0, 1.5, 3.0)) 
        side = min(clear_dist(o, Vector((math.cos(q), math.sin(q), 0.1)), 6.0) for q in [k * 0.785 for k in range(8)])
        up = clear_dist(o, Vector((0, 0, 1)), 6.0)
        score = free / L + 0.2 * min(side, 3) / 3 + 0.2 * min(up, 4) / 4 - abs(L - 32) / 80
        if best is None or score > best[0]:
            best = (score, o, ac, rc, free, L)
print("BEST", best)
cam = best[1]
ac, rc = best[2], best[3]
a2 = ac + 0.26
hero_pos = Vector((c.x + math.cos(a2) * (rin + 2.3), c.y + math.sin(a2) * (rin + 2.3), 21.1))
hero, _ = import_hero(hero_pos, math.atan2(gate.y - hero_pos.y, gate.x - hero_pos.x), "idle")
K.add_light(hero_pos + Vector((0.4, 0, 2.3)), "#ff9a50", 120, 0.2)
K.emit_lights(60, 0, center=cam)
A = args()
if len(A) > 4:
    v = [float(x) for x in A[4:11]]
    camera(tuple(v[:3]), tuple(v[3:6]), lens=v[6])
else:
    camera(tuple(cam), tuple(tgt), lens=17)
print("cam", cam, "tgt", tgt)
setup_render(OUT, W, Hh, SAMP, exposure=EXPO)
render()
print("done", time.time() - t0)
