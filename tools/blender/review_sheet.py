import bpy, sys, os, math, glob
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
out, cols, elev, files = argv[0], int(argv[1]), float(argv[2]), argv[3:]

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
scene.render.film_transparent = False
world = bpy.data.worlds.new("w"); scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.6, 0.65, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.6

x = 0.0; row_z = 0.0; row_h = 0.0; i = 0; spans = []
for f in files:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f)
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if o.type == "ARMATURE":
            o.data.pose_position = "REST"
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in new if o.type == "MESH" for c in o.bound_box]
    if not pts:
        continue
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    size = mx - mn
    roots = [o for o in new if o.parent is None]
    if i % cols == 0 and i:
        row_z -= row_h * 1.35 + 0.3; x = 0.0; row_h = 0.0
    off = Vector((x - mn.x, -(mn.y + size.y / 2), row_z - mn.z))
    for r in roots:
        r.location += off
    x += size.x * 1.25 + 0.3
    row_h = max(row_h, size.z)
    i += 1

bpy.context.view_layer.update()
pts = [o.matrix_world @ Vector(c) for o in bpy.data.objects if o.type == "MESH" for c in o.bound_box]
mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
c = (mn + mx) / 2

sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.5
sun.rotation_euler = (math.radians(50), 0, math.radians(35))
scene.collection.objects.link(sun)

cam_d = bpy.data.cameras.new("cam"); cam_d.type = "ORTHO"
cam = bpy.data.objects.new("cam", cam_d); scene.collection.objects.link(cam); scene.camera = cam
az, el = math.radians(-30), math.radians(elev)
d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
cam.location = c + d * 100
cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
span = max(mx.x - mn.x, (mx.z - mn.z) * 1.6) * 1.08
cam_d.ortho_scale = span
cam_d.clip_end = 500
scene.render.filepath = out
bpy.ops.render.render(write_still=True)
