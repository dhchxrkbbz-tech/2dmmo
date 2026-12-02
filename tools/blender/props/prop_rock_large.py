"""prop_rock_large: chunky boulder, footprint radius ~1.5 m to match the region collision at scale 1."""
import bmesh
import bpy

from hae import common as c

c.reset_scene()
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.4)
obj = bpy.context.active_object
obj.name = obj.data.name = "prop_rock_large"

bm = bmesh.new()
bm.from_mesh(obj.data)
for v in bm.verts:
    jitter = 0.85 + 0.3 * ((hash((round(v.co.x, 3), round(v.co.y, 3))) % 100) / 100)
    v.co.x *= jitter
    v.co.y *= jitter
    v.co.z = max(v.co.z * 0.7, -0.15) + 0.15
bm.to_mesh(obj.data)
bm.free()

obj.data.materials.append(c.painted_material("mat_prop_rock_large", "#5E574E", "stone"))
c.finalize(obj)
c.smart_uv(obj)
c.bake_albedo(obj, 512, wear="wild")
print(f"[hae] tris={c.tri_count()}")
c.export_glb(c.parse_out())
