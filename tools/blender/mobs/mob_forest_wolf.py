"""mob_forest_wolf: chunky stylized wolf with painted fur on the shared quadruped rig (ART-010)."""
import math

import bpy

from hae import common as c
from hae import quadruped as q

FUR, BELLY, DARK, EAR = "#6E655A", "#A89E8C", "#3E3830", "#2E2822"
N = 14

c.reset_scene()
scene = bpy.context.scene
scene.frame_start = 0
mb = c.MeshBuilder()
HB = [(0, "Head")]

# Body: Y-axis tube, rx = vertical radius, ry = lateral radius.
mb.tube((0, .48, .72), (0, -.42, .80),
        [(0, 0, 0), (.05, .17, .15), (.22, .24, .19), (.45, .23, .16), (.72, .29, .2), (.92, .25, .17), (1, 0, 0)], 16,
        [(0, "Hips"), (.25, "Hips"), (.45, "Spine"), (.65, "Chest"), (1, "Chest")], FUR, 2)
mb.ellipsoid((0, -.33, .9), (.2, .22, .15), 12, 6, [(0, "Chest")], DARK)
mb.tube((0, -.32, .84), (0, -.58, .93), [(0, .17, .15), (.5, .16, .13), (1, .14, .12)], N,
        [(0, "Chest"), (.5, "Neck"), (1, "Head")], FUR, 1)
mb.ellipsoid((0, -.5, .8), (.14, .14, .13), 10, 5, [(0, "Neck")], BELLY)
for i in range(7):
    y = .36 - i * .12
    zc = .72 + (.48 - y) / .9 * .08
    mb.tube((0, y, zc + .2 + .02 * (i in (3, 4))), (0, y - .04, zc + .33 + .03 * (i in (3, 4))),
            [(0, .05, .035), (1, 0, 0)], 6, [(0, "Spine" if 1 < i < 5 else ("Hips" if i < 2 else "Chest"))], DARK)

# Head.
mb.ellipsoid((0, -.62, .9), (.12, .16, .12), 14, 7, HB, FUR)
mb.tube((0, -.68, .88), (0, -.9, .83), [(0, .09, .1), (.6, .065, .075), (1, .05, .055)], 12, HB,
        [(.5, FUR), (1, BELLY)], 1)
mb.ellipsoid((0, -.915, .83), (.04, .035, .03), 8, 4, HB, "darkest")
mb.tube((0, -.68, .79), (0, -.88, .76), [(0, .04, .08), (1, .025, .045)], 10,
        [(0, "Head"), (.2, "Jaw"), (1, "Jaw")], BELLY)
for s in (1, -1):
    mb.tube((s * .035, -.86, .79), (s * .035, -.865, .745), [(0, .014, .014), (1, 0, 0)], 5, HB, "#EFE6D0")
    mb.tube((s * .03, -.86, .745), (s * .03, -.865, .79), [(0, .012, .012), (1, 0, 0)], 5, [(0, "Jaw")], "#EFE6D0")
    mb.tube((s * .075, -.575, .98), (s * .1, -.55, 1.14), [(0, .05, .035), (.6, .035, .02), (1, 0, 0)], 8, HB, EAR)
    mb.ellipsoid((s * .075, -.742, .935), (.024, .02, .019), 8, 4, HB, "glow_amber")
    mb.box((s * .08, -.72, .975), (.07, .06, .02), DARK)
mb.tube((0, -.55, .9), (0, -.7, .86), [(0, .13, .15), (1, .1, .12)], 10, HB, DARK)

# Legs: upper, lower, paw (ball joints weighted to the child bone).
for pre, s, pts, base in (("FL", 1, q.FRONT, "F"), ("FR", -1, q.FRONT, "F"), ("HL", 1, q.HIND, "H"), ("HR", -1, q.HIND, "H")):
    x = s * q.LEG_X
    (y0, z0), (y1, z1), (y2, z2), (y3, z3) = pts
    lo, pw = [(0, f"{pre}_Lower")], [(0, f"{pre}_Paw")]
    r0 = .085 if base == "F" else .075
    mb.tube((x, y0, z0), (x, y1, z1), [(0, r0, r0), (1, .06, .06)], 10, [(0, f"{pre}_Upper")], FUR)
    mb.ellipsoid((x, y1, z1), (.068, .068, .068), 8, 4, lo, FUR)
    mb.tube((x, y1, z1), (x, y2, z2), [(0, .06, .06), (1, .042, .042)], 10, lo, FUR)
    mb.ellipsoid((x, y2, z2), (.05, .05, .05), 8, 4, pw, BELLY)
    mb.tube((x, y2, z2), (x, y3 + .08, z3 + .03), [(0, .042, .042), (1, .05, .04)], 10, pw, BELLY)
    mb.ellipsoid((x, y3 + .03, z3 + .035), (.062, .095, .04), 10, 5, pw, BELLY)
    if base == "H":
        mb.ellipsoid((s * .17, y0 + .02, .6), (.12, .18, .2), 12, 6, [(0, f"{pre}_Upper")], FUR)
    else:
        mb.ellipsoid((s * .16, y0 - .02, .66), (.1, .14, .17), 10, 5, [(0, f"{pre}_Upper")], FUR)

# Tail.
mb.tube((0, .4, .76), (0, .9, .5), [(0, .06, .06), (.35, .09, .08), (.7, .085, .075), (1, 0, 0)], 10,
        [(0, "Tail1"), (.4, "Tail1"), (.6, "Tail2"), (1, "Tail2")], [(.7, FUR), (1, DARK)], 2)


def paint():
    ref = {k: c.rgba(v)[:3] for k, v in (("fur", FUR), ("belly", BELLY), ("dark", DARK))}
    near = lambda col, k, r=.07: sum((a - b) ** 2 for a, b in zip(col[:3], ref[k])) < r * r
    for v, col in list(mb.colors.items()):
        if not v.is_valid:
            continue
        x, y, z = v.co
        if not (near(col, "fur") or near(col, "belly") or near(col, "dark")):
            continue
        k = 1 + .13 * math.sin(55 * y + 9 * x) * math.sin(23 * z + 3 * y) + .07 * math.sin(31 * y - 17 * z + 5 * x)
        r, g, b, a = col
        if near(col, "fur"):
            t = max(0.0, min(1.0, (.62 - z) / .17)) * (1 if abs(x) < .21 else .5)
            d = max(0.0, min(1.0, (z - .86) / .12))
            for tgt, w in ((c.rgba(BELLY), t), (c.rgba(DARK), d * .6)):
                r, g, b = (r + (tgt[0] - r) * w, g + (tgt[1] - g) * w, b + (tgt[2] - b) * w)
        mb.colors[v] = (r * k * 1.03, g * k, b * k * .97, a)


paint()
body = mb.to_object("Body")
loose = [v.index for v in body.data.vertices if not v.groups]
if loose:
    grp = body.vertex_groups.get("Spine") or body.vertex_groups.new(name="Spine")
    grp.add(loose, 1.0, "REPLACE")
body.data.materials.append(c.painted_vertex_material("mat_mob_forest_wolf"))
c.finalize(body)
c.smart_uv(body)
c.bake_albedo(body, 1024, ao=.55, wear=("wild", {"moss": .1}), island=.15, pbr="full")
body.data.color_attributes.remove(body.data.color_attributes["Col"])

rig = q.make_rig()
c.bind_mesh(body, rig)
bpy.context.view_layer.objects.active = rig
q.animate(rig)

scene.frame_set(0)
print(f"[hae] tris={c.tri_count()}")
c.export_glb(c.parse_out(), "NLA_TRACKS")
