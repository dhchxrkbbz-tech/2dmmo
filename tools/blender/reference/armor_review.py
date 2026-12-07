"""Armor review sheets on the hero: python tools/blender/reference/armor_review.py [set ...] [--out DIR]

Sets: t1_a t1_b t2_a t2_b uniques_a uniques_b (default all). Each sheet (JPG, quality 88) shows front /
side / back (idle), a three-quarter close-up, the game camera (yaw 45, pitch 50, fov 30, 12 m; mirrors
client/world/iso_camera.gd) and run / attack poses. The body zones the client hides are removed first
(chest: Spine, Chest, UpperChest, Shoulder, UpperArm; gloves: Hand; boots: Foot, Toes; helmet: Hair node),
the cloak follows UpperChest rigidly (no spring simulation here).
Hero GLB as in hae/armor_fit.py (env HERO_GLB). Set BLENDER to override the executable.
"""
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
GEN = REPO / "client" / "assets" / "generated" / "armor"
DEFAULT_BLENDER = r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"
SETS = {
    "t1_a": ["helmet_t1_a", "chest_t1_a", "gloves_t1_a", "boots_t1_a"],
    "t1_b": ["helmet_t1_b", "chest_t1_b", "gloves_t1_b", "boots_t1_b"],
    "t2_a": ["helmet_t2_a", "chest_t2_a", "gloves_t2_a", "boots_t2_a"],
    "t2_b": ["helmet_t2_b", "chest_t2_b", "gloves_t2_b", "boots_t2_b"],
    "uniques_a": ["helmet_whisper_cowl", "chest_lich_shroud", "gloves_warlord_gauntlets", "boots_tidewalker_greaves"],
    "uniques_b": ["helmet_colossus_visage", "chest_cinder_cuirass", "gloves_warlord_gauntlets", "boots_tidewalker_greaves"],
}
HIDE = {"chest": {"Spine", "Chest", "UpperChest", "LeftShoulder", "RightShoulder", "LeftUpperArm", "RightUpperArm"},
        "gloves": {"LeftHand", "RightHand"}, "boots": {"LeftFoot", "RightFoot", "LeftToes", "RightToes"}}
# (name, kind, pose clip, frame, azimuth deg, elevation deg)
VIEWS = [("front", "ortho", "idle", 0, 0, 0), ("side", "ortho", "idle", 0, 90, 0), ("back", "ortho", "idle", 0, 180, 0),
         ("close", "close", "idle", 0, 30, 8), ("iso", "iso", "idle", 0, 45, 50), ("run", "ortho", "run", 5, 35, 8),
         ("attack", "ortho", "attack", 7, 35, 8), ("run_side", "ortho", "run", 14, 90, 0)]
PANEL = (400, 600)


def hero_glb():
    """Same rule as hae/armor_fit.hero_glb (that module needs bpy)."""
    wip = ROOT / "out_tmp" / "humanoid_base.glb"
    env = os.environ.get("HERO_GLB")
    return Path(env) if env else (wip if wip.exists() else REPO / "client/assets/generated/characters/humanoid_base.glb")


def driver():
    args = sys.argv[1:]
    out = REPO / "docs" / "art_review" / "armor"
    if "--out" in args:
        k = args.index("--out")
        out = Path(args[k + 1])
        del args[k:k + 2]
    sets = args or list(SETS)
    blender = os.environ.get("BLENDER", DEFAULT_BLENDER)
    out.mkdir(parents=True, exist_ok=True)
    from PIL import Image
    for name in sets:
        tmp = Path(tempfile.mkdtemp())
        cmd = [blender, "-b", "--factory-startup", "-noaudio", "--python-exit-code", "1", "-P", __file__, "--",
               str(hero_glb()), str(tmp), *[str(GEN / f"{p}.glb") for p in SETS[name]]]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            print(f"FAIL {name}\n" + "\n".join(r.stderr.splitlines()[-12:]))
            continue
        sheet = Image.new("RGB", (PANEL[0] * 4, PANEL[1] * 2))
        for k, v in enumerate(VIEWS):
            im = Image.open(tmp / f"{v[0]}.png").convert("RGB")
            sheet.paste(im, ((k % 4) * PANEL[0], (k // 4) * PANEL[1]))
        path = out / f"armor_{name}.jpg"
        sheet.save(path, quality=88)
        print(f"[review] {path}")


def blender_main():
    import bmesh
    import bpy
    from mathutils import Vector

    argv = sys.argv[sys.argv.index("--") + 1:]
    hero, out, pieces = argv[0], Path(argv[1]), argv[2:]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples = 32
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.42, 0.45, 0.5, 1)
    bg.inputs[1].default_value = 0.7
    for name, energy, rot, col in (("key", 3.2, (50, 0, -35), (1.0, 0.95, 0.88)), ("fill", 0.9, (65, 0, 130), (0.8, 0.86, 1.0)),
                                   ("rim", 2.0, (110, 0, 180), (1.0, 0.97, 0.92))):
        o = bpy.data.objects.new(name, bpy.data.lights.new(name, "SUN"))
        o.data.energy, o.data.color = energy, col
        o.rotation_euler = [math.radians(a) for a in rot]
        sc.collection.objects.link(o)

    def imp(path):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=path)
        return [o for o in bpy.data.objects if o not in before]

    new = imp(hero)
    rig = next(o for o in new if o.type == "ARMATURE")
    hidden = set()
    hair_hidden = any(Path(p).stem.startswith("helmet") for p in pieces)
    for p in pieces:
        hidden |= HIDE.get(Path(p).stem.split("_")[0], set())
    for o in new:
        if o.type == "MESH" and not o.vertex_groups:
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.type == "MESH" and o.name.lower().startswith("hair") and hair_hidden:
            o.hide_render = True
        elif o.type == "MESH" and hidden:
            names = {g.index: g.name for g in o.vertex_groups}
            top = [names[max(v.groups, key=lambda g: g.weight).group] if v.groups else "" for v in o.data.vertices]
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bm.verts.ensure_lookup_table()
            kill = [f for f in bm.faces if all(top[v.index] in hidden for v in f.verts)]
            bmesh.ops.delete(bm, geom=kill, context="FACES")
            bm.to_mesh(o.data)
            bm.free()
    for p in pieces:
        if not Path(p).exists():
            continue
        objs = imp(p)
        arms = [o for o in objs if o.type == "ARMATURE"]
        for m in [o for o in objs if o.type == "MESH"]:
            mod = next((md for md in m.modifiers if md.type == "ARMATURE"), None)
            if mod and mod.object and mod.object.name.startswith("CloakRig"):
                continue
            mw = m.matrix_world.copy()
            m.parent = rig
            if mod:
                mod.object = rig
            m.matrix_world = mw
        for a in arms:
            if a.name.startswith("CloakRig"):
                mw = a.matrix_world.copy()
                a.parent, a.parent_type, a.parent_bone = rig, "BONE", "UpperChest"
                bpy.context.view_layer.update()
                a.matrix_world = mw
            else:
                bpy.data.objects.remove(a, do_unlink=True)
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o.name.startswith("Icosphere"):
            bpy.data.objects.remove(o, do_unlink=True)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    rig.animation_data_create()
    for t in rig.animation_data.nla_tracks:
        t.mute = True

    def pose(clip, frame):
        act = next(a for a in bpy.data.actions if a.name == clip)
        rig.animation_data.action = act
        sc.frame_set(frame)

    for name, kind, clip, frame, az, el in VIEWS:
        pose(clip, frame)
        a, e = math.radians(az), math.radians(el)
        d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
        sc.render.resolution_x, sc.render.resolution_y = PANEL
        if kind == "iso":
            cam.data.type = "PERSP"
            cam.data.sensor_fit = "VERTICAL"
            cam.data.angle_y = math.radians(30)
            target = Vector((0, 0, 0.9))
            cam.location = target + d * 12.0
            sc.render.resolution_x, sc.render.resolution_y = PANEL[0] * 3, PANEL[1] * 3
            sc.render.use_border = True
            sc.render.use_crop_to_border = True
            sc.render.border_min_x, sc.render.border_max_x = 1 / 3, 2 / 3
            sc.render.border_min_y, sc.render.border_max_y = 1 / 3, 2 / 3
        else:
            sc.render.use_border = False
            cam.data.type = "ORTHO"
            close = kind == "close"
            cam.data.ortho_scale = 1.0 if close else 2.15
            target = Vector((0, 0, 1.45 if close else 0.94))
            cam.location = target + d * 20.0
        cam.data.clip_end = 100
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(out / f"{name}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    if "bpy" in sys.modules or any(a.endswith("blender.exe") for a in sys.argv[:1]):
        blender_main()
    else:
        try:
            import bpy  # noqa: F401
            blender_main()
        except ImportError:
            driver()
