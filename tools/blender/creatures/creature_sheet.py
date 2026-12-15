"""Creature review tiles: blender -b -P creature_sheet.py -- --out <dir> --glbs a.glb b.glb ...
Per GLB: front and 3/4 at rest, run frame 4 and attack frame 8 (png tiles named <id>_<view>.png); compose with sheet_compose.py."""
import math
import os
import sys

import bpy

import types

_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "reference", "hero_review.py")).read()
hr = types.ModuleType("hero_review")
exec(compile(_src.rsplit("\nmain()", 1)[0], "hero_review.py", "exec"), hr.__dict__)

argv = sys.argv[sys.argv.index("--") + 1:]
out = os.path.abspath(argv[argv.index("--out") + 1])
glbs = argv[argv.index("--glbs") + 1:]
os.makedirs(out, exist_ok=True)
hr.setup_scene()
hr.add_lights()
hr.set_world((0.42, 0.44, 0.47), 0.55)
bpy.context.scene.render.resolution_percentage = 100
for path in glbs:
    name = os.path.splitext(os.path.basename(path))[0]
    before = set(bpy.data.objects)
    objs = hr.import_glb(os.path.abspath(path))
    rig = next(o for o in objs if o.type == "ARMATURE")
    hr.drop_bone_shapes()
    for view, az, pose in (("front", 0, ""), ("tq", 35, ""), ("run", 35, "run:4"), ("attack", 35, "attack:8")):
        hr.apply_pose(rig, pose)
        meshes = [o for o in bpy.data.objects if o.type == "MESH" and o in objs]
        mn, mx = hr.mesh_bbox(meshes)
        ctr = (mn + mx) / 2
        span = 2.3 if "npc" in name else 2.1
        hr.ortho(ctr, az, 6, span, (450, 700))
        hr.render(os.path.join(out, f"{name}_{view}.png"))
    hr.apply_pose(rig, "")
    from mathutils import Vector
    sc = rig.matrix_world.to_scale().x
    hd = rig.matrix_world @ rig.pose.bones["Head"].head + Vector((0, -0.05 * sc if "goblin" in name else 0, 0.2 * sc))
    hr.ortho(hd, 30, 6, 0.55 * sc, (450, 450))
    hr.render(os.path.join(out, f"{name}_head.png"))
    for o in list(bpy.data.objects):
        if o in before:
            continue
        bpy.data.objects.remove(o, do_unlink=True)
