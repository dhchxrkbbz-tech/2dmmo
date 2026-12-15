"""Review renders of a quadruped GLB next to the hero (scale) and clip frames: python via blender -b -P ... -- <glb> <hero.glb> <outdir> <name>

Writes <name>_side.png, <name>_tq.png (animal + hero), <name>_walk{0..2}.png, <name>_run{0..2}.png, <name>_attack{0..2}.png."""
import math
import sys

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
glb, hero, outdir, name = args[:4]
ONLY_STILLS = len(args) > 4
W, H = 640, 400


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (.62, .68, .72, 1)
    bg.inputs[1].default_value = .8
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.2
    sun.data.color = (1, .92, .78)
    sun.rotation_euler = (math.radians(52), 0, math.radians(-40))
    sc.collection.objects.link(sun)
    mesh = bpy.data.meshes.new("g")
    mesh.from_pydata([(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)], [], [(0, 1, 2, 3)])
    ground = bpy.data.objects.new("ground", mesh)
    mat = bpy.data.materials.new("g")
    mat.diffuse_color = (.30, .36, .22, 1)
    ground.data.materials.append(mat)
    sc.collection.objects.link(ground)
    cam_d = bpy.data.cameras.new("cam")
    cam_d.type = "ORTHO"
    cam = bpy.data.objects.new("cam", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return sc, cam


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    return new, next(o for o in new if o.type == "ARMATURE")


def look(cam, target, az, el, scale):
    a, e = math.radians(az), math.radians(el)
    d = Vector((-math.cos(a) * math.cos(e), -math.sin(a) * math.cos(e), math.sin(e)))
    cam.location = Vector(target) + d * 30
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = scale
    cam.data.clip_end = 100


def pose(arm, clip, frame):
    ad = arm.animation_data
    for t in ad.nla_tracks:
        t.mute = True
    act = ACTS[clip]
    ad.action = act
    bpy.context.scene.frame_set(int(frame))
    return act


def shot(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


sc, cam = setup()
hero_objs, hero_arm = load(hero)
acts_before = set(bpy.data.actions)
objs, arm = load(glb)
ACTS = {a.name.split("|")[-1].split(".0")[0]: a for a in bpy.data.actions if a not in acts_before}
hero_arm.data.pose_position = "REST"
hero_arm.animation_data_clear() if hero_arm.animation_data else None
for o in hero_objs:
    if o.parent is None:
        o.location = (0, -1.7, 0)
        o.rotation_euler = (0, 0, math.pi)
print("[hae] clips", " ".join(f"{k}={int(v.frame_range[1])}" for k, v in sorted(ACTS.items())))
arm.data.pose_position = "REST"
for o in hero_objs:
    o.hide_render = False
look(cam, (0, -.85, .95), 0, 8, 4.4)
shot(f"{outdir}/{name}_side.png")
arm.data.pose_position = "POSE"
pose(arm, "idle", 0)
look(cam, (0, -.85, .95), 38, 14, 4.6)
shot(f"{outdir}/{name}_tq.png")
if ONLY_STILLS:
    sys.exit(0)
for o in hero_objs:
    o.hide_render = True
for clip, tag in (("walk", "walk"), ("run", "run"), ("attack", "attack")):
    act = ACTS.get(clip)
    if act is None:
        continue
    n = int(act.frame_range[1])
    frames = {"attack": [n * .2, n * .38, n * .6]}.get(tag, [0, n / 3, 2 * n / 3])
    for i, f in enumerate(frames):
        pose(arm, clip, f)
        look(cam, (0, 0, .75), 0, 6, 3.6)
        shot(f"{outdir}/{name}_{tag}{i}.png")
