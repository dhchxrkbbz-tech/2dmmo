"""Shared pieces for the wild-animal mobs (deer, rabbit, boar) on the wolf quadruped rig (live-world animals)."""
import math

import bpy

from hae import common as c
from hae import quadruped as q


def legs(mb, fur, lower, hoof, radii, haunch, shoulder, hoof_len=.095):
    """Four legs on the shared rig. radii = (upper front, upper hind, lower start, lower end)."""
    for pre, s, pts, base in (("FL", 1, q.FRONT, "F"), ("FR", -1, q.FRONT, "F"), ("HL", 1, q.HIND, "H"),
                              ("HR", -1, q.HIND, "H")):
        x = s * q.LEG_X
        (y0, z0), (y1, z1), (y2, z2), (y3, z3) = pts
        lo, pw = [(0, f"{pre}_Lower")], [(0, f"{pre}_Paw")]
        r0 = radii[0] if base == "F" else radii[1]
        mb.tube((x, y0, z0), (x, y1, z1), [(0, r0, r0), (1, radii[2], radii[2])], 8, [(0, f"{pre}_Upper")], fur)
        mb.ellipsoid((x, y1, z1), (radii[2],) * 3, 8, 4, lo, fur)
        mb.tube((x, y1, z1), (x, y2, z2), [(0, radii[2], radii[2]), (1, radii[3], radii[3])], 8, lo, lower)
        mb.ellipsoid((x, y2, z2), (radii[3] * 1.15,) * 3, 8, 4, pw, lower)
        mb.tube((x, y2, z2), (x, y3 + hoof_len, z3 + .03), [(0, radii[3], radii[3]), (1, radii[3] * 1.15, radii[3] * 1.15)], 8, pw,
                lower)
        mb.ellipsoid((x, y3 + hoof_len * .4, z3 + .035), (radii[3] * 1.5, hoof_len, .04), 8, 4, pw, hoof)
        if base == "H":
            mb.ellipsoid((s * haunch[0], y0 + .02, haunch[1]), haunch[2:], 12, 6, [(0, f"{pre}_Upper")], fur)
        else:
            mb.ellipsoid((s * shoulder[0], y0 - .02, shoulder[1]), shoulder[2:], 10, 5, [(0, f"{pre}_Upper")], fur)


def paint(mb, fur, belly, dark, spots=False):
    ref = {k: c.rgba(v)[:3] for k, v in (("fur", fur), ("belly", belly), ("dark", dark))}
    near = lambda col, k, r=.07: sum((a - b) ** 2 for a, b in zip(col[:3], ref[k])) < r * r
    for v, col in list(mb.colors.items()):
        if not v.is_valid:
            continue
        x, y, z = v.co
        if not any(near(col, k) for k in ref):
            continue
        k = 1 + .13 * math.sin(55 * y + 9 * x) * math.sin(23 * z + 3 * y) + .07 * math.sin(31 * y - 17 * z + 5 * x)
        r, g, b, a = col
        if near(col, "fur"):
            t = max(0.0, min(1.0, (.62 - z) / .17)) * (1 if abs(x) < .21 else .5)
            d = max(0.0, min(1.0, (z - .86) / .12))
            for tgt, w in ((c.rgba(belly), t), (c.rgba(dark), d * .5)):
                r, g, b = (r + (tgt[0] - r) * w, g + (tgt[1] - g) * w, b + (tgt[2] - b) * w)
            if spots and math.sin(38 * y + 5 * x) * math.sin(31 * z + 7 * x) > .78 and .6 < z < .98:
                r, g, b = r * 1.35, g * 1.3, b * 1.25
        mb.colors[v] = (r * k * 1.03, g * k, b * k * .97, a)


def finish(mb, name, scale, moss=.1):
    """Paint-free tail of the pipeline: resize, bake, rig, animate, export."""
    for v in mb.bm.verts:
        v.co.x *= scale[0]
        v.co.y *= scale[1]
        v.co.z *= scale[2]
    body = mb.to_object("Body")
    loose = [v.index for v in body.data.vertices if not v.groups]
    if loose:
        grp = body.vertex_groups.get("Spine") or body.vertex_groups.new(name="Spine")
        grp.add(loose, 1.0, "REPLACE")
    body.data.materials.append(c.painted_vertex_material(f"mat_{name}"))
    c.finalize(body)
    c.smart_uv(body)
    c.bake_albedo(body, 1024, ao=.55, wear=("wild", {"moss": moss}), island=.15, pbr="full")
    body.data.color_attributes.remove(body.data.color_attributes["Col"])
    rig = q.make_rig(scale)
    c.bind_mesh(body, rig)
    bpy.context.view_layer.objects.active = rig
    q.animate(rig)
    bpy.context.scene.frame_set(0)
    print(f"[hae] tris={c.tri_count()}")
    c.export_glb(c.parse_out(), "NLA_TRACKS")
