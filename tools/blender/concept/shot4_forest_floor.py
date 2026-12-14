"""C-070 image 4: forest floor at eye level, giant roots, fallen log used as a bridge."""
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
world("#1d2c4c", "#4f3c5a", "#0b0f18", strength=WS)
sun((62, 0, 25), "#9aa6e8", 2.6, 6)
sun((70, 0, 200), "#ff9d6a", 0.9, 8, "rim", shadow=False)


def xc(y):
    return 2.5 * math.sin(y * 0.09 + 0.6)


def hfn(x, y):
    d = abs(x - xc(y))
    g = -4.4 * math.exp(-(d / 5.8) ** 2) * smooth(-40, -4, y) * (1 - smooth(60, 100, y))
    return g + 1.1 * fbm(x, y, 0.045, 3, 5.0) + 0.35 * fbm(x, y, 0.2, 2, 1.0)


terrain_patch("ground", 0, 20, 200, 0.9, hfn)
rng = random.Random(4)
# stream in the gully
sp = [(xc(y), y) for y in range(-34, 80, 14)]
ribbon("stream", sp, 3.4, lambda x, y: -3.75, "lake", lift=0.0, edge_noise=0.0)

# trees
cam = Vector((-9.0, -22.0, 2.2))
main = make_tree("big", 92, 11.5, 21, n_roots=7, n_limbs=6, arches=2, leaf_sub=2, sides=112, crown=0.28)
left = make_tree("left", 84, 9.0, 22, n_roots=6, n_limbs=6, arches=1, leaf_sub=2, crown=0.28)
for T, pos, face in ((main, (15.5, 9.0), cam), (left, (-19.0, 13.0), cam)):
    ang = math.atan2(cam.y - pos[1], cam.x - pos[0])
    for o in T.objs:
        o.location = (pos[0], pos[1], hfn(*pos) - 0.3)
        o.rotation_euler = (0, 0, ang - T.root_ang[0])
        if "leaf" in o.name:
            o.visible_shadow = False
vs = forest_variants(5, 17, leaf_sub=2)
placed, tr = scatter_forest(vs, hfn, rng, 150, lambda x, y: y > 26 and abs(x - xc(y)) > 9 or (y > 20 and abs(x) > 28) or (y < -30 and abs(x) > 14 and y > -60 and False),
                            spacing=(30, 60), cx=0, cy=70)
# log bridge
LOG_R = 1.45
log = make_log("log", 25.0, LOG_R, 5, stubs=4)
a = Vector((-12.0, 0.8, hfn(-12, 0.8) + 0.95))
b = Vector((12.5, -0.5, hfn(12.5, -0.5) + 0.95))
place_along(log, a, b)
for o in log:
    pass
mid = (a + b) / 2
# second, smaller log as a ramp leaning against the big tree's root
log2 = make_log("log2", 15.0, 0.9, 8, stubs=2)
a2 = Vector((15.0, 2.5, hfn(15, 2.5) + 0.3))
b2 = Vector((19.0, 6.0, hfn(19, 6) + 3.2))
place_along(log2, a2, b2)
# rocks along the stream
mbr = MB(6)
for i in range(26):
    y = rng.uniform(-30, 40)
    x = xc(y) + rng.uniform(-3.2, 3.2)
    mbr.blob("rock", (x, y, -3.7), rng.uniform(0.3, 1.1), sub=2, squash=0.6, amp=0.35, freq=1.0, seed=i, lump=0.3, lump_f=3)
    if rng.random() < 0.6:
        mbr.blob("moss", (x, y, -3.7 + 0.45), rng.uniform(0.3, 0.7), sub=2, squash=0.4, amp=0.4, freq=1.5, seed=i + 40)
mbr.build("rocks")
print("scene", time.time() - t0)
ug = Undergrowth(5)
keep = lambda x, y: abs(x - xc(y)) > 4.6 and not (abs(x) < 12.5 and abs(y) < 0.9)
ug.scatter(0, 0, 40, hfn, 900, 110, 70, 55, keep, giants=0, fern_size=(0.7, 1.3))
ug.scatter(0, -16, 11, hfn, 450, 40, 40, 14, keep, giants=0, fern_size=(0.7, 1.2))
ug.scatter(14, -3, 6, hfn, 0, 0, 0, 0, keep, giants=1)
ug.scatter(0, 40, 50, hfn, 400, 40, 30, 20, keep, giants=1)
ug.scatter(xc(0), 0, 12, hfn, 0, 0, 0, 14, lambda x, y: abs(x - xc(y)) > 5.2 and abs(x - xc(y)) < 7.6, giants=0)
for c0 in ((-8, -8), (8, -6), (0, 8), (-12, 4)):
    litter_patch("lit", c0, 7, 700, hfn, seed=int(c0[0] * 3 + 40))
# hero on the log
hp = mid + Vector((1.5, 0.0, LOG_R * 0.95 - 0.1))
hero, _ = import_hero(hp, math.radians(-100), "idle")
K.add_light((hp.x + 0.5, hp.y - 0.4, hp.z + 1.2), "#ff9a50", 90, 0.15)
# glow accents (few small lights; the rest is emissive only)
for p, col in (((-4, -7, 0.3), "#5CF2DA"), ((6, -4.5, 0.3), "#B58CFF"), ((-9, 4, 0.2), "#5CF2DA"), ((11, -2, 0.3), "#FF7ACB")):
    K.add_light((p[0], p[1], hfn(p[0], p[1]) + 0.4), col, 55, 0.3)
K.emit_lights(20)
dg = bpy.context.evaluated_depsgraph_get()
dg.update()
sc = bpy.context.scene


def los(o, t):
    d = t - o
    o2 = o.copy()
    for _ in range(6):
        hit, loc, n, i, ob, m = sc.ray_cast(dg, o2, d.normalized(), distance=max((t - o2).length - 0.3, 0.01))
        if not hit:
            return True
        if ob.hide_render or ob.name.startswith(("log", "fern", "mush", "flw", "lit", "mound", "giantm", "Body", "Hair")):
            o2 = loc + d.normalized() * 0.05
            continue
        return False
    return False


head = hp + Vector((0, 0, 1.6))
ends = [a + Vector((0, 0, 1.2)), b + Vector((0, 0, 1.2)), mid + Vector((-4, 0, 1.6)), mid + Vector((4, 0, 1.6))]
best = None
for cx in range(-12, 9, 2):
    for cy in range(-30, -13, 2):
        for cz in (1.9, 2.4, 3.0):
            o = Vector((cx, cy, cz))
            if not los(o, head):
                continue
            sc_ = sum(1 for e in ends if los(o, e)) * 2 + (1 if all(los(o + Vector((dx, dy, 0)), head) for dx, dy in ((0.8, 0), (-0.8, 0), (0, 0.8))) else 0)
            sc_ -= 0.08 * (Vector((cx, cy)) - Vector((-2, -22))).length
            if best is None or sc_ > best[0]:
                best = (sc_, o)
print("CAM", best)
cam = best[1]
camera(tuple(cam), tuple((hp + mid) / 2 + Vector((0, 0, 2.6))), lens=22)
setup_render(OUT, W, Hh, SAMP, exposure=EXPO)
render()
print("done", time.time() - t0)
