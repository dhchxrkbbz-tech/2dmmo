"""humanoid_base: 1.85 m player hero (~7.4 heads), organic SDF body (hae/hero_body.py), shared rig and clips."""
import os

import bmesh
import bpy
import numpy as np

from hae import common as c
from hae import hero_body as hb
from hae import hero_boots as hboot
from hae import hero_cloth as hcloth
from hae import hero_hair as hhair
from hae import hero_hands as hhand
from hae import hero_head as hh
from hae import hero_paint as hpaint
from hae import humanoid as h
from hae import human_parts as hp

hp.SKIN = "#C98E63"
PANTS, TUNIC, BOOT = "#6E5338", "cloth_blue", "#6B4426"
COLS = {"skin": hp.SKIN, "tunic": TUNIC, "cuff": "#1F3F5C", "belt": "#5A3A22", "pants": PANTS,
        "boot": BOOT, "boot_top": "#7E5230", "pouch": "#644027"}
THREADS = {"tunic": "#C8B188", "leather": "#D9C59C"}
BUCKLE, HAIR = "#C9A24A", "#3A2616"
TEX = int(os.environ.get("HAE_TEX", 1024))

c.reset_scene()
scene = bpy.context.scene
scene.frame_start = 0

rig = h.make_rig()
body, field = hb.build_body(rig, COLS)
head, head_field = hh.build_head(rig, hp.SKIN, HAIR)
eyes = hh.build_eyes()
hair, hair_field, locks = hhair.build_hair(head_field, HAIR)
# Only faces above the hairline: big decimated triangles elsewhere (nose, lids, neck) have centres below the surface.
hb.drop_faces(head, lambda cen: (hair_field.sample(cen) < -0.0025) & (hhair.hairline_margin(cen) > -2.0))
hands = [hhand.build_hand(rig, side, s) for side, s in (("Left", 1), ("Right", -1))]


def under_hand(cen):
    """Body wrist skin past the cuff is inside the hand's wrist stub."""
    hidden = np.zeros(len(cen), bool)
    for s in (1, -1):
        t, dist = hb.arm_t(cen, s)
        hidden |= (s * cen[:, 0] > 0.3) & (t > hhand.cuff_cut(s)) & (dist < 0.06)
    return hidden


hb.drop_faces(body, under_hand)

boots = [hboot.build_boot(rig, side, s, field) for side, s in (("Left", 1), ("Right", -1))]
hboot.cut_body(body)
mb = c.MeshBuilder()
hcloth.build_buckle(mb, field.width_at(1.04, axis=1)[0], BUCKLE)
parts = mb.to_object("Parts")

print("[hae] part_tris " + " ".join(f"{o.name}={sum(len(p.vertices) - 2 for p in o.data.polygons)}"
                                     for o in (body, head, eyes, hair, *hands, *boots, parts)))
bpy.ops.object.select_all(action="DESELECT")
for o in (parts, head, eyes, hair, *hands, *boots, body):
    o.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.join()
body.name = body.data.name = "Body"

body.data.materials.append(c.painted_vertex_material("mat_humanoid_base"))
c.finalize(body)
hh.smooth_organic(body)
c.smart_uv(body)
hh.boost_texels(body)
c.bake_albedo(body, TEX, ao=0.55, wear="body", island=0.15, pbr="full")
P, flat, part = hpaint.texel_maps(body, TEX)
ao = hpaint.read_image("Body_orm")[:, 0]

labels = np.full(len(part), "", dtype=object)
labels[part == 0] = hcloth._label(flat[part == 0], COLS)


def albedo(px):
    hh.base_skin(px, P, flat, ao, part)
    hh.paint_face(px, P, part, HAIR)
    hhair.paint_roots(px, P, part, hair_field, HAIR)
    hh.paint_eyes(px, P, part)
    hhair.paint_hair(px, P, flat, ao, part, locks)
    hhand.paint_hands(px, P, flat, ao, part)
    hboot.paint_boots(px, P, flat, ao, part)
    hcloth.paint_cloth(px, P, flat, part, COLS, THREADS)
    hpaint.unify(px, P, ao, part, labels)


def split_hair(obj):
    """Hair faces (hero_part 3) become their own skinned mesh so armour can hide them."""
    new = obj.copy()
    new.data = obj.data.copy()
    bpy.context.scene.collection.objects.link(new)
    for o, keep_hair in ((obj, False), (new, True)):
        bm = bmesh.new()
        bm.from_mesh(o.data)
        layer = bm.faces.layers.int["hero_part"]
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if (f[layer] == 3) != keep_hair], context="FACES")
        bm.to_mesh(o.data)
        bm.free()
    new.name = new.data.name = "Hair"
    return new


hpaint.edit_image("Body_albedo", albedo, part)
hpaint.edit_image("Body_orm", lambda px: hh.paint_orm(px, part), part)
hpaint.edit_image("Body_normal", lambda px: hh.paint_normal(px, part), part)
body.data.color_attributes.remove(body.data.color_attributes["Col"])

hair_obj = split_hair(body)
c.bind_mesh(body, rig)
c.bind_mesh(hair_obj, rig)
bpy.context.view_layer.objects.active = rig

h.animate(rig)

scene.frame_set(0)
print(f"[hae] tris={c.tri_count()}")
c.export_glb(c.parse_out(), "NLA_TRACKS")
