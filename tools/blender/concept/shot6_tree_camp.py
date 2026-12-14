"""C-070 image 6: a guard camp on a platform of another giant tree, seen from game-camera height."""
import sys, os, math, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector, Matrix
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
sun((58, 0, 20), "#98a4e6", 2.2, 6)
sun((75, 0, 190), "#ff9d6a", 0.9, 8, "rim", shadow=False)


def hfn(x, y):
    a = smooth(10, 30, math.hypot(x, y))
    return a * (2.0 * fbm(x, y, 0.02, 3, 4.0) + 0.6 * fbm(x, y, 0.09, 2, 9.0))


rng = random.Random(12)
ZP = 16.0
H, D = 88.0, 10.5
T = make_tree("camp", H, D, 41, n_roots=7, n_limbs=7, arches=1, leaf_sub=3, crown=0.3, sides=112)
for o in T.objs:
    if "leaf" in o.name:
        o.visible_shadow = False
terrain_patch("ground", 0, -40, 520, 2.0, hfn)
hf = T.hf


def Rf(z):
    return T.rt(z) * (1 + 2.7 * math.exp(-max(z, 0) / hf * 1.25))


def ramp_R(z):
    return Rf(z) + 0.8 + 10.0 * math.exp(-z / 3.0)


mb = MB(4)
cf = lambda z: Vector((T.ax(z).x, T.ax(z).y, 0))
RW = 2.4
pts = K.spiral_ramp(mb, cf, ramp_R, 0.7, ZP + 0.05, 1 / 5, RW, a0=-2.3, rng=rng, brace_to=lambda z: T.rt(z), post_every=3.0)
aL = pts[-1][1]
for p, a, R, c in pts[::4]:
    if p.z > 1.2:
        for s in (-1, 1):
            q = Vector((c.x + math.cos(a) * (R + s * 0.9), c.y + math.sin(a) * (R + s * 0.9), 0))
            K.seg(mb, "beam", (q.x, q.y, hfn(q.x, q.y) - 0.3), (q.x, q.y, p.z - 0.3), 0.3, 0.3)
c = cf(ZP)
r_in = Rf(ZP) + 0.8 + RW + 0.5
r_out = r_in + 7.6
K.arc_deck(mb, c, r_in - 0.3, r_in + 0.4, aL - 0.15, aL + 0.15, ZP, rail_out=False, rail_in=False, rng=rng)
K.arc_deck(mb, c, r_in, r_out, aL + 0.25, aL + 2 * math.pi - 0.25, ZP, rng=rng, rail_in=True)
K.braces(mb, c, r_in, r_out, aL + 0.25, aL + 2 * math.pi - 0.25, ZP, T.rt, drop=6.5, every=3.0)
K.stays(mb, c, r_out, aL + 0.25, aL + 2 * math.pi - 0.25, ZP, up=16.0, trunk_r_fn=T.rt, every=6.0)


def P(a, r, dz=0.0):
    return Vector((c.x + math.cos(a) * r, c.y + math.sin(a) * r, ZP + dz))


hut_a = aL + 1.9
pp = P(hut_a, r_in + 4.3, 0.1)
K.house2(mb, pp, hut_a - math.pi / 2, 6.6, 5.4, 3.0, 1, rng, open_door=0.9)
K.tent(mb, P(aL + 3.6, r_in + 3.8, 0.1), aL + 3.6 + math.pi / 2, 3.2, 3.8, 2.4, "cloth_red")
K.tent(mb, P(aL + 4.7, r_in + 3.8, 0.1), aL + 4.7 + math.pi / 2, 3.2, 3.8, 2.4, "cloth_blue")
fp = P(aL + 2.9, r_in + 3.6, 0.1)
for k in range(8):
    a = 6.28 * k / 8
    mb.blob("rock", (fp.x + math.cos(a) * 0.9, fp.y + math.sin(a) * 0.9, fp.z + 0.15), 0.32, sub=1, squash=0.7, seed=k)
mb.blob("glow_amber", (fp.x, fp.y, fp.z + 0.35), 0.55, sub=2, squash=0.9, amp=0.25, seed=2)
K.add_light((fp.x, fp.y, fp.z + 1.2), "#ff8a35", 700, 0.5)
for k in range(5):
    p = P(aL + 0.9 + k * 1.0, r_out - 1.1, 0.0)
    if k % 2:
        K.crate(mb, p, 0.9, k)
    else:
        K.barrel(mb, p)
for a in (aL + 0.6, aL + 3.3, aL + 5.4):
    K.torch_post(mb, P(a, r_out - 0.7, 0.1), 2.6, light=True, watts=260)
K.banner(mb, P(aL + 4.2, r_out - 0.5, 5.6), aL + 4.2 + math.pi / 2, w=1.4, h=3.4)
mb.box("beam", P(aL + 4.2, r_out - 0.5, 2.9), (0.3, 0.3, 5.8))
rk = P(aL + 5.8, r_out - 1.8, 0.1)
mb.box("beam", rk + Vector((0, 0, 0.6)), (2.2, 0.15, 0.15))
mb.box("beam", rk + Vector((0, 0, 1.4)), (2.2, 0.15, 0.15))
for k in range(4):
    K.seg(mb, "iron", rk + Vector((-0.8 + k * 0.5, 0, 0.3)), rk + Vector((-0.8 + k * 0.5, 0, 1.8)), 0.06, 0.06)
la = aL + math.pi
ld0 = P(la, r_out - 0.1, 0.0)
for k in range(0, 60):
    z = ZP - k * 0.27
    if z < hfn(ld0.x, ld0.y) + 0.3:
        break
    for s in (-1, 1):
        mb.box("rope", (ld0.x + s * 0.0 + math.cos(la + math.pi / 2) * 0.35 * s, ld0.y + math.sin(la + math.pi / 2) * 0.35 * s, z), (0.05, 0.05, 0.3))
    mb.box("beam", (ld0.x, ld0.y, z), (0.06, 0.8, 0.06), yaw=la)
K.lamp_post(mb, P(aL + 0.5, r_out - 0.6, 0.1), 3.4)
mb.build("camp")
print("camp", time.time() - t0)
for o in T.objs:
    o.location = (0, 0, hfn(0, 0) - 0.3)
vs = forest_variants(6, 23, leaf_sub=2)
cam = Vector((-4.0, -52.0, 13.0))
placed, tr = scatter_forest(vs, hfn, rng, 300, lambda x, y: math.hypot(x, y) > 30 and math.hypot(x - cam.x, y - cam.y) > 22,
                            spacing=(38, 68), cx=0, cy=-30)
ug = Undergrowth(7)
keep = lambda x, y: math.hypot(x, y) > 6
ug.scatter(0, -25, 55, hfn, 900, 80, 60, 36, keep, giants=0, fern_size=(0.7, 1.4))
for c0 in ((-10, -30), (10, -35)):
    litter_patch("lit", c0, 12, 500, hfn, seed=int(abs(c0[0]) + 3))
p0, p1 = pts[0][0], pts[2][0]
tg = Vector((p1.x - p0.x, p1.y - p0.y, 0)).normalized()
hpos = Vector((p0.x - tg.x * 3.5, p0.y - tg.y * 3.5, 0))
hpos.z = hfn(hpos.x, hpos.y)
hero, _ = import_hero(hpos, math.atan2(tg.y, tg.x), "idle")
K.add_light((hpos.x + 0.5, hpos.y + 0.3, hpos.z + 2.4), "#ff9a50", 160, 0.2)
K.emit_lights(60, 0, center=(0, -10, 10))
A = args()
if len(A) > 4:
    v = [float(x) for x in A[4:11]]
    camera(tuple(v[:3]), tuple(v[3:6]), lens=v[6])
else:
    rad = Vector((hpos.x, hpos.y, 0)).normalized()
side = Vector((-rad.y, rad.x, 0))
cpos = Vector((hpos.x, hpos.y, 0)) + rad * 30.0 + side * 9.0
cpos.z = hfn(cpos.x, cpos.y) + 17.0
camera(tuple(cpos), (hpos.x * 0.45, hpos.y * 0.45, 9.0), lens=21)
setup_render(OUT, W, Hh, SAMP, exposure=EXPO)
render()
print("done", time.time() - t0)
