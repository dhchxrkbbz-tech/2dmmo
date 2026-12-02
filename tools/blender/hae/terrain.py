"""Shared helpers for 4 x 4 m tileable terrain tiles."""
import bmesh
import bpy
import numpy as np

from hae import common as c

SIZE = 1024


def grid():
    return np.mgrid[0:SIZE, 0:SIZE] / SIZE


def periodic_noise(rng, octaves, waves=4):
    ys, xs = grid()
    out = np.zeros((SIZE, SIZE))
    for freq, amp in octaves:
        for _ in range(waves):
            fx, fy = rng.integers(1, freq + 1, 2) * rng.choice([-1, 1], 2)
            out += amp * np.cos(2 * np.pi * (fx * xs + fy * ys) + rng.uniform(0, 6.28))
    return out / (1e-6 + sum(waves * a for _, a in octaves) / 2)


def ramp(t, colors):
    """Piecewise-linear colour ramp over t in 0..1 from a list of hex colours."""
    cols = [np.array(c.rgba(k)[:3]) for k in colors]
    t = np.clip(t, 0, 1)[..., None] * (len(cols) - 1)
    i = np.clip(t.astype(int), 0, len(cols) - 2)
    f = t - i
    stack = np.stack(cols)
    return stack[i[..., 0]] * (1 - f) + stack[i[..., 0] + 1] * f


def wrap_pixel(img, x, y, shade):
    img[y % SIZE, x % SIZE] = np.clip(img[y % SIZE, x % SIZE] * shade, 0, 1)


def write_tile(name: str, img) -> None:
    rgba = np.dstack([np.clip(img, 0, 1), np.ones((SIZE, SIZE))])
    image = bpy.data.images.new(f"{name}_albedo", SIZE, SIZE)
    image.pixels = rgba.astype(np.float32).ravel()
    image.pack()
    mat = bpy.data.materials.new(f"mat_{name}")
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
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(mat)
    print(f"[hae] tris={c.tri_count()}")
    c.export_glb(c.parse_out())


def soft_dabs(img, rng, count, radius, strength):
    """Isotropic soft light/dark dabs (wrapping), the tileable replacement for directional strokes."""
    r2 = int(radius * 2)
    ax = np.arange(-r2, r2 + 1)
    kern = np.exp(-(ax[None, :] ** 2 + ax[:, None] ** 2) / (2.0 * radius ** 2))
    for _ in range(count):
        px, py = rng.integers(0, SIZE, 2)
        sign = rng.choice([-1.0, 1.0])
        ys = (py + ax) % SIZE
        xs = (px + ax) % SIZE
        img[np.ix_(ys, xs)] *= (1.0 + sign * strength * rng.uniform(0.5, 1.0) * kern)[..., None]
    return img


def voronoi(rng, n, stretch=0.25):
    """Periodic Voronoi: returns (edge distance d2-d1, cell id) over the tile grid."""
    ys, xs = grid()
    pts = (np.stack(np.meshgrid(np.arange(n), np.arange(n)), -1) + rng.uniform(0.15, 0.85, (n, n, 2))) / n
    d1 = np.full(xs.shape, 9.0)
    d2 = np.full(xs.shape, 9.0)
    cell = np.zeros(xs.shape, int)
    for gy in range(n):
        for gx in range(n):
            px, py = pts[gy, gx]
            dx = np.abs(xs - px)
            dy = np.abs(ys - py)
            dx = np.minimum(dx, 1 - dx)
            dy = np.minimum(dy, 1 - dy)
            sx = 1.0 + stretch * np.sin(gx + 2 * gy)
            d = np.sqrt((dx * sx) ** 2 + (dy / sx) ** 2) * n
            closer = d < d1
            d2 = np.where(closer, d1, np.minimum(d2, d))
            cell = np.where(closer, gy * n + gx, cell)
            d1 = np.where(closer, d, d1)
    return d2 - d1, cell
