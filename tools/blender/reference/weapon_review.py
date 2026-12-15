"""Weapon review renders: t1/t2 close-up side by side, hilt/head detail, iso game camera on the hero, stats.

blender -b --factory-startup -P tools/blender/reference/weapon_review.py -- --kind sword --hero <humanoid.glb>
    --out <dir> [--tiers 1,2]

Weapons are read from client/assets/generated/weapons/weapon_<kind>_t<tier>.glb and attached like
entity_view.gd (bone socket, origin = grip). Iso view mirrors client/world/iso_camera.gd (yaw 45, pitch 50, fov 30).
"""
import argparse
import json
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Vector

GEN = Path(__file__).resolve().parents[3] / "client" / "assets" / "generated" / "weapons"
SOCKET = {"sword": "Socket_WeaponR", "mace": "Socket_WeaponR", "staff": "Socket_WeaponR", "wand": "Socket_WeaponR", "bow": "Socket_ShieldL"}
DETAIL = {"sword": ((0, 0, .02), .42), "mace": ((0, 0, .7), .36), "staff": ((0, 0, 1.38), .42), "wand": ((0, 0, .45), .3), "bow": ((0, 0, 0), .5)}
CLOSE_AZ = {"sword": 20, "mace": 25, "staff": 25, "wand": 25, "bow": 55}


def parse():
    p = argparse.ArgumentParser()
    p.add_argument("--kind", required=True)
    p.add_argument("--hero", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--tiers", default="1,2")
    p.add_argument("--pose", default="idle:0")
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:])


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples = 64
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    for name, energy, rot, col in (("key", 3.2, (50, 0, -35), (1.0, .95, .88)), ("fill", .9, (65, 0, 130), (.8, .86, 1.0)),
                                   ("rim", 2.0, (110, 0, 180), (1.0, .97, .92))):
        o = bpy.data.objects.new(name, bpy.data.lights.new(name, "SUN"))
        o.data.energy, o.data.color, o.data.angle = energy, col, math.radians(3)
        o.rotation_euler = [math.radians(a) for a in rot]
        sc.collection.objects.link(o)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.clip_end = 500
    return sc, cam


def world(rgb, strength):
    bg = bpy.context.scene.world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*rgb, 1)
    bg.inputs[1].default_value = strength


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    new = [o for o in bpy.data.objects if o not in before]
    shapes = {pb.custom_shape for o in new if o.type == "ARMATURE" for pb in o.pose.bones if pb.custom_shape}
    for s in shapes:
        if s in new:
            new.remove(s)
        bpy.data.objects.remove(s, do_unlink=True)
    return new


def roots(objs):
    return [o for o in objs if o.parent is None or o.parent not in objs]


def aim(cam, target, az, el, dist):
    a, e = math.radians(az), math.radians(el)
    d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.location = Vector(target) + d * dist
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()


def render(path, res):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print(f"[review] {path}")


def set_action(arm, name, frame):
    act = next((a for a in bpy.data.actions if a.name == name or a.name.startswith(name)), None)
    if act is None:
        return False
    arm.animation_data_create()
    for t in arm.animation_data.nla_tracks:
        t.mute = True
    arm.animation_data.action = act
    if getattr(act, "slots", None) and len(act.slots):
        arm.animation_data.action_slot = act.slots[0]
    bpy.context.scene.frame_set(frame)
    return True


def stats(path, objs):
    meshes = [o for o in objs if o.type == "MESH"]
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
    imgs = {i.name: list(i.size) for m in meshes for s in m.material_slots if s.material and s.material.use_nodes
            for n in s.material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image for i in [n.image]}
    pts = [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    arms = [o for o in objs if o.type == "ARMATURE"]
    bsdf = [n for m in meshes for s in m.material_slots if s.material for n in s.material.node_tree.nodes
            if n.type == "BSDF_PRINCIPLED"]
    return {"glb": path.name, "tris": tris, "textures": imgs,
            "bbox_min_m": [round(x, 3) for x in lo], "bbox_max_m": [round(x, 3) for x in hi],
            "emission_strength": round(bsdf[0].inputs["Emission Strength"].default_value, 2) if bsdf else None,
            "armature": {a.name: [b.name for b in a.data.bones] for a in arms},
            "actions": sorted(a.name for a in bpy.data.actions if a.users or a.use_fake_user)}


def main():
    a = parse()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    tiers = [int(t) for t in a.tiers.split(",")]
    sc, cam = setup()
    report = []
    sets = []
    for i, t in enumerate(tiers):
        path = GEN / f"weapon_{a.kind}_t{t}.glb"
        objs = import_glb(path)
        report.append(stats(path, objs))
        sets.append(objs)
    width = max(r["bbox_max_m"][0] - r["bbox_min_m"][0] for r in report) + .25
    if a.kind == "bow":
        width = .55
    for i, objs in enumerate(sets):
        for r in roots(objs):
            r.location.x += (i - (len(sets) - 1) / 2) * width
    lo = Vector([min(r["bbox_min_m"][k] for r in report) for k in range(3)])
    hi = Vector([max(r["bbox_max_m"][k] for r in report) for k in range(3)])
    ctr = (lo + hi) / 2
    world((.42, .44, .47), .55)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = (hi.z - lo.z) * 1.1
    aim(cam, (0, 0, ctr.z), CLOSE_AZ[a.kind], 8, 20)
    render(out / f"{a.kind}_closeup.png", (900, 1400))
    tgt, span = DETAIL[a.kind]
    cam.data.ortho_scale = span
    for i in range(len(sets)):
        x = (i - (len(sets) - 1) / 2) * width
        aim(cam, (x + tgt[0], tgt[1], tgt[2]), CLOSE_AZ[a.kind], 12, 20)
        render(out / f"{a.kind}_t{tiers[i]}_detail.png", (1000, 1000))
    if a.kind == "bow":
        for i, objs in enumerate(sets):
            arm = next(o for o in objs if o.type == "ARMATURE")
            for j, other in enumerate(sets):
                for o in other:
                    o.hide_render = j != i and o.type == "MESH"
            set_action(arm, "bow_draw", 18)
            cam.data.ortho_scale = (hi.z - lo.z) * 1.1
            aim(cam, ((i - (len(sets) - 1) / 2) * width, 0, 0), 90, 5, 20)
            render(out / f"bow_t{tiers[i]}_drawn_side.png", (900, 1400))
            arm.animation_data.action = None
            for tr in arm.animation_data.nla_tracks:
                tr.mute = True
            for pb in arm.pose.bones:
                pb.location = (0, 0, 0)
                pb.rotation_quaternion = (1, 0, 0, 0)
    for objs in sets:
        for o in objs:
            o.hide_render = False
        for r in roots(objs):
            r.location.x = 0

    heroes = []
    for i, objs in enumerate(sets):
        hero = import_glb(Path(a.hero).resolve())
        rig = next(o for o in hero if o.type == "ARMATURE")
        for r in roots(hero):
            r.location.x = (i - (len(sets) - 1) / 2) * 1.1
        set_action(rig, a.pose.split(":")[0], int(a.pose.split(":")[1]))
        bone = SOCKET[a.kind] if SOCKET[a.kind] in rig.data.bones else "RightHand"
        for r in roots(objs):
            r.parent, r.parent_type, r.parent_bone = rig, "BONE", bone
            r.matrix_parent_inverse.identity()
            r.location = (0, -rig.data.bones[bone].length, 0)
            r.rotation_euler = (0, 0, 0)
        heroes.append(rig)
    bpy.context.scene.frame_set(int(a.pose.split(":")[1]))
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new("ground")
    me.from_pydata([(-40, -40, 0), (40, -40, 0), (40, 40, 0), (-40, 40, 0)], [], [(0, 1, 2, 3)])
    g = bpy.data.objects.new("ground", me)
    m = bpy.data.materials.new("ground")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.24, .31, .16, 1)
    me.materials.append(m)
    sc.collection.objects.link(g)
    world((.62, .68, .75), .8)
    cam.data.type = "PERSP"
    cam.data.sensor_fit = "VERTICAL"
    focus = Vector((0, 0, .9))
    cam.data.angle_y = math.radians(30)
    aim(cam, focus, 45, 50, 12)
    render(out / f"{a.kind}_iso12.png", (1280, 720))
    cam.data.angle_y = math.radians(9)
    render(out / f"{a.kind}_iso12_zoom.png", (900, 900))
    world((.06, .07, .12), .5)
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.05, .06, .08, 1)
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        o.data.energy *= .15
    render(out / f"{a.kind}_iso12_zoom_night.png", (900, 900))
    (out / f"{a.kind}_stats.json").write_text(json.dumps(report, indent=1))


main()
