"""C-070 image 1: the whole starting island from above (1.5 x 1.5 km, giant-forest canopy, rim cliff)."""
import sys, os, math, time, random, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from cl_core import *
from cl_tree import *
import cl_city as K
import cl_island as I
from cl_capital import build_capital
from cl_outpost import build_outpost
from cl_world import *

OUT = args()[0]
W, Hh, SAMP = int(args()[1]), int(args()[2]), int(args()[3])
t0 = time.time()
clear_scene()
world("#1d2c4c", "#6a4a62", "#0b0f18", strength=1.0)
sun((52, 0, 62), "#b4b0f0", 2.4, 4)
sun((70, 0, 240), "#ff9d6a", 0.9, 8, "rim", shadow=False)
hfn = I.height
terrain_patch("island", 0, 0, 1700, 5.0, hfn, "terrain")
print("terrain", time.time() - t0)
sea = MB(1)
sea.box("sea", (0, 0, 0.5), (60000, 60000, 1))
sea.build("sea")
lx, ly, lr = I.LAKE
lk = MB(1)
lk.box("lake", (lx, ly, I.lake_level()), (2 * lr + 80, 2 * lr + 80, 0.4))
lk.build("lake")
wl = lambda x, y: hfn(x, y) + 0.5
for k, st in I.STREAMS.items():
    ribbon(k, st, 8.0, wl, "lake", lift=1.0, edge_noise=0.2, per=6)
# waterfall down the cliff at the end of the outlet stream
ex, ey = I.STREAMS["out"][-1]
ang = math.atan2(ey, ex)
fw = []
r = math.hypot(ex, ey) - 10
while True:
    x, y = math.cos(ang) * r, math.sin(ang) * r
    fw.append((x, y))
    if hfn(x, y) < 1.5 or r > 1000:
        break
    r += 2.0
fb = MB(2)
for i in range(len(fw) - 1):
    for s0 in (0,):
        a, b = fw[i], fw[i + 1]
        ha, hb = max(hfn(*a), 0) + 1.6, max(hfn(*b), 0) + 1.6
        nx, ny = -math.sin(ang), math.cos(ang)
        w = 9.0
        fb.quad("falls", [(a[0] - nx * w, a[1] - ny * w, ha), (a[0] + nx * w, a[1] + ny * w, ha),
                          (b[0] + nx * w, b[1] + ny * w, hb), (b[0] - nx * w, b[1] - ny * w, hb)])
bx, by = fw[-1]
fb.blob("falls", (bx, by, 1.0), 14.0, sub=2, squash=0.25, amp=0.3, freq=1.0, seed=5)
fb.build("waterfall")
rng = random.Random(3)
# roads
road_samples = []
for k, rp in I.ROADS.items():
    o, sm = ribbon(k, rp, 9.0, hfn, "dirt", lift=1.4, edge_noise=0.4, per=8)
    road_samples += sm
lampb = MB(4)
for i in range(0, len(road_samples), 9):
    p = road_samples[i]
    lampb.blob("glow_amber", (p[0] + 5.0, p[1], hfn(p[0] + 5.0, p[1]) + 3.0), 1.1, sub=1, squash=1.0, amp=0.0)
lampb.build("roadlamps")
print("water+roads", time.time() - t0)
# capital
cz = hfn(*I.CAPITAL)
capital_ground = lambda x, y: hfn(x, y) - cz
T, objs, cmb, pts, arcs, sats, info = build_capital((I.CAPITAL[0], I.CAPITAL[1], cz), 7, ground=capital_ground, leaf_sub=3)
for o in objs:
    o.location.z += cz
for (S, sp) in sats:
    for o in S.objs:
        o.location.z = cz
print("capital", time.time() - t0)
# outposts
om = MB(9)
for name, (ox, oy) in I.OUTPOSTS.items():
    ga = math.atan2(I.CAPITAL[1] - oy, I.CAPITAL[0] - ox)
    build_outpost(om, ox, oy, hfn, rng, ga, R=21.0, lit=True, detail=False)
    K.add_light((ox, oy, hfn(ox, oy) + 6), "#ff8a35", 40000, 4.0)
gl = MB(13)
for name, (ox, oy) in list(I.OUTPOSTS.items()) + [("cap", I.CAPITAL)]:
    n = 20 if name == "cap" else 10
    R0 = 60 if name == "cap" else 26
    for k in range(24):
        a0, a1 = 2 * math.pi * k / 24, 2 * math.pi * (k + 1) / 24
        pts_ = [(ox, oy, hfn(ox, oy) + 1.0)]
        gl.quad("glow_pool", [(ox + math.cos(a0) * 8, oy + math.sin(a0) * 8, hfn(ox + math.cos(a0) * 8, oy + math.sin(a0) * 8) + 3.5),
                              (ox + math.cos(a1) * 8, oy + math.sin(a1) * 8, hfn(ox + math.cos(a1) * 8, oy + math.sin(a1) * 8) + 3.5),
                              (ox + math.cos(a1) * R0, oy + math.sin(a1) * R0, hfn(ox + math.cos(a1) * R0, oy + math.sin(a1) * R0) + 3.5),
                              (ox + math.cos(a0) * R0, oy + math.sin(a0) * R0, hfn(ox + math.cos(a0) * R0, oy + math.sin(a0) * R0) + 1.2)])
gl.build("glowpools")
om.build("outposts")
# forest
vs = forest_variants(7, 31, leaf_sub=2, canopy_z=(0.68, 0.98), crown=0.5, leaf_scale=2.0, kids=4, sides=40, mats=("leaf", "leaf_b", "leaf_c", "leaf", "leaf_b", "leaf_c", "leaf"))
excl = [I.CAPITAL] + list(I.OUTPOSTS.values())


def slope(x, y):
    return max(abs(hfn(x + 4, y) - hfn(x - 4, y)), abs(hfn(x, y + 4) - hfn(x, y - 4))) / 8.0


CLEAR = [(-120, 60, 70), (180, -90, 60), (-60, -330, 75), (150, 330, 65), (-430, 40, 60), (440, -160, 70), (-20, 480, 60), (300, 250, 50)]


def keep(x, y):
    if any(math.hypot(x - cx_, y - cy_) < cr_ for cx_, cy_, cr_ in CLEAR):
        return False
    d = math.hypot(x, y) / I.rim_radius(x, y)
    if d > 0.93:
        return False
    if math.hypot(x - I.LAKE[0], y - I.LAKE[1]) < I.LAKE[2] + 30:
        return False
    if any(math.hypot(x - ex_, y - ey_) < (150 if (ex_, ey_) == I.CAPITAL else 60) for ex_, ey_ in excl):
        return False
    if slope(x, y) > 0.5:
        return False
    for st in I.STREAMS.values():
        if I.dist_poly(x, y, st) < 26:
            return False
    for rv in I.RAVINES:
        if I.dist_poly(x, y, rv) < 12:
            return False
    if min((x - p[0]) ** 2 + (y - p[1]) ** 2 for p in road_samples[::3]) < 50 ** 2:
        return False
    return True


placed, tr = scatter_forest(vs, hfn, rng, 760, keep, spacing=(46, 78), tries=9000)
print("forest", len(placed), time.time() - t0)
# distant islets
ib = MB(11)
for (x, y, r, h) in ((-1900, 1500, 260, 90), (1900, 1900, 330, 110), (2600, -300, 220, 80), (-2300, -500, 300, 100), (800, 2900, 280, 90), (-900, 2500, 240, 80), (3200, 900, 200, 70), (-3400, 700, 260, 90)):
    ib.blob("rock", (x, y, -4), r, sub=3, squash=h / r, amp=0.35, freq=0.7, seed=x * 0.01, lump=0.2, lump_f=2.0)
    ib.blob("leaf", (x, y, h * 0.9), r * 0.75, sub=3, squash=0.3, amp=0.4, freq=0.8, seed=x * 0.02)
ib.build("islets")
K.emit_lights(40, 0, center=(60, 120, cz + 20))
cam = Vector((320, -1180, 560))
tgt = Vector((0, -60, -30))
camera(tuple(cam), tuple(tgt), lens=23, clip=(10, 30000))
setup_render(OUT, W, Hh, SAMP, exposure=float(os.environ.get("EXPO", "1.0")), glare=0.0)
sc = bpy.context.scene
labels = {"capital": (I.CAPITAL[0], I.CAPITAL[1], cz + 110), "lake": (I.LAKE[0], I.LAKE[1], I.lake_level()),
          "fall": (bx, by, 30)}
for n, (x, y) in I.OUTPOSTS.items():
    labels[n] = (x, y, hfn(x, y) + 10)
bpy.context.view_layer.update()
res = {}
for n, p in labels.items():
    co = world_to_camera_view(sc, sc.camera, Vector(p))
    res[n] = (co.x * W, (1 - co.y) * Hh)
json.dump(res, open(OUT + ".labels.json", "w"))
render()
print("done", time.time() - t0)
