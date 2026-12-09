"""anims_mocap: CMU mocap clips retargeted onto the shared humanoid rig (tools/blender/mocap/retarget.py writes
tools/blender/mocap/data/hero_clips.json), exported as a bone-only GLB like anims_weapons. The client merges
these clips over the procedural ones (EntityAnim.add_mocap_library). Licence: docs/MOCAP_LICENSE.md.

Review strips (front, front 3/4 and side, the hero body GLB rebound to a fresh rig):
blender -b --factory-startup -P tools/blender/characters/anims_mocap.py -- --out x.glb --review <dir>
    --body <humanoid_base.glb> [--clips a,b]
"""
import argparse
import json
import math
import os
import sys

import bpy
from mathutils import Quaternion, Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from hae import common as c  # noqa: E402
from hae import humanoid as h  # noqa: E402

CLIPS_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "mocap", "data", "hero_clips.json")


def parse():
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--review", default="")
    p.add_argument("--body", default="")
    p.add_argument("--clips", default="")
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:])


def add_stub(rig):
    mesh = bpy.data.meshes.new("AnimStub")
    mesh.from_pydata([(0, 0, 0.93), (0.001, 0, 0.93), (0, 0.001, 0.93)], [], [(0, 1, 2)])
    obj = bpy.data.objects.new("AnimStub", mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.vertex_groups.new(name="Hips").add([0, 1, 2], 1.0, "REPLACE")
    c.bind_mesh(obj, rig)


def key_clips(rig, data, names=None):
    """One NLA track per clip; keys every frame (quaternions relative to the rest, Hips location)."""
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    ad = rig.animation_data_create()
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    for name, clip in data.items():
        if names and name not in names:
            continue
        act = bpy.data.actions.new(name)
        ad.action = act
        for pb in rig.pose.bones:
            pb.rotation_quaternion = (1, 0, 0, 0)
            pb.location = (0, 0, 0)
        hips = rig.pose.bones["Hips"]
        for f, loc in enumerate(clip["hips_loc"]):
            for bone, qs in clip["bones"].items():
                pb = rig.pose.bones[bone]
                pb.rotation_quaternion = Quaternion(qs[f])
                pb.keyframe_insert("rotation_quaternion", frame=f)
            hips.location = Vector(loc)
            hips.keyframe_insert("location", frame=f)
        track = ad.nla_tracks.new()
        track.name = name
        track.strips.new(name, 0, act)
        ad.action = None
    return ad


def build(out):
    c.reset_scene()
    bpy.context.scene.frame_start = 0
    rig = h.make_rig()
    add_stub(rig)
    data = json.load(open(CLIPS_JSON))
    key_clips(rig, data)
    bpy.context.view_layer.objects.active = rig
    bpy.context.scene.frame_set(0)
    print("[hae] mocap " + " ".join(f"{n}={(len(d['hips_loc']) - 1) / d['fps']:.2f}s" for n, d in data.items()))
    c.export_glb(out, "NLA_TRACKS")


def review(args):
    import numpy as np
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = 30
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples = 8
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.32, 0.34, 0.38, 1)
    for name, energy, rot in (("key", 3.2, (50, 0, -35)), ("fill", 1.0, (65, 0, 130))):
        o = bpy.data.objects.new(name, bpy.data.lights.new(name, "SUN"))
        o.data.energy = energy
        o.rotation_euler = [math.radians(a) for a in rot]
        sc.collection.objects.link(o)
    bpy.ops.mesh.primitive_plane_add(size=6)
    floor = bpy.context.active_object
    fm = bpy.data.materials.new("floor")
    fm.diffuse_color = (0.18, 0.2, 0.17, 1)
    floor.data.materials.append(fm)
    # grid lines every 0.5 m make foot sliding visible
    for i in range(-6, 7):
        for axis in (0, 1):
            bpy.ops.mesh.primitive_cube_add(size=1)
            ln = bpy.context.active_object
            ln.scale = (6, 0.008, 0.002) if axis == 0 else (0.008, 6, 0.002)
            ln.location = (0, i * 0.5, 0.001) if axis == 0 else (i * 0.5, 0, 0.001)

    bpy.ops.import_scene.gltf(filepath=args.body)
    old = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    rig = h.make_rig()
    for o in list(bpy.data.objects):
        if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers):
            mw = o.matrix_world.copy()
            o.parent = rig
            o.matrix_world = mw
            for m in o.modifiers:
                if m.type == "ARMATURE":
                    m.object = rig
    bpy.data.objects.remove(old)
    data = json.load(open(CLIPS_JSON))
    want = [x for x in args.clips.split(",") if x] or list(data)
    ad = key_clips(rig, data, want)

    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2.4
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 300, 420
    sc.render.image_settings.file_format = "PNG"
    review_dir = os.path.abspath(args.review)
    os.makedirs(review_dir, exist_ok=True)
    views = {"front": ((0.0, -4.0, 1.0), (88, 0, 0)), "front34": ((-2.8, -3.0, 1.0), (86, 0, -43)),
             "side": ((-4.0, 0.0, 1.0), (88, 0, -90))}
    for name in want:
        clip = data[name]
        n = len(clip["hips_loc"]) - 1
        for t in ad.nla_tracks:
            t.mute = t.name != name
        frames = sorted({round(n * i / 7) for i in range(8)})
        rows = []
        for view, (loc, rot) in views.items():
            cam.location = Vector(loc)
            cam.rotation_euler = [math.radians(a) for a in rot]
            shots = []
            for f in frames:
                sc.frame_set(f)
                png = os.path.join(review_dir, f"_{name}_{view}_{f:03d}.png")
                sc.render.filepath = png
                bpy.ops.render.render(write_still=True)
                shots.append(png)
            imgs = [bpy.data.images.load(p) for p in shots]
            wpx, hpx = imgs[0].size
            row = np.concatenate([np.array(im.pixels[:], dtype=np.float32).reshape(hpx, wpx, 4) for im in imgs], 1)
            rows.append(row)
            for im, p in zip(imgs, shots):
                bpy.data.images.remove(im)
                os.remove(p)
        sheet = np.concatenate(rows[::-1], 0)  # pixel rows run bottom-up: the first view ends on top
        out = bpy.data.images.new(f"sheet_{name}", sheet.shape[1], sheet.shape[0])
        out.pixels = sheet.ravel()
        out.filepath_raw = os.path.join(review_dir, f"{name}.jpg")
        out.file_format = "JPEG"
        out.save()
        print(f"[hae] sheet {name} frames={frames}")


if __name__ == "__main__":
    a = parse()
    if a.review:
        review(a)
    else:
        build(a.out)
