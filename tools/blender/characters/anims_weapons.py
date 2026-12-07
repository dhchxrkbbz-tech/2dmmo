"""anims_weapons: weapon-type attack and ability clips on the shared humanoid rig, exported as a bone-only GLB
(a one-triangle stub mesh gives Godot a skin so tracks resolve onto the Skeleton3D). The client merges these
clips into the character's AnimationPlayer; bone names come from hae/humanoid.py.

Review strips (a body GLB is imported and posed with the same clips):
blender -b --factory-startup -P tools/blender/characters/anims_weapons.py -- --out x.glb --review <dir>
    --body <humanoid_base.glb> [--weapon <glb>:<BoneName>] [--clips a,b]
"""
import argparse
import math
import os
import sys

import bpy
from mathutils import Vector

from hae import common as c
from hae import humanoid as h
from hae import weapon_anims as wa


def make_hold(rig):
    def hold(name, keys, interpolation="BEZIER"):
        clip = c.Clip(rig, name, interpolation)
        for frame, kw in keys:
            rot, loc = h.pose(**kw)
            clip.key(frame, rot, loc)
        clip.push()
    return hold


def add_stub(rig):
    mesh = bpy.data.meshes.new("AnimStub")
    mesh.from_pydata([(0, 0, 0.93), (0.001, 0, 0.93), (0, 0.001, 0.93)], [], [(0, 1, 2)])
    obj = bpy.data.objects.new("AnimStub", mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.vertex_groups.new(name="Hips").add([0, 1, 2], 1.0, "REPLACE")
    c.bind_mesh(obj, rig)


def parse():
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--review", default="")
    p.add_argument("--body", default="")
    p.add_argument("--weapon", default="")
    p.add_argument("--clips", default="")
    p.add_argument("--frames", default="")
    p.add_argument("--cam", default="front34", choices=["front34", "side"])
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:])


def build(out):
    c.reset_scene()
    bpy.context.scene.frame_start = 0
    rig = h.make_rig()
    add_stub(rig)
    wa.animate_weapons(make_hold(rig))
    bpy.context.view_layer.objects.active = rig
    bpy.context.scene.frame_set(0)
    print("[hae] anims " + " ".join(f"{n}={f[0] / wa.FPS:.2f}s@{f[1] / wa.FPS:.2f}" for n, f in wa.CLIPS.items()))
    c.export_glb(out, "NLA_TRACKS")


def review(args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = 30
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples = 16
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.32, 0.34, 0.38, 1)
    bg.inputs[1].default_value = 1.0
    for name, energy, rot in (("key", 3.2, (50, 0, -35)), ("fill", 1.0, (65, 0, 130))):
        o = bpy.data.objects.new(name, bpy.data.lights.new(name, "SUN"))
        o.data.energy = energy
        o.rotation_euler = [math.radians(a) for a in rot]
        sc.collection.objects.link(o)

    bpy.ops.import_scene.gltf(filepath=args.body)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    rig.animation_data_clear()
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    wa.animate_weapons(make_hold(rig))
    ad = rig.animation_data
    tracks = {t.name: t for t in ad.nla_tracks}

    weapon = None
    if args.weapon:
        path, bone = args.weapon.rsplit(":", 1)
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=path)
        new = [o for o in bpy.data.objects if o not in before]
        weapon = (new, bone)

    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2.5
    sc.collection.objects.link(cam)
    sc.camera = cam
    if args.cam == "side":
        cam.location = Vector((-4.0, 0.0, 1.15))
        cam.rotation_euler = (math.radians(86), 0, math.radians(-90))
    else:
        cam.location = Vector((-2.8, -3.0, 1.15))
        cam.rotation_euler = (math.radians(86), 0, math.radians(-43))
    sc.render.resolution_x, sc.render.resolution_y = 360, 480

    args.review = os.path.abspath(args.review)
    os.makedirs(args.review, exist_ok=True)
    want = [x for x in args.clips.split(",") if x] or list(wa.CLIPS)
    for name in want:
        n, imp = wa.CLIPS[name]
        for t in ad.nla_tracks:
            t.mute = t.name != name
        frames = sorted({0, round(imp * 0.7), imp, imp + round((n - imp) * 0.35), imp + round((n - imp) * 0.7), n})
        if args.frames:
            frames = [int(x) for x in args.frames.split(",")]
        while len(frames) < 6:
            frames.append(frames[-1])
        shots = []
        for f in frames:
            sc.frame_set(f)
            bpy.context.view_layer.update()
            if weapon:
                pb = rig.pose.bones[weapon[1]]
                for o in weapon[0]:
                    if o.parent is None:
                        o.matrix_world = rig.matrix_world @ pb.matrix
            png = os.path.join(args.review, f"_{name}_{f:02d}.png")
            sc.render.filepath = png
            bpy.ops.render.render(write_still=True)
            shots.append(png)
        imgs = [bpy.data.images.load(p) for p in shots]
        wpx, hpx = imgs[0].size
        import numpy as np
        strip = np.zeros((hpx, wpx * 6, 4), dtype=np.float32)
        for i, im in enumerate(imgs):
            strip[:, i * wpx:(i + 1) * wpx] = np.array(im.pixels[:], dtype=np.float32).reshape(hpx, wpx, 4)
        out = bpy.data.images.new(f"strip_{name}", wpx * 6, hpx)
        out.pixels = strip.ravel()
        out.filepath_raw = os.path.join(args.review, f"{name}.png" if args.cam == "front34" else f"{name}_side.png")
        out.file_format = "PNG"
        out.save()
        for p in shots:
            os.remove(p)
        print(f"[hae] strip {name} frames={frames}")


if __name__ == "__main__":
    a = parse()
    if a.review:
        review(a)
    else:
        build(a.out)
