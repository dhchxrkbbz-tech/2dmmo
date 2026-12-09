"""Thread-count independent collapse decimation for the hero build.

The Decimate modifier's result depends on Blender's thread count (-t): identical input meshes decimate differently at
-t 1, 2 and 4, so the GLB would differ per machine. run() therefore decimates in a child Blender fixed to -t 1.
The edge order of meshes built by Blender's parallel edge builder (from_pydata, QuadriFlow) also varies with -t and
changes later float sums (Smooth modifier) and bmesh split order, so canonical() rebuilds a mesh through bmesh.
"""
import os
import subprocess
import sys
import tempfile

import bmesh
import bpy
import numpy as np


def _rebuild(me, co, loops, sizes):
    bm = bmesh.new()
    verts = [bm.verts.new(p) for p in co.tolist()]
    for f in np.split(loops, np.cumsum(sizes)[:-1]):
        bm.faces.new([verts[i] for i in f])
    me.clear_geometry()
    bm.to_mesh(me)
    bm.free()


def canonical(obj):
    """Rebuild obj.data with thread-count independent edge order (same vertices and faces)."""
    me = obj.data
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    loops = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", loops)
    sizes = np.fromiter((len(p.vertices) for p in me.polygons), np.int32, len(me.polygons))
    _rebuild(me, co.reshape(-1, 3), loops, sizes)


def run(obj, ratio, symmetric=False, weights=None, factor=1.0):
    """Collapse-decimate obj.data in place. weights: per-vertex 0..1 (0 = protected), applied with `factor`."""
    me = obj.data
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    loops = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", loops)
    sizes = np.fromiter((len(p.vertices) for p in me.polygons), np.int32, len(me.polygons))
    tmp = tempfile.mkdtemp(prefix="hae_dec_")
    src, dst = os.path.join(tmp, "in.npz"), os.path.join(tmp, "out.npz")
    np.savez(src, co=co.reshape(-1, 3), loops=loops, sizes=sizes, weights=np.asarray(weights if weights is not None else []),
             args=np.array([ratio, symmetric, factor], np.float64))
    subprocess.run([bpy.app.binary_path, "-t", "1", "-b", "--factory-startup", "-noaudio", "--python-exit-code", "1",
                    "-P", __file__, "--", src, dst], check=True, stdout=subprocess.DEVNULL)
    with np.load(dst) as z:
        out = {k: z[k] for k in z.files}
    _rebuild(me, out["co"], out["loops"], out["sizes"])
    for f in (src, dst):
        os.remove(f)
    os.rmdir(tmp)


def _child(src, dst):
    d = np.load(src)
    ratio, symmetric, factor = d["args"]
    me = bpy.data.meshes.new("dec")
    me.from_pydata(d["co"].tolist(), [], [f.tolist() for f in np.split(d["loops"], np.cumsum(d["sizes"])[:-1])])
    obj = bpy.data.objects.new("dec", me)
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new("dec", "DECIMATE")
    mod.ratio, mod.use_symmetry, mod.symmetry_axis = float(ratio), bool(symmetric), "X"
    if len(d["weights"]):
        vg = obj.vertex_groups.new(name="decimate")
        for i, w in enumerate(d["weights"]):
            vg.add([i], float(w), "REPLACE")
        mod.vertex_group, mod.vertex_group_factor = vg.name, float(factor)
    res = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    co = np.empty(len(res.vertices) * 3, np.float32)
    res.vertices.foreach_get("co", co)
    loops = np.empty(len(res.loops), np.int32)
    res.loops.foreach_get("vertex_index", loops)
    sizes = np.fromiter((len(p.vertices) for p in res.polygons), np.int32, len(res.polygons))
    np.savez(dst, co=co.reshape(-1, 3), loops=loops, sizes=sizes)


if __name__ == "__main__":
    _child(*sys.argv[sys.argv.index("--") + 1:])
