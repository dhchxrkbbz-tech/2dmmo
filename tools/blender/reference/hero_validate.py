"""Hero GLB technical validation: bones, sockets, clips, influences, meshes, tris, bbox, materials, textures, integrity.

blender -b --factory-startup -P tools/blender/reference/hero_validate.py -- --glb <hero.glb> [--baseline <old.glb>] [--out <report.json>]

Prints a table (baseline column when --baseline is given) and writes the full JSON to --out.
Exits 1 when a hero limit (LIMITS) is violated. Read-only: never modifies the GLBs.
"""
import argparse
import json
import os
import sys

import bmesh
import bpy
import numpy as np

# Hero limits: (label, key, predicate, text)
LIMITS = [
    ("bones", "bone_count", lambda v: v == 26, "== 26"),
    ("sockets", "socket_count", lambda v: v == 4, "== 4"),
    ("clips", "clip_count", lambda v: v == 30, "== 30"),
    ("max influences", "max_influences", lambda v: v <= 4, "<= 4"),
    ("materials", "material_count", lambda v: v == 1, "== 1"),
    ("total tris", "total_tris", lambda v: v <= 12000, "<= 12000"),
    ("unweighted verts", "unweighted_verts", lambda v: v == 0, "== 0"),
]


def parse():
    p = argparse.ArgumentParser()
    p.add_argument("--glb", required=True)
    p.add_argument("--baseline", default="")
    p.add_argument("--out", default="hero_validation.json")
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:])


def inspect(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    res = {"file": os.path.basename(path), "bytes": os.path.getsize(path)}
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    mw = rig.matrix_world
    bones = sorted(b.name for b in rig.data.bones)
    res["bone_count"] = len(bones)
    res["sockets"] = {b.name: [round(v, 4) for v in mw @ b.head_local] for b in rig.data.bones if b.name.startswith("Socket")}
    res["socket_count"] = len(res["sockets"])
    res["clips"] = sorted(a.name.split("|")[-1] for a in bpy.data.actions)
    res["clip_count"] = len(res["clips"])
    # Icosphere is the importer's bone-shape helper, not part of the hero.
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.name != "Icosphere"]
    res["meshes"] = {}
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for o in meshes:
        me = o.data
        maxinf = unweighted = 0
        wsum_err = 0.0
        for v in me.vertices:
            ws = [g.weight for g in v.groups if g.weight > 1e-6]
            maxinf = max(maxinf, len(ws))
            if ws:
                wsum_err = max(wsum_err, abs(sum(ws) - 1.0))
            else:
                unweighted += 1
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)  # weld UV-seam duplicates
        bm.normal_update()
        n0 = np.array([f.normal[:] for f in bm.faces])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.normal_update()
        n1 = np.array([f.normal[:] for f in bm.faces])
        flipped = int((np.einsum("ij,ij->i", n0, n1) < 0).sum())
        nonman = sum(1 for e in bm.edges if not e.is_manifold)
        boundary = sum(1 for e in bm.edges if e.is_boundary)
        zero = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
        bm.free()
        co = np.array([(o.matrix_world @ v.co)[:] for v in me.vertices])
        lo, hi = np.minimum(lo, co.min(0)), np.maximum(hi, co.max(0))
        res["meshes"][o.name] = {
            "tris": sum(len(p.vertices) - 2 for p in me.polygons), "verts": len(me.vertices),
            "max_influences": maxinf, "max_weight_sum_error": round(wsum_err, 6), "unweighted_verts": unweighted,
            "nonmanifold_edges": nonman, "boundary_edges": boundary, "zero_area_faces": zero, "flipped_faces": flipped,
            "materials": [m.name for m in me.materials]}
    ms = res["meshes"].values()
    res["total_tris"] = sum(m["tris"] for m in ms)
    res["max_influences"] = max(m["max_influences"] for m in ms)
    res["unweighted_verts"] = sum(m["unweighted_verts"] for m in ms)
    res["bbox_min"] = [round(float(x), 4) for x in lo]
    res["bbox_max"] = [round(float(x), 4) for x in hi]
    res["height_m"] = round(float(hi[2] - lo[2]), 4)
    res["materials"] = sorted(m.name for m in bpy.data.materials)
    res["material_count"] = len(res["materials"])
    res["images"] = {i.name: list(i.size) for i in bpy.data.images}
    return res


def rows(r):
    out = [("file", r["file"]), ("bytes", r["bytes"])]
    out += [(label, r[key]) for label, key, _, _ in LIMITS]
    out += [("height m", r["height_m"]), ("bbox min", r["bbox_min"]), ("bbox max", r["bbox_max"]),
            ("textures", ", ".join(f"{n} {s[0]}x{s[1]}" for n, s in r["images"].items()))]
    for n, m in r["meshes"].items():
        out.append((f"mesh {n}", f"{m['tris']} tris, nonmanifold {m['nonmanifold_edges']}, boundary {m['boundary_edges']}, "
                                 f"zero-area {m['zero_area_faces']}, flipped {m['flipped_faces']}, weight err {m['max_weight_sum_error']}"))
    return out


def main():
    a = parse()
    res = {"hero": inspect(os.path.abspath(a.glb))}
    if a.baseline:
        res["baseline"] = inspect(os.path.abspath(a.baseline))
    base = dict(rows(res["baseline"])) if a.baseline else {}
    print("\n%-18s %-60s %s" % ("check", "hero", "baseline" if a.baseline else ""))
    for k, v in rows(res["hero"]):
        print("%-18s %-60s %s" % (k, str(v)[:60], str(base.get(k, ""))[:60]))
    bad = [(label, text) for label, key, ok, text in LIMITS if not ok(res["hero"][key])]
    res["violations"] = [f"{label} {text}" for label, text in bad]
    print("\nLIMITS:", "OK" if not bad else "FAIL " + "; ".join(res["violations"]))
    with open(a.out, "w") as f:
        json.dump(res, f, indent=1)
    sys.exit(1 if bad else 0)


main()
