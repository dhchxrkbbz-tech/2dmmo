"""Review renders of posed creature GLBs next to the hero (run in Blender: -P this -- <outdir> <scale> <glb> [view ...]).

view = az:action:frame (az degrees, 0 = front). Writes <outdir>/<glb stem>_<index>.png (800 x 800, EEVEE).
"""
import math
import os
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
outdir, scale, glb = argv[0], float(argv[1]), argv[2]
views = [v.split(":") for v in argv[3:]] or [["0", "idle", "0"], ["-35", "idle", "0"], ["-45", "run", "6"], ["-35", "attack", "8"]]
hero_glb = os.path.join(os.path.dirname(glb), "..", "..", "..", "..", "client", "assets", "generated", "characters", "humanoid_base.glb")
hero_glb = os.path.normpath(hero_glb) if os.path.exists(os.path.normpath(hero_glb)) else \
    r"C:/Users/valentin.adam/Desktop/sajat/2dmmo/client/assets/generated/characters/humanoid_base.glb"

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.render.resolution_x, scene.render.resolution_y = 800, 800
scene.render.film_transparent = False
world = bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.42, 0.45, 0.5, 1)
bg.inputs[1].default_value = 0.9


def load(path, x):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    roots = [o for o in new if o.parent is None]
    for r in roots:
        r.location.x += x
    return arm, roots


def pose(arm, action, frame):
    if not arm.animation_data:
        return
    for t in arm.animation_data.nla_tracks:
        t.mute = True
    act = next((a for a in bpy.data.actions if a.name.split("|")[-1] == action and any(
        a.name == s.action.name for t in arm.animation_data.nla_tracks for s in t.strips if s.action)), None)
    if act is None:
        act = next((a for a in bpy.data.actions if a.name.split("|")[-1] == action), None)
    arm.animation_data.action = act
    if act is not None and act.slots:
        arm.animation_data.action_slot = act.slots[0]
    scene.frame_set(int(frame))


arm_c, roots_c = load(glb, 0.0)
for r in roots_c:
    r.scale = (scale, scale, scale)
arm_h, roots_h = load(hero_glb, 1.5 * max(1.0, scale))
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.2
sun.data.color = (1.0, 0.92, 0.8)
sun.rotation_euler = (math.radians(55), 0, math.radians(30))
scene.collection.objects.link(sun)
fill = bpy.data.objects.new("fill", bpy.data.lights.new("fill", "SUN"))
fill.data.energy = 0.9
fill.data.color = (0.6, 0.7, 1.0)
fill.rotation_euler = (math.radians(70), 0, math.radians(-150))
scene.collection.objects.link(fill)
cam_d = bpy.data.cameras.new("cam")
cam_d.type = "ORTHO"
cam = bpy.data.objects.new("cam", cam_d)
scene.collection.objects.link(cam)
scene.camera = cam

top = 2.1 * max(scale, 1.0) + (0.9 if "lich" in glb else 0.0)
cx = 0.75 * max(1.0, scale)
cam_d.ortho_scale = max(top * 1.12, 2.9 * max(1.0, scale))
cam_d.clip_end = 100
stem = os.path.splitext(os.path.basename(glb))[0]
for i, (az, action, frame) in enumerate(views):
    pose(arm_h, "idle", 0)
    pose(arm_c, action, frame)
    a, el = math.radians(float(az)), math.radians(14)
    d = Vector((math.sin(a) * math.cos(el), -math.cos(a) * math.cos(el), math.sin(el)))
    ctr = Vector((cx, 0, top * 0.45))
    cam.location = ctr + d * 30
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(outdir, f"{stem}_{i}.png")
    bpy.ops.render.render(write_still=True)
