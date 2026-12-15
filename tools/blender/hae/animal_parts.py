"""Forest-isle quadruped pipeline (wolf, deer, rabbit, boar): SDF body -> QuadriFlow mesh -> bone-heat skin, separate
parts, painted fur texture, keyed clips, GLB. Run from tools/blender/mobs/<model>.py via build(species, mesh_scale).

HAE_QUICK=1 skips the texture bake (flat vertex colours) for fast shape and animation checks."""
import os

import bpy
import numpy as np

from hae import common as c
from hae import hero_paint as hp
from hae import quad_body as qb
from hae import quad_clips as qc
from hae import quad_coats as coats
from hae import quad_paint as qp
from hae import quad_parts as parts
from hae import quadruped as q
from hae.quad_species import SPECIES

TEX = int(os.environ.get("HAE_TEX", 1024))
QUICK = bool(os.environ.get("HAE_QUICK"))


def _tag(obj, part, color=None):
    me = obj.data
    attr = me.attributes.new("hero_part", "INT", "FACE")
    attr.data.foreach_set("value", [part] * len(me.polygons))
    if color is not None:
        col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        rgba = c.rgba(color)
        for d in col.data:
            d.color = rgba


def build(name, material):
    sp = SPECIES[name]
    pal = coats.COATS[name]
    c.reset_scene()
    scene = bpy.context.scene
    scene.frame_start = 0
    rig = q.make_rig(sp)
    body, _ = qb.build(sp, rig)
    _tag(body, 0, pal["flank"])
    mb = c.MeshBuilder()
    parts.PARTS[name](mb, sp)
    extra = mb.to_object("Parts")
    _tag(extra, 1)
    print("[hae] part_tris " + " ".join(f"{o.name}={sum(len(p.vertices) - 2 for p in o.data.polygons)}" for o in (body, extra)))
    bpy.ops.object.select_all(action="DESELECT")
    for o in (extra, body):
        o.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.name = body.data.name = "Body"
    body.data.materials.append(c.painted_vertex_material(material))
    c.finalize(body)
    if not QUICK:
        c.smart_uv(body)
        c.bake_albedo(body, TEX, ao=.55, wear=("wild", dict(moss=0, dirt=.08, chips=0, stain=.04, contact=.3)), island=.15,
                      pbr="full")
        P, flat, part = hp.texel_maps(body, TEX)
        ao = hp.read_image("Body_orm")[:, 0]
        height = []

        def albedo(px):
            height.append(qp.paint_fur(px, P, flat, ao, part, sp, pal, TEX))
            qp.paint_parts(px, P, flat, ao, part)

        hp.edit_image("Body_albedo", albedo, part)
        hp.edit_image("Body_normal", lambda px: qp.bump_normal(px, height[0], TEX), part)
        hp.edit_image("Body_orm", lambda px: qp.paint_orm(px, part), part)
        body.data.color_attributes.remove(body.data.color_attributes["Col"])
    c.bind_mesh(body, rig)
    bpy.context.view_layer.objects.active = rig
    q.animate(rig, sp, qc.clips(name))
    scene.frame_set(0)
    print(f"[hae] tris={c.tri_count()}")
    c.export_glb(c.parse_out(), "NLA_TRACKS")
