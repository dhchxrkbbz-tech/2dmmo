"""Armor fit check: body penetration per armor piece on the hero, idle + run + attack frames.

    python tools/blender/reference/armor_fit_check.py [piece_filter ...] [--depth MM] [--max-pct PCT]

For every built armor GLB (client/assets/generated/armor) the piece is skinned to the hero rig (hero GLB as
in hae/armor_fit.py, env HERO_GLB). Body vertices are candidates when they are visible in game (not in the
zones the client hides for that slot: chest = Spine, Chest, UpperChest, Shoulder, UpperArm; gloves = Hand;
boots = Foot, Toes; helmets hide only the Hair node) and covered by the piece in the idle pose (a ray along
the vertex normal hits the piece within 6 cm). In each frame a covered vertex pokes through when that ray
no longer hits the piece and the piece surface lies 4 mm (--depth) .. 3 cm behind the vertex
(ray along -normal). A piece passes when no frame has more
than --max-pct (default 1.0 %) of its covered vertices poking. The cloak (own rig, spring bones in game)
is not checked. Exit code 1 if any piece fails. Set BLENDER to override the executable.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
GEN = REPO / "client" / "assets" / "generated" / "armor"
DEFAULT_BLENDER = r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"
FRAMES = [("idle", 0), ("idle", 24), ("run", 0), ("run", 5), ("run", 10), ("run", 14), ("attack", 4), ("attack", 7),
          ("attack", 10)]
HIDE = {"chest": {"Spine", "Chest", "UpperChest", "LeftShoulder", "RightShoulder", "LeftUpperArm", "RightUpperArm"},
        "gloves": {"LeftHand", "RightHand"}, "boots": {"LeftFoot", "RightFoot", "LeftToes", "RightToes"}, "helmet": set()}


def hero_glb():
    wip = ROOT / "out_tmp" / "humanoid_base.glb"
    env = os.environ.get("HERO_GLB")
    return Path(env) if env else (wip if wip.exists() else REPO / "client/assets/generated/characters/humanoid_base.glb")


def driver():
    args = sys.argv[1:]
    depth, pct = 4.0, 1.0
    for flag in ("--depth", "--max-pct"):
        if flag in args:
            k = args.index(flag)
            val = float(args[k + 1])
            del args[k:k + 2]
            depth, pct = (val, pct) if flag == "--depth" else (depth, val)
    pieces = sorted(p for p in GEN.glob("*.glb") if not args or any(a in p.stem for a in args))
    blender = os.environ.get("BLENDER", DEFAULT_BLENDER)
    cmd = [blender, "-b", "--factory-startup", "-noaudio", "--python-exit-code", "1", "-P", __file__, "--",
           str(hero_glb()), str(depth / 1000), *map(str, pieces)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    rows = [json.loads(l[6:]) for l in r.stdout.splitlines() if l.startswith("[fit] ")]
    for line in r.stdout.splitlines():
        if line.startswith("[dbg]"):
            print(line)
    if r.returncode or not rows:
        print("\n".join(r.stderr.splitlines()[-15:]))
        return 1
    print(f"hero: {hero_glb()}  depth > {depth:g} mm, fail > {pct:g} % of covered vertices in any frame")
    print(f"{'piece':28s} {'covered':>7s} {'worst %':>8s} {'worst frame':>12s} {'max mm':>7s}  result")
    bad = 0
    for row in rows:
        ok = row["worst_pct"] <= pct
        bad += not ok
        print(f"{row['piece']:28s} {row['covered']:7d} {row['worst_pct']:8.2f} {row['worst_frame']:>12s} "
              f"{row['max_mm']:7.1f}  {'PASS' if ok else 'FAIL'}")
    print(f"{len(rows) - bad} pass, {bad} fail")
    return 1 if bad else 0


def blender_main():
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    argv = sys.argv[sys.argv.index("--") + 1:]
    hero, thr, pieces = argv[0], float(argv[1]), argv[2:]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    def imp(path):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=path)
        return [o for o in bpy.data.objects if o not in before]

    new = imp(hero)
    rig = next(o for o in new if o.type == "ARMATURE")
    bodies = [o for o in new if o.type == "MESH" and o.vertex_groups and not o.name.lower().startswith("hair")]
    tops = []
    for o in bodies:
        names = {g.index: g.name for g in o.vertex_groups}
        tops.append([names[max(v.groups, key=lambda g: g.weight).group] if v.groups else "" for v in o.data.vertices])
    rig.animation_data_create()
    for t in rig.animation_data.nla_tracks:
        t.mute = True

    def pose(clip, frame):
        rig.animation_data.action = next(a for a in bpy.data.actions if a.name == clip)
        sc.frame_set(frame)

    def world_mesh(o):
        dg = bpy.context.evaluated_depsgraph_get()
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ev.matrix_world
        rot = mw.to_3x3()
        co = [mw @ v.co for v in me.vertices]
        nr = [(rot @ v.normal).normalized() for v in me.vertices]
        polys = [tuple(p.vertices) for p in me.polygons]
        ev.to_mesh_clear()
        return co, nr, polys

    for path in pieces:
        slot = Path(path).stem.split("_")[0]
        hidden = HIDE.get(slot, set())
        objs = imp(path)
        meshes = []
        for m in [o for o in objs if o.type == "MESH"]:
            mod = next((md for md in m.modifiers if md.type == "ARMATURE"), None)
            if mod is None or (mod.object and mod.object.name.startswith("CloakRig")):
                continue
            mw = m.matrix_world.copy()
            m.parent = rig
            mod.object = rig
            m.matrix_world = mw
            meshes.append(m)

        def armor_bvh():
            co, nr, polys = [], [], []
            for m in meshes:
                c_, n_, p_ = world_mesh(m)
                base = len(co)
                co += c_
                polys += [tuple(base + i for i in p) for p in p_]
            return BVHTree.FromPolygons(co, polys)

        pose("idle", 0)
        bvh = armor_bvh()
        covered = []
        rest_co = []
        for bi, o in enumerate(bodies):
            co, nr, _ = world_mesh(o)
            rest_co.append(co)
            for i, (p, n) in enumerate(zip(co, nr)):
                if tops[bi][i] in hidden:
                    continue
                hit = bvh.ray_cast(p + n * 1e-4, n, 0.06)
                if hit[0] is not None:
                    covered.append((bi, i))
        worst, worst_f, max_d = 0.0, "-", 0.0
        dbg = {}
        for clip, frame in FRAMES:
            pose(clip, frame)
            bvh = armor_bvh()
            posed = [world_mesh(o)[:2] for o in bodies]
            poke = 0
            for bi, i in covered:
                p, n = posed[bi][0][i], posed[bi][1][i]
                if bvh.ray_cast(p + n * 1e-4, n, 0.08)[0] is not None:
                    continue
                hit = bvh.ray_cast(p - n * 1e-4, -n, 0.03)
                d = hit[3] if hit[0] is not None else 0.0
                if d > thr:
                    poke += 1
                    max_d = max(max_d, d)
                    if os.environ.get("ARMOR_FIT_DEBUG"):
                        key = (clip, frame, tops[bi][i], round(p.z, 1)) if os.environ.get("ARMOR_FIT_DEBUG") != "2" else (clip, frame, tuple(round(x, 2) for x in rest_co[bi][i]))
                        dbg[key] = dbg.get(key, 0) + 1
            pc = 100.0 * poke / max(1, len(covered))
            if pc > worst:
                worst, worst_f = pc, f"{clip}:{frame}"
        for k, v in sorted(dbg.items(), key=lambda kv: -kv[1])[:12]:
            print("[dbg]", Path(path).stem, k, v, flush=True)
        print("[fit] " + json.dumps({"piece": Path(path).stem, "covered": len(covered), "worst_pct": worst,
                                     "worst_frame": worst_f, "max_mm": max_d * 1000}), flush=True)
        for o in objs:
            if o.name in bpy.data.objects:
                bpy.data.objects.remove(o, do_unlink=True)


if __name__ == "__main__":
    try:
        import bpy  # noqa: F401
        blender_main()
    except ImportError:
        sys.exit(driver())
