"""C-070 scale sheet: hero, hut, great hall, 60 m / 100 m tree and the 110 m main tree side by side (orthographic)."""
import sys, os, math, time, random, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from cl_core import *
from cl_tree import *
import cl_city as K
from cl_capital import build_capital

OUT = args()[0]
MODE = args()[1]
t0 = time.time()
clear_scene()
world("#8a90a0", "#8a90a0", "#8a90a0", strength=0.9)
sun((50, 0, 25), "#fff4e0", 3.0, 6)
rng = random.Random(5)
mb = MB(2)
mb.box("plaster", (0, 3, -0.5), (600, 14, 1.0))
K.house2(mb, (-94, 0, 0), 0.0, 7.4, 6.0, 3.3, 1, rng, open_door=0.0, lit=False)
K.great_hall(mb, (-72, 0, 0), 0.0, 25.0, 12.0, 5.8, False, rng)
mb.build("small")
import_hero((-104, -4, 0), math.pi / 2, "idle")
t60 = make_tree("t60", 60, 6.5, 3, n_roots=6, leaf_sub=2, crown=0.3)
t100 = make_tree("t100", 100, 13.0, 4, n_roots=7, leaf_sub=2, crown=0.3)
for o in t60.objs:
    o.location = (-25, 0, 0)
for o in t100.objs:
    o.location = (15, 0, 0)
T, objs, cmb, pts, arcs, sats, info = build_capital((100, 0, 0), 7, ground=lambda x, y: 0.0, sat=False, houses_ground=False, leaf_sub=2)
K.LIGHTS.clear()
bpy.context.scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
cd = bpy.data.cameras.new("c")
cd.type = "ORTHO"
cd.clip_start, cd.clip_end = 1, 2000
if MODE == "main":
    cd.ortho_scale = 282
    loc = (12, -500, 62)
    W, Hh = 1920, 1080
else:
    cd.ortho_scale = 52
    loc = (-82, -500, 12)
    W, Hh = 1280, 720
cam = bpy.data.objects.new("c", cd)
cam.location = loc
cam.rotation_euler = (math.radians(90), 0, 0)
bpy.context.scene.collection.objects.link(cam)
bpy.context.scene.camera = cam
setup_render(OUT, W, Hh, 24, exposure=0.0, glare=0)
bpy.context.scene.view_settings.view_transform = "Standard"
render()
print("done", time.time() - t0)
