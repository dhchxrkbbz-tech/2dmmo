"""Hero-only organic body for characters/humanoid_base.py (NPCs and armor keep the tube profiles in humanoid.py).

Anatomy is a signed distance field: smooth-unioned ellipsoid/round-cone muscle masses on the shared rig's joints,
clothing reliefs (belt, collar, cuffs, boot shaft) as local inflations. The field becomes an OpenVDB level set,
Blender meshes it (Volume to Mesh) and QuadriFlow retopologises it to an even quad mesh; weights are bone heat,
limited to 4 influences.
"""
import math
import os
import tempfile

import bmesh
import bpy
import numpy as np
import openvdb

from hae import common as c
from hae import humanoid as h

VOX = 0.004
LO = np.array([-0.66, -0.22, 0.0])
HI = np.array([0.66, 0.24, 1.80])
FRONT, UP = np.array([0.0, -1.0, 0.0]), np.array([0.0, 0.0, 1.0])
NECK_A, NECK_B, NECK_R = (0, 0.008, 1.45), (0, 0.012, 1.675), (0.06, 0.053)


def _n(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def frame(z_axis, y_hint=FRONT):
    """Rotation whose columns are the local x, y, z axes; local z along z_axis, local y towards y_hint."""
    z = _n(z_axis)
    x = _n(np.cross(y_hint, z))
    return np.stack([x, np.cross(z, x), z], 1)


def smin(a, b, k):
    hh = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - hh) + a * hh - k * hh * (1 - hh)


def ellipsoid(cen, r, rot=None):
    cen, r = np.asarray(cen, float), np.asarray(r, float)
    rot = np.eye(3) if rot is None else rot

    def f(p):
        q = (p - cen) @ rot
        k0 = np.linalg.norm(q / r, axis=-1)
        k1 = np.linalg.norm(q / (r * r), axis=-1)
        return k0 * (k0 - 1) / np.maximum(k1, 1e-9)
    ext = np.abs(rot) @ r
    return f, cen - ext, cen + ext


def rcone(a, b, r1, r2):
    """Round cone (capsule with different end radii) from a to b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ba = b - a
    l2 = ba @ ba
    rr = r1 - r2
    a2 = l2 - rr * rr
    il2 = 1.0 / l2

    def f(p):
        pa = p - a
        y = pa @ ba
        z = y - l2
        xv = pa * l2 - y[..., None] * ba
        x2 = np.sum(xv * xv, -1)
        y2, z2 = y * y * l2, z * z * l2
        k = np.sign(rr) * rr * rr * x2
        d_tip = np.sqrt(x2 + z2) * il2 - r2
        d_base = np.sqrt(x2 + y2) * il2 - r1
        d_side = (np.sqrt(np.maximum(x2 * a2 * il2, 0)) + y * rr) * il2 - r1
        return np.where(np.sign(z) * a2 * z2 > k, d_tip, np.where(np.sign(y) * a2 * y2 < k, d_base, d_side))
    m = max(r1, r2)
    return f, np.minimum(a, b) - m, np.maximum(a, b) + m


class Field:
    def __init__(self, vox=VOX, lo=LO, hi=HI):
        self.vox = vox
        self.lo = np.asarray(lo, float)
        self.n = (np.ceil((np.asarray(hi) - self.lo) / vox) + 1).astype(int)
        self.d = np.full(self.n, 1.0, np.float32)

    def _region(self, lo, hi):
        i0 = np.clip(np.floor((np.asarray(lo) - self.lo) / self.vox).astype(int), 0, self.n)
        i1 = np.clip(np.ceil((np.asarray(hi) - self.lo) / self.vox).astype(int) + 1, 0, self.n)
        sl = tuple(slice(a, b) for a, b in zip(i0, i1))
        axes = [self.lo[k] + np.arange(i0[k], i1[k]) * self.vox for k in range(3)]
        return sl, np.stack(np.meshgrid(*axes, indexing="ij"), -1)

    def add(self, prim, k):
        f, lo, hi = prim
        sl, p = self._region(lo - k - 0.01, hi + k + 0.01)
        self.d[sl] = smin(self.d[sl], f(p).astype(np.float32), k)

    def sub(self, prim, k):
        """Smooth subtraction (sockets, nostrils, mouth line)."""
        f, lo, hi = prim
        sl, p = self._region(lo - k - 0.005, hi + k + 0.005)
        self.d[sl] = -smin(-self.d[sl], f(p).astype(np.float32), k)

    def sample(self, pts):
        """Field value at the nearest voxel (outside the grid: +1)."""
        idx = np.rint((np.asarray(pts, float) - self.lo) / self.vox).astype(int)
        ok = np.all((idx >= 0) & (idx < self.n), axis=-1)
        out = np.ones(len(idx), np.float32)
        i = idx[ok]
        out[ok] = self.d[i[:, 0], i[:, 1], i[:, 2]]
        return out

    def clip(self, f, lo, hi):
        """Hard intersection with the region where f(p) < 0 inside the box (everything else in the box removed)."""
        sl, p = self._region(lo, hi)
        self.d[sl] = np.maximum(self.d[sl], f(p).astype(np.float32))

    def inflate(self, mask, amount, lo, hi):
        """Push the surface out by amount * mask(p) (0..1): clothing layers that hug the body exactly."""
        sl, p = self._region(lo, hi)
        self.d[sl] -= (amount * mask(p)).astype(np.float32)

    def blur(self, passes=1):
        for _ in range(passes):
            for ax in range(3):
                d = self.d
                self.d = (np.roll(d, 1, ax) + d + np.roll(d, -1, ax)) / 3.0

    def width_at(self, z, y=None, axis=0):
        """Half extent of the solid along x (axis 0) or y (axis 1) through the body centre line at height z."""
        lo = self.lo
        iz = int(round((z - lo[2]) / self.vox))
        if axis == 0:
            iy = int(round(((0.0 if y is None else y) - lo[1]) / self.vox))
            line = self.d[:, iy, iz]
            coords = lo[0] + np.arange(self.n[0]) * self.vox
        else:
            ix = int(round((0.0 - lo[0]) / self.vox))
            line = self.d[ix, :, iz]
            coords = lo[1] + np.arange(self.n[1]) * self.vox
        inside = coords[line < 0]
        return (inside.min(), inside.max()) if inside.size else (0.0, 0.0)


def _sstep(x, e0, e1):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def band(z, z0, z1, soft=0.003):
    return _sstep(z, z0 - soft, z0 + soft) * (1 - _sstep(z, z1 - soft, z1 + soft))


def arm_t(p, s):
    """Parameter along the straight shoulder->wrist line and distance from it."""
    sh, _, wr, _ = (np.array(v) for v in h._arm_pts(s))
    ax = wr - sh
    t = ((p - sh) @ ax) / (ax @ ax)
    q = sh + np.clip(t, 0, 1)[..., None] * ax
    return t, np.linalg.norm(p - q, axis=-1)


def leg_pts(s):
    hip = np.array([s * h.LEG_XH, 0.0, h.LEG_TOP])
    knee = np.array([s * h.leg_x(0.50), -0.004, 0.50])
    ankle = np.array([s * h.LEG_XA, h.FOOT_DY, h.LEG_ANKLE])
    return hip, knee, ankle


def sculpt():
    """The anatomy field. Units are metres; the character faces -Y, left is +X."""
    F = Field()
    E = lambda cen, r, rot=None, k=0.03: F.add(ellipsoid(cen, r, rot), k)
    C = lambda a, b, r1, r2, k=0.03: F.add(rcone(a, b, r1, r2), k)

    # Trunk: pelvis, abdomen, ribcage, upper back.
    E((0, 0.012, 0.945), (0.172, 0.122, 0.105), k=0.04)
    E((0, -0.008, 1.09), (0.142, 0.118, 0.14), k=0.06)
    E((0, 0.01, 1.30), (0.162, 0.124, 0.205), k=0.06)
    E((0, 0.05, 1.43), (0.165, 0.09, 0.10), k=0.05)
    for s in (1, -1):
        # Glutes, obliques, lats, pecs, traps, clavicles.
        E((s * 0.078, 0.068, 0.895), (0.088, 0.078, 0.102), frame((s * 0.15, 0.1, 1.0)), k=0.035)
        E((s * 0.105, -0.004, 1.05), (0.062, 0.092, 0.115), k=0.05)
        E((s * 0.118, 0.04, 1.29), (0.072, 0.088, 0.15), frame((s * 0.35, 0.0, 1.0)), k=0.05)
        E((s * 0.088, -0.058, 1.375), (0.1, 0.036, 0.062), frame((s * 0.45, 0.0, 1.0)), k=0.04)
        C((s * 0.045, 0.03, 1.525), (s * 0.175, 0.02, 1.478), 0.038, 0.03, k=0.045)
        C((s * 0.025, -0.058, 1.49), (s * 0.165, -0.032, 1.484), 0.012, 0.016, k=0.035)
    E((0, 0.0, 0.862), (0.09, 0.085, 0.06), k=0.04)

    # Neck with sternocleidomastoid ridges.
    # The head mesh (hero_head.py) wraps this same neck from the collar up, so the body neck stops inside it.
    C(NECK_A, (0, 0.0105, 1.566), NECK_R[0], 0.0565, k=0.03)
    for s in (1, -1):
        C((s * 0.034, -0.038, 1.505), (s * 0.026, 0.004, 1.65), 0.019, 0.017, k=0.02)

    for s in (1, -1):
        sh, el, wr, _ = (np.array(v) for v in h._arm_pts(s))
        a1, a2 = _n(el - sh), _n(wr - el)
        out = _n(UP - (UP @ a1) * a1)
        R1, R2 = frame(a1), frame(a2)
        # Upper arm: deltoid cap, biceps, triceps.
        E(sh + a1 * 0.035 + out * 0.016, (0.058, 0.068, 0.092), R1, k=0.04)
        C(sh + a1 * 0.02, el, 0.052, 0.041, k=0.03)
        E(sh + a1 * 0.155 + FRONT * 0.016, (0.036, 0.038, 0.085), R1, k=0.045)
        E(sh + a1 * 0.13 - FRONT * 0.018, (0.04, 0.04, 0.095), R1, k=0.045)
        # Forearm: elbow, brachioradialis mass near the elbow, slim wrist.
        E(el - FRONT * 0.012, (0.036, 0.034, 0.04), R2, k=0.02)
        C(el, wr, 0.043, 0.027, k=0.025)
        E(el + a2 * 0.075 + out * 0.006, (0.044, 0.04, 0.078), R2, k=0.04)

        hip, knee, ankle = leg_pts(s)
        l1, l2 = _n(knee - hip), _n(ankle - knee)
        L1, L2 = frame(l1), frame(l2)
        side = np.array([s, 0.0, 0.0])
        # Thigh: quads (rectus, vastus lateralis/medialis), hamstrings, adductors.
        C(hip + UP * 0.02, knee, 0.09, 0.052, k=0.04)
        E(hip + (knee - hip) * 0.42 + FRONT * 0.03, (0.064, 0.055, 0.17), L1, k=0.035)
        E(hip + (knee - hip) * 0.5 + side * 0.032, (0.05, 0.05, 0.15), L1, k=0.035)
        E(hip + (knee - hip) * 0.8 - side * 0.026 + FRONT * 0.016, (0.045, 0.042, 0.07), L1, k=0.03)
        E(hip + (knee - hip) * 0.4 - FRONT * 0.03, (0.06, 0.06, 0.17), L1, k=0.035)
        E(hip + (knee - hip) * 0.25 - side * 0.032, (0.055, 0.06, 0.12), L1, k=0.04)
        # Knee, shin, calf (two heads), ankle.
        E(knee + FRONT * 0.028, (0.04, 0.03, 0.046), L2, k=0.025)
        C(knee, ankle, 0.052, 0.034, k=0.03)
        E(knee + (ankle - knee) * 0.28 - FRONT * 0.03 + side * 0.012, (0.046, 0.046, 0.11), L2, k=0.03)
        E(knee + (ankle - knee) * 0.32 - FRONT * 0.026 - side * 0.016, (0.044, 0.044, 0.1), L2, k=0.03)
        E(ankle + np.array([0, -0.05, -0.04]), (0.045, 0.1, 0.035), frame((0, -1, 0), UP), k=0.03)

    F.blur(2)
    from hae import hero_cloth
    hero_cloth.dress(F)

    # Clothing reliefs that follow the body exactly: belt, collar, cuffs, boot shaft and its turned-down top.
    F.inflate(lambda p: band(p[..., 2], *BELT) * (np.abs(p[..., 0]) < 0.26), 0.009, (-0.3, -0.22, 0.98), (0.3, 0.24, 1.1))
    F.inflate(lambda p: band(p[..., 2], *COLLAR, 0.0015), 0.011, (-0.12, -0.12, 1.5), (0.12, 0.12, 1.6))
    for s in (1, -1):
        def cuff(p, s=s):
            t, dist = arm_t(p, s)
            return band(t, *CUFF, 0.012) * (dist < 0.09)
        sh, _, wr, _ = h._arm_pts(s)
        F.inflate(cuff, 0.006, np.minimum(sh, wr) - 0.1, np.maximum(sh, wr) + 0.1)
        x0, x1 = sorted((s * 0.08, s * 0.32))
        F.inflate(lambda p: band(p[..., 2], -0.1, BOOT_Z), 0.007, (x0, -0.22, 0.0), (x1, 0.24, 0.5))
        F.inflate(lambda p: band(p[..., 2], BOOT_Z, BOOT_TOP), 0.012, (x0, -0.22, 0.4), (x1, 0.24, 0.52))
    return F


# Region borders (metres / arm parameter); the mesh gets an edge loop on each, so colours change crisply.
BELT = (1.0, 1.075)
COLLAR = (1.53, 1.565)
COLLAR_SKIN = COLLAR[1] + 0.004  # the collar's flat top ring stays cloth; skin starts inside the head's neck
CUFF = (0.86, 0.94)
BOOT_Z, BOOT_TOP = 0.44, 0.49


def cut_regions(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)

    def cut(co, no, keep):
        faces = [f for f in bm.faces if keep(f.calc_center_median())]
        geom = set(faces)
        for f in faces:
            geom.update(f.edges)
            geom.update(f.verts)
        bmesh.ops.bisect_plane(bm, geom=list(geom), plane_co=co, plane_no=no, dist=1e-5)

    for z in BELT:
        cut((0, 0, z), (0, 0, 1), lambda p, z=z: abs(p.x) < 0.33 and abs(p.z - z) < 0.12)
    for z in (COLLAR[0], COLLAR_SKIN):
        cut((0, 0, z), (0, 0, 1), lambda p, z=z: abs(p.x) < 0.16 and abs(p.z - z) < 0.1)
    for z in (BOOT_Z, BOOT_TOP):
        cut((0, 0, z), (0, 0, 1), lambda p, z=z: abs(p.z - z) < 0.1)
    from hae import hero_cloth as hc
    cut((0, 0, hc.HEM_Z), (0, 0, 1), lambda p: abs(p.x) < 0.33 and abs(p.z - hc.HEM_Z) < 0.06)
    for yy in (hc.SIDE_Y - hc.SLIT_W * 0.85, hc.SIDE_Y + hc.SLIT_W * 0.85):
        cut((0, yy, 0), (0, 1, 0), lambda p: abs(p.x) > 0.1 and hc.HEM_Z - 0.01 < p.z < hc.HEM_Z + hc.SLIT_H + 0.01)
    for s in (1, -1):
        sh, _, wr, _ = (np.array(v) for v in h._arm_pts(s))
        ax = wr - sh
        for t in CUFF:
            cut(tuple(sh + ax * t), tuple(_n(ax)), lambda p, s=s: s * p.x > 0.3)
    # Cut faces can be concave n-gons whose centre lies outside them; triangles colour correctly.
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.to_mesh(obj.data)
    bm.free()


def field_to_mesh(F, name, target_faces, relax=3, mode="quad", symmetric=True, drop=None, detail=None):
    """mode "quad": QuadriFlow to ~target_faces even quads (body). mode "tri": symmetric collapse decimation to
    ~target_faces triangles, which keeps density where the surface curves (face: lids, nose, lips, ears)."""
    g = openvdb.FloatGrid(background=-1.0)
    g.copyFromArray((-F.d).astype(np.float32))
    v = F.vox
    g.transform = openvdb.createLinearTransform([[v, 0, 0, 0], [0, v, 0, 0], [0, 0, v, 0], [*F.lo, 1]])
    g.name = "density"
    path = os.path.join(tempfile.gettempdir(), f"hae_{name}.vdb")
    openvdb.write(path, grids=[g])
    bpy.ops.object.volume_import(filepath=path)
    vol = bpy.context.object
    obj = bpy.data.objects.new(name, bpy.data.meshes.new(name))
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new("v2m", "VOLUME_TO_MESH")
    mod.object, mod.threshold, mod.resolution_mode = vol, 0.0, "GRID"
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(vol, do_unlink=True)
    os.remove(path)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.faces.index_update()
    # Keep the largest shell: stray blobs and internal cavities would break retopology.
    islands, seen = [], set()
    for f0 in bm.faces:
        if f0.index in seen:
            continue
        stack, isl = [f0], []
        seen.add(f0.index)
        while stack:
            f = stack.pop()
            isl.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        islands.append(isl)
    islands.sort(key=len, reverse=True)
    strays = [f for isl in islands[1:] for f in isl]
    print(f"[hae] {name}: shells={len(islands)} dropped_faces={len(strays)}")
    bmesh.ops.delete(bm, geom=strays, context="FACES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bad = sum(1 for e in bm.edges if not e.is_manifold)
    print(f"[hae] {name}: nonmanifold_verts={sum(1 for v in bm.verts if not v.is_manifold)} faces={len(bm.faces)}")
    if bad and mode == "quad":
        raise RuntimeError(f"{name}: {bad} non-manifold edges before retopology")
    if drop is not None:
        # Faces hidden inside another part (e.g. the hair's inner side on the scalp) never reach the budget.
        faces = list(bm.faces)
        cen = np.array([f.calc_center_median() for f in faces])
        hide = drop(cen)
        bmesh.ops.delete(bm, geom=[f for f, hd in zip(faces, hide) if hd], context="FACES")
    if mode == "tri":
        bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    if mode == "tri":
        dec = obj.modifiers.new("dec", "DECIMATE")
        dec.ratio = min(1.0, target_faces / len(obj.data.polygons))
        dec.use_symmetry, dec.symmetry_axis = symmetric, "X"
        if detail is not None:
            # Collapse cost rises as the group weight falls (weight 0 = protected): keep density where
            # detail(points) -> 0..1 asks for it.
            co = np.empty(len(obj.data.vertices) * 3)
            obj.data.vertices.foreach_get("co", co)
            want = detail(co.reshape(-1, 3))
            vg = obj.vertex_groups.new(name="decimate")
            for i, w in enumerate(1.0 - want):
                vg.add([i], float(w), "REPLACE")
            dec.vertex_group, dec.vertex_group_factor = vg.name, 12.0
        bpy.ops.object.modifier_apply(modifier=dec.name)
        if detail is not None:
            obj.vertex_groups.remove(obj.vertex_groups["decimate"])
        return obj
    dense = bpy.data.objects.new(name + "_dense", obj.data.copy())
    bpy.context.scene.collection.objects.link(dense)
    # Dense Volume to Mesh output can fail QuadriFlow's consistency check (sliver faces); collapse passes fix it.
    for faces in (80000, 50000, 30000):
        dec = obj.modifiers.new("dec", "DECIMATE")
        dec.ratio = min(1.0, faces / len(obj.data.polygons))
        bpy.ops.object.modifier_apply(modifier=dec.name)
        r = bpy.ops.object.quadriflow_remesh(target_faces=target_faces, use_mesh_symmetry=False, use_preserve_sharp=False,
                                             use_preserve_boundary=False, seed=7)
        if r == {"FINISHED"}:
            break
    else:
        raise RuntimeError("quadriflow failed")
    # QuadriFlow leaves pinched folds; relax the quads and snap them back onto the dense surface.
    for _ in range(relax):
        sm = obj.modifiers.new("relax", "SMOOTH")
        sm.factor, sm.iterations = 0.5, 4
        bpy.ops.object.modifier_apply(modifier=sm.name)
        sw = obj.modifiers.new("snap", "SHRINKWRAP")
        sw.target, sw.wrap_method = dense, "NEAREST_SURFACEPOINT"
        bpy.ops.object.modifier_apply(modifier=sw.name)
    bpy.data.objects.remove(dense, do_unlink=True)
    return obj


def region_color(p, cols):
    """Base colour of a face centre: skin, tunic, cuff, collar, belt, pants, boot, boot top."""
    from hae import hero_cloth as hc
    acc = hc.accessory_color(p, cols)
    if acc is not None:
        return acc
    x, y, z = p
    for s in (1, -1):
        t, dist = arm_t(np.array(p), s)
        if s * x > 0.3 and dist < 0.11 and 0 <= t <= 1.05:
            return cols["skin"] if t > CUFF[1] else cols["cuff"] if t > CUFF[0] else cols["tunic"]
    if z > COLLAR_SKIN:
        return cols["skin"]
    if z > COLLAR[0]:
        return cols["cuff"]
    if BELT[0] <= z <= BELT[1]:
        return cols["belt"]
    if z > BELT[0]:
        return cols["tunic"]
    if z > hc.HEM_Z and abs(x) < 0.33 and hc.slit(np.array(p)) < 0.5:
        return cols["tunic"]
    if BOOT_Z <= z <= BOOT_TOP:
        return cols["boot_top"]
    if z < BOOT_Z:
        return cols["boot"]
    return cols["pants"]


def drop_faces(obj, hide):
    """Delete faces whose centres satisfy hide(centres [N,3]) -> bool [N] (geometry covered by another part)."""
    me = obj.data
    cen = np.empty(len(me.polygons) * 3)
    me.polygons.foreach_get("center", cen)
    mask = hide(cen.reshape(-1, 3))
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(mask)[0]], context="FACES")
    bm.to_mesh(me)
    bm.free()
    return int(mask.sum())


def limit_weights(obj, limit):
    """Keep the strongest `limit` influences per vertex and normalise them to 1."""
    groups = obj.vertex_groups
    for v in obj.data.vertices:
        ws = sorted(((g.weight, g.group) for g in v.groups if g.weight > 1e-4), reverse=True)
        keep = ws[:limit]
        total = sum(w for w, _ in keep) or 1.0
        for g in list(v.groups):
            groups[g.group].remove([v.index])
        for w, gi in keep:
            groups[gi].add([v.index], w / total, "REPLACE")


def build_body(rig, cols, target_faces=2350):
    F = sculpt()
    obj = field_to_mesh(F, "HeroBody", target_faces)
    me = obj.data
    cut_regions(obj)
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    for poly in me.polygons:
        col = c.rgba(region_color(tuple(poly.center), cols))
        for li in poly.loop_indices:
            attr.data[li].color = col
    heat_weights(obj, rig)
    # The head mesh wraps the neck from the collar up; body faces there would only poke through it.
    bm = bmesh.new()
    bm.from_mesh(me)
    near = [f for f in bm.faces if abs(f.calc_center_median().x) < 0.16 and abs(f.calc_center_median().z - COLLAR_SKIN) < 0.05]
    geom = set(near)
    for f in near:
        geom.update(f.edges)
        geom.update(f.verts)
    bmesh.ops.bisect_plane(bm, geom=list(geom), plane_co=(0, 0, COLLAR_SKIN), plane_no=(0, 0, 1))
    hidden = [f for f in bm.faces if f.calc_center_median().z > COLLAR_SKIN and abs(f.calc_center_median().x) < 0.12]
    bmesh.ops.delete(bm, geom=hidden, context="FACES")
    bm.to_mesh(me)
    bm.free()
    return obj, F


def heat_weights(obj, rig, bones=None):
    """Bone heat weights on a closed mesh (optionally only `bones`), at most 4 normalised influences, unparented."""
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    for b in rig.data.bones:
        unwanted = not b.use_deform or (bones is not None and b.name not in bones)
        if unwanted and b.name in obj.vertex_groups:
            obj.vertex_groups.remove(obj.vertex_groups[b.name])
    limit_weights(obj, 4)
    for m in list(obj.modifiers):
        obj.modifiers.remove(m)
    mw = obj.matrix_world.copy()
    obj.parent = None
    obj.matrix_world = mw
