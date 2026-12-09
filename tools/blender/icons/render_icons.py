"""Blender script behind make_icons.py: one transparent 128x128 icon per item base in items.json."""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

from hae import common as c

REPO = Path(__file__).resolve().parents[3]
GEN = REPO / "client" / "assets" / "generated"
SIZE = 128
SUPER = 2
FILTERS = sys.argv[sys.argv.index("--") + 1:]
B = [(0, "x")]
# Per item type: model rotation in degrees (camera looks along +Y at the model, Z up).
POSE = {
    "sword": (0, 45, 0), "mace": (0, 45, 0), "staff": (0, 45, 0), "bow": (0, 0, 90), "shield": (-90, 0, 0),
    "quiver": (0, 15, 150), "tome": (-60, 0, -25), "helmet": (-8, 0, 25), "chest": (-6, 0, 22),
    "gloves": (-35, 0, 78), "boots": (-18, 0, 35),
}
RING = {"ring_t1_a": ("#B87333", None), "ring_t1_b": ("#C9CED6", None), "ring_t2_a": ("#D9A441", "#E04040"),
        "ring_t2_b": ("#D9A441", "#3FB37F"), "ring_whisper_phylactery": ("#4B3575", "#9EE6D8"),
        "bandit_signet": ("#D9A441", "#A6402F"), "ring_drowned_signet": ("#5E8C86", "#2F6F8F"),
        "ring_ashen_brand": ("#4A4440", "#E0742B")}


def scene_setup():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.film_transparent = True
    sc.render.resolution_x = sc.render.resolution_y = SIZE * SUPER
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.display.render_aa = "8"
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.show_object_outline = True
    sh.object_outline_color = (0.12, 0.1, 0.14)
    return sc


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH" and (o.parent is not None or "weapons" in str(path))]
    for o in new:
        if o not in meshes:
            o.hide_render = True
    for o in meshes:
        world = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = world
        for mod in list(o.modifiers):
            o.modifiers.remove(mod)
    return meshes


def shape_mesh(kind):
    mb = c.MeshBuilder()
    if kind == "enhance_shard":
        for dx, dz, h, col in ((0, 0, .5, "#6FD3E8"), (-.18, -.08, .32, "#4BA7C4"), (.17, -.1, .28, "#8FE6F5")):
            mb.ellipsoid((dx, 0, dz + h / 2), (.1, .1, h / 2), 6, 4, B, col)
    elif kind == "arcane_dust":
        mb.ellipsoid((0, 0, 0), (.32, .26, .1), 12, 5, B, "#7E4FC9")
        mb.ellipsoid((0, -.05, .06), (.2, .16, .1), 12, 5, B, "#A67BEA")
        for dx, dz in ((-.2, .22), (.12, .3), (.24, .12), (-.05, .38)):
            mb.ellipsoid((dx, -.1, dz), (.035, .035, .035), 6, 3, B, "#E8D7FF")
    elif kind == "bone_dust":
        mb.ellipsoid((0, 0, 0), (.32, .26, .1), 12, 5, B, "#C9BFA6")
        mb.ellipsoid((0, -.04, .07), (.2, .16, .1), 12, 5, B, "#E3DAC3")
        mb.tube((-.1, -.18, .08), (.18, -.2, .16), [(0, .035, .035), (1, .035, .035)], 8, B, "lightest")
    elif kind == "skeleton_charm":
        mb.tube((-.22, 0, -.18), (.22, 0, .18), [(0, .05, .05), (1, .05, .05)], 8, B, "#E3DAC3")
        for sx in (-1, 1):
            for off in (-.04, .04):
                mb.ellipsoid((sx * .24 + off * .6, 0, sx * .2 + off), (.06, .06, .06), 8, 4, B, "#E3DAC3")
        mb.tube((-.1, -.06, .2), (.1, -.06, .2), [(0, .015, .015), (1, .015, .015)], 5, B, "leather")
        mb.ellipsoid((0, -.09, 0), (.05, .03, .05), 8, 4, B, "#7E4FC9")
    elif kind == "wolf_pelt":
        mb.ellipsoid((0, 0, 0), (.34, .22, .05), 14, 5, B, "#8A8F99")
        mb.ellipsoid((0, -.02, .03), (.26, .16, .04), 12, 4, B, "#B4B9C2")
        for sx in (-1, 1):
            for sy in (-1, 1):
                mb.ellipsoid((sx * .3, sy * .16, 0), (.09, .06, .04), 8, 3, B, "#8A8F99")
        mb.ellipsoid((0, -.28, .01), (.1, .12, .05), 8, 4, B, "#6B6F78")
    elif kind == "raw_hide":
        mb.ellipsoid((0, 0, 0), (.34, .24, .05), 14, 5, B, "#8A5A3A")
        mb.ellipsoid((0, -.02, .03), (.26, .17, .04), 12, 4, B, "#B07A52")
        for sx in (-1, 1):
            for sy in (-1, 1):
                mb.ellipsoid((sx * .3, sy * .17, 0), (.09, .06, .04), 8, 3, B, "#8A5A3A")
        mb.ellipsoid((0, -.28, .01), (.1, .1, .05), 8, 4, B, "#7B4C2E")
    elif kind == "boar_tusk":
        mb.tube((-.2, 0, -.3), (.1, 0, .3), [(0, .1, .08), (.5, .07, .06), (1, 0, 0)], 10, B, "#EFE6D0", 2)
        mb.tube((.1, 0, .3), (.22, 0, .36), [(0, .04, .03), (1, 0, 0)], 8, B, "#F4EAD5")
        mb.tube((-.2, 0, -.3), (-.2, 0, -.36), [(0, .13, .1), (1, .13, .1)], 10, B, "#8A7358")
    elif kind == "wolf_fang":
        mb.tube((-.12, 0, -.3), (.12, 0, .32), [(0, .11, .08), (.45, .075, .06), (1, 0, 0)], 10, B, "#EFE6D0", 2)
        mb.tube((-.12, 0, -.3), (-.12, 0, -.36), [(0, .12, .09), (1, .12, .09)], 10, B, "#C9BD9F")
    elif kind == "cult_sigil":
        mb.tube((0, 0, 0), (0, -.05, 0), [(0, .3, .3), (1, .3, .3)], 18, B, "#3B2A5C")
        mb.tube((0, -.05, 0), (0, -.08, 0), [(0, .22, .22), (1, .22, .22)], 18, B, "#8E6BD1")
        mb.ellipsoid((0, -.1, 0), (.09, .04, .09), 8, 5, B, "#9EE6D8")
    elif kind == "bandit_cloth":
        for i, col in enumerate(("#A6402F", "#7E2F23", "#C0583F")):
            mb.box((0, 0, i * .07), (.5 - i * .04, .4, .06), col, yaw=i * 12 - 10)
    elif kind in RING:
        band, gem = RING[kind]
        n = 20
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            mb.tube((.28 * math.cos(a0), 0, .28 * math.sin(a0)), (.28 * math.cos(a1), 0, .28 * math.sin(a1)),
                    [(0, .07, .05), (1, .07, .05)], 8, B, band)
        mb.ellipsoid((0, -.03, .33), (.1, .08, .1) if gem else (.06, .05, .05), 8, 5, B, gem or band)
    else:
        raise SystemExit(f"no icon shape for {kind}")
    obj = mb.to_object(f"icon_{kind}", skinned=False)
    attr = obj.data.color_attributes["Col"]
    obj.data.color_attributes.active_color = attr
    obj.data.color_attributes.render_color_index = 0
    return obj


def frame(sc, cam, objs, rot):
    root = bpy.data.objects.new("Root", None)
    sc.collection.objects.link(root)
    for o in objs:
        o.parent = root
    root.rotation_euler = [math.radians(a) for a in rot]
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    ctr = (lo + hi) / 2
    cam.location = (ctr.x, ctr.y - 6, ctr.z)
    cam.rotation_euler = (math.radians(90), 0, 0)
    cam.data.ortho_scale = max(hi.x - lo.x, hi.z - lo.z) * 1.12


def render(sc, path):
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(str(path))
    img.scale(SIZE, SIZE)
    img.save_render(str(path))
    bpy.data.images.remove(img)


def main():
    items = json.loads((REPO / "shared" / "data" / "items.json").read_text(encoding="utf8"))["bases"]
    for extra in ("raw_hide", "boar_tusk"):
        items.setdefault(extra, {"type": "material"})
    out = GEN / "icons"
    out.mkdir(parents=True, exist_ok=True)
    sc = scene_setup()
    done = 0
    for base, it in items.items():
        if FILTERS and not any(f in base for f in FILTERS):
            continue
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
        cam.data.type = "ORTHO"
        sc.collection.objects.link(cam)
        sc.camera = cam
        slot = it.get("slot")
        shading = sc.display.shading
        if slot in ("weapon", "offhand", "helmet", "chest", "gloves", "boots"):
            cat = "weapons" if slot in ("weapon", "offhand") else "armor"
            glb = GEN / cat / f"{it.get('model', base)}.glb"
            if not glb.exists():
                print(f"skip {base}: model {glb.name} missing")
                continue
            objs = import_glb(glb)
            shading.color_type = "TEXTURE"
            rot = POSE[it["type"]]
        else:
            obj = shape_mesh(base)
            obj.data.materials.append(bpy.data.materials.new("icon_vc"))
            objs = [obj]
            shading.color_type = "VERTEX"
            rot = (-62, 0, 0) if slot == "ring" else (-35, 0, 15)
        frame(sc, cam, objs, rot)
        render(sc, out / f"{base}.png")
        done += 1
    print(f"[hae] icons={done}")


main()
