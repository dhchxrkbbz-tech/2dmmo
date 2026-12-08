"""Hero character review renders: turnaround, close-ups, iso game camera, silhouettes, stats.

blender -b --factory-startup -P tools/blender/reference/hero_review.py -- --glb <body.glb> --out <dir>
    [--equip <armor_or_weapon.glb> ...] [--views front,back,...] [--pose <clip>:<frame>]

Same camera, light and render settings on every run, so before/after sets compare 1:1.
Iso views mirror client/world/iso_camera.gd (yaw 45 deg, pitch 50 deg, fov 30, 12-30 m).
"""
import argparse
import json
import math
import os
import sys

import bpy
from mathutils import Vector

ALL_VIEWS = ["front", "back", "left", "right", "threequarter", "face", "eyes", "face34", "hands", "cloth",
             "iso12", "iso20", "iso30", "sil_front", "sil_side", "sil64", "bg_test"]
WEAPON_SOCKET = {"sword": "Socket_WeaponR", "mace": "Socket_WeaponR", "staff": "Socket_WeaponR",
                 "bow": "Socket_ShieldL", "shield": "Socket_ShieldL", "tome": "Socket_ShieldL", "quiver": "Socket_Back"}
# Mirrors client/entities/entity_view.gd (WEAPON/OFFHAND socket table).


def parse():
    p = argparse.ArgumentParser()
    p.add_argument("--glb", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--equip", nargs="*", default=[])
    p.add_argument("--views", default=",".join(ALL_VIEWS))
    p.add_argument("--pose", default="")
    p.add_argument("--prefix", default="")
    p.add_argument("--no-normal-map", action="store_true", help="unlink normal maps (geometry-only shading check)")
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:])


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples = 64
    sc.view_settings.view_transform = "Standard"
    sc.render.film_transparent = False
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    return sc


def set_world(rgb, strength):
    bg = bpy.context.scene.world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*rgb, 1)
    bg.inputs[1].default_value = strength


def add_lights():
    def sun(name, energy, rot, color=(1, 1, 1)):
        o = bpy.data.objects.new(name, bpy.data.lights.new(name, "SUN"))
        o.data.energy, o.data.color = energy, color
        o.data.angle = math.radians(3)
        o.rotation_euler = [math.radians(a) for a in rot]
        bpy.context.scene.collection.objects.link(o)
        return o
    return [sun("key", 3.2, (50, 0, -35), (1.0, 0.95, 0.88)),
            sun("fill", 0.9, (65, 0, 130), (0.8, 0.86, 1.0)),
            sun("rim", 2.0, (110, 0, 180), (1.0, 0.97, 0.92))]


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


def drop_bone_shapes():
    """The glTF importer adds an 'Icosphere' bone display shape; it is not part of the asset."""
    shapes = {pb.custom_shape for o in bpy.data.objects if o.type == "ARMATURE" for pb in o.pose.bones if pb.custom_shape}
    for o in shapes:
        bpy.data.objects.remove(o, do_unlink=True)


def attach_equipment(rig, path):
    """Skinned armor joins the body rig (like entity_view.gd); weapons go on their socket bone."""
    new = import_glb(path)
    name = os.path.basename(path).lower()
    kind = next((k for k in WEAPON_SOCKET if k in name), None)
    meshes = [o for o in new if o.type == "MESH"]
    arms = [o for o in new if o.type == "ARMATURE"]
    for m in meshes:
        mw = m.matrix_world.copy()
        mods = [md for md in m.modifiers if md.type == "ARMATURE"]
        if mods and kind is None:
            m.parent = rig
            for md in mods:
                md.object = rig
            m.matrix_world = mw
        else:
            bone = WEAPON_SOCKET.get(kind, "Socket_WeaponR")
            if bone not in rig.data.bones:
                bone = "RightHand"
            m.parent, m.parent_type, m.parent_bone = rig, "BONE", bone
            m.matrix_parent_inverse.identity()
            m.location = (0, -rig.data.bones[bone].length, 0)
            m.rotation_euler = (0, 0, 0)
    names = [o.name for o in new if o.type == "EMPTY"]
    drop_bone_shapes()
    for a in arms:
        bpy.data.objects.remove(a, do_unlink=True)
    for n in names:
        o = bpy.data.objects.get(n)
        if o and not o.children:
            bpy.data.objects.remove(o, do_unlink=True)


def apply_pose(rig, spec):
    if not spec:
        rig.data.pose_position = "REST"
        return
    clip, frame = spec.split(":")
    act = next((a for a in bpy.data.actions if a.name == clip or a.name.endswith("|" + clip) or a.name.startswith(clip)), None)
    if act is None:
        raise SystemExit(f"clip {clip} not found")
    rig.data.pose_position = "POSE"
    rig.animation_data_create()
    for t in list(rig.animation_data.nla_tracks):
        t.mute = True
    rig.animation_data.action = act
    bpy.context.scene.frame_set(int(frame))


def mesh_bbox(objs):
    pts = []
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        if o.type != "MESH" or o.hide_render:
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        pts += [ev.matrix_world @ v.co for v in me.vertices]
        ev.to_mesh_clear()
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def camera():
    sc = bpy.context.scene
    if sc.camera:
        return sc.camera
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    return cam


def aim(cam, target, az, el, dist):
    # az 0 = in front of the character (it faces -Y), +90 = its left side.
    a, e = math.radians(az), math.radians(el)
    d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.location = target + d * dist
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()


def ortho(target, az, el, span, res):
    sc = bpy.context.scene
    cam = camera()
    cam.data.type, cam.data.ortho_scale = "ORTHO", span
    cam.data.clip_end = 500
    sc.render.resolution_x, sc.render.resolution_y = res
    aim(cam, target, az, el, 50)


def persp(target, az, el, dist, res, fov=30.0):
    sc = bpy.context.scene
    cam = camera()
    cam.data.type = "PERSP"
    cam.data.sensor_fit = "VERTICAL"
    cam.data.angle_y = math.radians(fov)
    cam.data.clip_end = 500
    sc.render.resolution_x, sc.render.resolution_y = res
    aim(cam, target, az, el, dist)


def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print(f"[review] {path}")


def ground(rgb):
    me = bpy.data.meshes.new("ground")
    me.from_pydata([(-40, -40, 0), (40, -40, 0), (40, 40, 0), (-40, 40, 0)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new("ground", me)
    m = bpy.data.materials.new("ground")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*rgb, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    me.materials.append(m)
    bpy.context.scene.collection.objects.link(o)
    return o


def silhouette_mode(objs, on, saved={}):
    if on:
        black = bpy.data.materials.get("sil") or bpy.data.materials.new("sil")
        black.use_nodes = True
        nt = black.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs[0].default_value = (0, 0, 0, 1)
        nt.links.new(em.outputs[0], out.inputs[0])
        for o in objs:
            if o.type == "MESH":
                saved[o.name] = list(o.data.materials)
                for i in range(len(o.data.materials)):
                    o.data.materials[i] = black
    else:
        for o in objs:
            if o.name in saved:
                for i, m in enumerate(saved[o.name]):
                    o.data.materials[i] = m


def stats(objs, rig):
    dg = bpy.context.evaluated_depsgraph_get()
    meshes = [o for o in objs if o.type == "MESH"]
    tris, mats, imgs, maxinf = 0, set(), {}, 0
    for o in meshes:
        tris += sum(len(p.vertices) - 2 for p in o.data.polygons)
        for m in o.data.materials:
            if m:
                mats.add(m.name)
                if m.use_nodes:
                    for n in m.node_tree.nodes:
                        if n.type == "TEX_IMAGE" and n.image:
                            imgs[n.image.name] = list(n.image.size)
        for v in o.data.vertices:
            maxinf = max(maxinf, sum(1 for g in v.groups if g.weight > 1e-4))
    mn, mx = mesh_bbox(meshes)
    return {
        "meshes": [o.name for o in meshes], "triangles": tris, "materials": sorted(mats), "images": imgs,
        "max_influences": maxinf,
        "bones": [b.name for b in rig.data.bones] if rig else [],
        "actions": sorted(a.name for a in bpy.data.actions),
        "bbox_min": [round(x, 4) for x in mn], "bbox_max": [round(x, 4) for x in mx],
    }


def main():
    a = parse()
    a.out = os.path.abspath(a.out)
    os.makedirs(a.out, exist_ok=True)
    setup_scene()
    objs = import_glb(os.path.abspath(a.glb))
    rig = next((o for o in objs if o.type == "ARMATURE"), None)
    names = [o.name for o in objs]
    drop_bone_shapes()
    objs = [bpy.data.objects[n] for n in names if n in bpy.data.objects]
    for e in a.equip:
        attach_equipment(rig, os.path.abspath(e))
    if any(os.path.basename(e).startswith("helmet") for e in a.equip):
        for o in objs:
            if o.name == "Hair":
                o.hide_render = True  # mirrors the client hiding the "Hair" node under a helmet
    apply_pose(rig, a.pose)
    if a.no_normal_map:
        for m in bpy.data.materials:
            if m.use_nodes:
                for l in [l for l in m.node_tree.links if l.to_node.type == "NORMAL_MAP"]:
                    m.node_tree.links.remove(l)
    if not a.equip and not a.pose:
        with open(os.path.join(a.out, a.prefix + "stats.json"), "w") as f:
            json.dump(stats(objs, rig), f, indent=1)
    lights = add_lights()
    scene_objs = [o for o in bpy.data.objects if o.type == "MESH"]
    mn, mx = mesh_bbox(scene_objs)
    c = (mn + mx) / 2
    h = max(mx.z - mn.z, (mx - mn).xy.length * 1.1)
    bone = lambda n: rig.matrix_world @ rig.pose.bones[n].head if rig and n in rig.pose.bones else c
    views = a.views.split(",")
    out = lambda n: os.path.join(a.out, a.prefix + n + ".png")
    neutral = (0.42, 0.44, 0.47)
    set_world(neutral, 0.55)
    tall = (900, 1400)
    for v, az in (("front", 0), ("back", 180), ("left", 90), ("right", -90), ("threequarter", 35)):
        if v in views:
            ortho(c, az, 6, h * 1.12, tall)
            render(out(v))
    head = bone("Head") + Vector((0, 0, 0.1))
    if "face" in views:
        ortho(head, 0, 4, 0.42, (1000, 1000))
        render(out("face"))
    if "eyes" in views:
        ortho(bone("Head") + Vector((0, 0, 0.133)), 0, 3, 0.13, (1600, 700))
        render(out("eyes"))
    if "nose" in views:
        nose = Vector((0, -0.12, 1.672))
        ortho(nose, 90, 0, 0.09, (1000, 1000))
        render(out("nose_side"))
        ortho(nose, 60, -10, 0.09, (1000, 1000))
        render(out("nose_low"))
    if "face34" in views:
        ortho(head, 35, 6, 0.42, (1000, 1000))
        render(out("face34"))
    if "hands" in views:
        hr, hl = bone("RightHand"), bone("LeftHand")
        ortho(hr + Vector((0, 0, -0.08)), -60, 10, 0.34, (1000, 1000))
        render(out("hands_r"))
        ortho(hl + Vector((0, 0, -0.08)), 60, 10, 0.34, (1000, 1000))
        render(out("hands_l"))
    if "feet" in views:
        foot = bone("LeftFoot") + Vector((0, -0.05, 0.02))
        for tag, az, el in (("feet34", 35, 12), ("feet_side", 90, 4), ("feet_top", 20, 55)):
            ortho(foot, az, el, 0.3, (1000, 1000))
            render(out(tag))
    if "cloth" in views:
        ortho(bone("Spine") + Vector((0, 0, 0.12)), 30, 8, 0.9, (1000, 1000))
        render(out("cloth"))
        ortho(bone("LeftLowerLeg"), 25, 8, 0.7, (1000, 1000))
        render(out("cloth_legs"))
    if any(v.startswith("iso") for v in views):
        g = ground((0.24, 0.31, 0.16))
        set_world((0.62, 0.68, 0.75), 0.8)
        focus = Vector((c.x, c.y, mn.z + 0.9))
        for d in (12, 20, 30):
            if f"iso{d}" in views:
                persp(focus, 45, 50, d, (1920, 1080))
                render(out(f"iso{d}"))
        bpy.data.objects.remove(g, do_unlink=True)
    sil = [v for v in views if v.startswith("sil")]
    if sil:
        set_world((1, 1, 1), 1.0)
        silhouette_mode(scene_objs, True)
        if "sil_front" in views:
            ortho(c, 0, 0, h * 1.12, tall)
            render(out("sil_front"))
        if "sil_side" in views:
            ortho(c, 90, 0, h * 1.12, tall)
            render(out("sil_side"))
        if "sil64" in views:
            ortho(c, 35, 30, h * 1.0, (48, 64))
            render(out("sil64"))
        silhouette_mode(scene_objs, False)
    if "bg_test" in views:
        for name, rgb in (("grass", (0.24, 0.31, 0.16)), ("stone", (0.36, 0.35, 0.33)), ("sand", (0.62, 0.52, 0.36)), ("night", (0.06, 0.07, 0.12))):
            g = ground(rgb)
            set_world(tuple(x * 1.4 for x in rgb), 0.6)
            persp(Vector((c.x, c.y, mn.z + 0.9)), 45, 50, 20, (480, 480), fov=12)
            render(out(f"bg_{name}"))
            bpy.data.objects.remove(g, do_unlink=True)


main()
