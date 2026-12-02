"""terrain_grass_01: 4 x 4 m tileable grass tile (periodic procedural albedo, 1024 px)."""
import bmesh
import bpy
import numpy as np

from hae import common as c

c.reset_scene()
SIZE = 1024
rng = np.random.default_rng(11)
ys, xs = np.mgrid[0:SIZE, 0:SIZE] / SIZE


def periodic(octaves):
    out = np.zeros((SIZE, SIZE))
    for freq, amp in octaves:
        for _ in range(4):
            fx, fy = rng.integers(1, freq + 1, 2) * rng.choice([-1, 1], 2)
            out += amp * np.cos(2 * np.pi * (fx * xs + fy * ys) + rng.uniform(0, 6.28))
    return out / (1e-6 + sum(4 * a for _, a in octaves) / 2)


base = np.clip(0.5 + periodic([(3, 0.3), (7, 0.4), (16, 0.5), (40, 0.3)]), 0, 1)
dark, mid, light = (np.array(c.rgba(k)[:3]) for k in ("#5C8A33", "grass", "grass_light"))
t = base[..., None]
img = np.where(t < 0.5, dark + (mid - dark) * (t * 2), mid + (light - mid) * ((t - 0.5) * 2))
for _ in range(9000):
    px, py = rng.integers(0, SIZE, 2)
    ln = rng.integers(5, 14)
    shade = rng.choice([0.92, 1.08])
    for k in range(ln):
        img[(py - k) % SIZE, (px + k // 4) % SIZE] = np.clip(img[(py - k) % SIZE, (px + k // 4) % SIZE] * shade, 0, 1)
img = np.clip(img, 0, 1)
rgba = np.dstack([img, np.ones((SIZE, SIZE))])
image = bpy.data.images.new("terrain_grass_01_albedo", SIZE, SIZE)
image.pixels = rgba.astype(np.float32).ravel()
image.pack()

mat = bpy.data.materials.new("mat_terrain_grass_01")
mat.use_nodes = True
nt = mat.node_tree
bsdf = nt.nodes["Principled BSDF"]
bsdf.inputs["Roughness"].default_value = 1.0
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = image
nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

bm = bmesh.new()
bm.loops.layers.uv.verify()
bmesh.ops.create_grid(bm, x_segments=4, y_segments=4, size=2.0, calc_uvs=True)
mesh = bpy.data.meshes.new("terrain_grass_01")
bm.to_mesh(mesh)
bm.free()
obj = bpy.data.objects.new("terrain_grass_01", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.data.materials.append(mat)
print(f"[hae] tris={c.tri_count()}")
c.export_glb(c.parse_out())
