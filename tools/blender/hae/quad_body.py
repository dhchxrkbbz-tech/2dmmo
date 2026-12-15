"""Organic quadruped body: anatomy from hae/quad_species.py becomes a signed distance field (smooth-unioned
ellipsoids and round cones), OpenVDB + Volume to Mesh + QuadriFlow make an even quad mesh (same chain as the hero),
bone-heat weights skin it to the rig from hae/quadruped.py."""
import bpy
import numpy as np

from hae import hero_body as hb
from hae.quad_species import P


def sculpt(sp):
    pts = [pt for k in ("sp", "tail") for pt in sp[k]] + sp["F"] + sp["H"] + [sp["nose"], sp["neck_end"]]
    arr = np.array([P(*pt) for pt in pts])
    lo = arr.min(0) - np.array([max(sp["lxf"], sp["lxh"]) + .26, .3, .06])
    hi = arr.max(0) + np.array([max(sp["lxf"], sp["lxh"]) + .26, .3, .3])
    lo[2] = -0.02
    F = hb.Field(sp["vox"], lo, hi)
    for pr in sp["prims"]:
        if pr[0] == "e":
            _, (s, z), r, x, k = pr
            for sx in ((1, -1) if x else (1,)):
                F.add(hb.ellipsoid((sx * x, -s, z), r), k)
        else:
            _, a, b, r0, r1, mirror, k = pr
            for sx in ((1, -1) if mirror else (1,)):
                F.add(hb.rcone((sx * a[2], -a[0], a[1]), (sx * b[2], -b[0], b[1]), r0, r1), k)
    tail = sp["tail"]
    for i in range(3):
        F.add(hb.rcone(P(*tail[i]), P(*tail[i + 1]), sp["tail_r"][i], sp["tail_r"][i + 1]), .03)
    for key, lx in (("F", sp["lxf"]), ("H", sp["lxh"])):
        pts, rad = sp[key], sp[key + "_r"]
        for sx in (1, -1):
            for i in range(4):
                a, b = pts[i], pts[i + 1]
                F.add(hb.rcone((sx * lx, -a[0], a[1]), (sx * lx, -b[0], b[1]), rad[i], rad[i + 1]), .025)
    F.blur(1)
    return F


def build(sp, rig, exclude=("Jaw", "Ear_L", "Ear_R")):
    F = sculpt(sp)
    obj = hb.field_to_mesh(F, "Body_" + sp["name"], sp["quads"])
    obj.name = obj.data.name = "BodyMesh"
    weigh(obj, rig, exclude)
    return obj, F


def weigh(obj, rig, exclude):
    """Bone-heat weights (<= 4 influences). Bones that own no body geometry are switched off while heating; vertices
    heat leaves ungrouped fall back to their nearest bone segment."""
    off = [b for b in rig.data.bones if b.name in exclude]
    for b in off:
        b.use_deform = False
    hb.heat_weights(obj, rig)
    for b in off:
        b.use_deform = True
    me = obj.data
    miss = [v.index for v in me.vertices if not v.groups]
    print(f"[hae] unweighted_verts={len(miss)}")
    if miss:
        segs = [(b.name, np.array(b.head_local), np.array(b.tail_local)) for b in rig.data.bones
                if b.use_deform and b.name not in exclude]
        for i in miss:
            p = np.array(me.vertices[i].co)
            best = min(segs, key=lambda s: _seg_dist(p, s[1], s[2]))
            (obj.vertex_groups.get(best[0]) or obj.vertex_groups.new(name=best[0])).add([i], 1.0, "REPLACE")


def _seg_dist(p, a, b):
    ab = b - a
    t = np.clip((p - a) @ ab / max(ab @ ab, 1e-9), 0, 1)
    return np.linalg.norm(p - (a + ab * t))
