"""Compare the humanoid_base GLB against the reference turnaround sheet.

Usage (from the repo root, after `python tools/blender/build.py humanoid`):

    python tools/blender/reference/fit_check.py --n 1 --out <dir> [--glb PATH] [--sheet PATH] [--arms 34]

Writes <dir>/fit_<n>_{front,side,back}.png and <dir>/fit_<n>_table.txt (also printed).

What it does:
- The black silhouettes of the sheet's "Silhouette" panel (front / side / back) are cut out and scaled so
  feet-to-top-of-head equals 1.85 m, i.e. the same canvas height as our model.
- Our GLB is imported in Blender, the arm bones are adducted by --arms degrees (pose only, the rest pose
  stays the A-pose; 0 keeps the A-pose) so arms hang like the reference, and the skinned mesh is rasterised
  orthographically from the front, side (facing right) and back.
- The reference is shifted sideways (max 3 % of height) to the best IoU; the shift is reported.
- Overlay image, left: ref-only red, ours-only blue, both light grey, band lines grey. Right: the matching
  colour figure of the sheet (Front / Right / Back, same height) with our outline in cyan; the colour figures
  have different proportions than the silhouette panel and serve as style reference only.
- Table: silhouette extent width per height band as % of height (ref / ours / diff), front core width
  (central run, arms excluded where gaps exist), IoU per view (full, and "core": rows below 0.80 H, arms
  excluded in front/back by |u| <= 0.17 H above 0.40 H).
Bands between 0.36 and 0.50 H ignore the arms (|u| > 0.15 H) in front/back. Armor bulk (pauldrons, bracers, greaves) in the sheet is not part of the base body; read the shoulder,
chest and calf bands with that in mind.

Runs Blender itself (override the executable with BLENDER); inside Blender it needs only numpy.
"""
import os
import subprocess
import sys

try:
    import bpy
except ImportError:
    bpy = None

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BLENDER = r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"
SHEET = os.path.join(HERE, "humanoid", "hero_turnaround_sheet.png")
GLB = os.path.join(HERE, "..", "..", "..", "client", "assets", "generated", "characters", "humanoid_base.glb")

HEIGHT_M = 1.85
FIG_H = 900
CANVAS_W, CANVAS_H, FOOT_Y = 1100, 1000, 950
CROP_HALF = 380
SIL_BOX = (1200, 464, 1520, 645)
SIL_DARK = 0.094
COLOR_BOXES = {"front": (292, 32, 445, 362), "side": (634, 32, 718, 362), "back": (920, 32, 1064, 362)}
BANDS = [("head", .95), ("jaw", .87), ("shoulder", .80), ("chest", .72), ("waist", .62), ("hip", .52),
         ("thigh", .42), ("knee", .27), ("calf", .17), ("ankle", .06)]
VIEWS = ["front", "side", "back"]


def launch():
    exe = os.environ.get("BLENDER", DEFAULT_BLENDER)
    cmd = [exe, "-b", "--factory-startup", "-noaudio", "--python-exit-code", "1", "-P", os.path.abspath(__file__), "--"]
    sys.exit(subprocess.run(cmd + sys.argv[1:]).returncode)


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opt = {"n": "1", "out": ".", "glb": GLB, "sheet": SHEET, "arms": "34"}
    for k, v in zip(a[::2], a[1::2]):
        opt[k.lstrip("-")] = v
    return opt


def main():
    import numpy as np
    opt = args()
    out = os.path.abspath(opt["out"])
    os.makedirs(out, exist_ok=True)
    sheet = load_png(opt["sheet"])
    ref_masks = silhouette_masks(sheet)
    ours = rasterise_views(os.path.abspath(opt["glb"]), float(opt["arms"]))
    lines, ious = [], {}
    results = {}
    for view in VIEWS:
        ref, shift = fit_ref(ref_masks[view], ours[view])
        results[view] = (ref, ours[view], shift)
    header = f"{'band':9s} {'z/H':>5s} | " + " | ".join(f"{v:^22s}" for v in VIEWS)
    lines += [header, f"{'':9s} {'':5s} | " + " | ".join(f"{'ref':>6s} {'ours':>6s} {'diff':>6s}" for _ in VIEWS)]
    for name, f in BANDS:
        cells = []
        for view in VIEWS:
            ref, our, _ = results[view]
            r, o = band_width(ref, f, view=view), band_width(our, f, view=view)
            cells.append(f"{r:6.1f} {o:6.1f} {o - r:+6.1f}")
        lines.append(f"{name:9s} {f:5.2f} | " + " | ".join(cells))
    lines.append("")
    lines.append("front core width (central run, % of height):")
    for name, f in BANDS:
        r, o = band_width(results["front"][0], f, True), band_width(results["front"][1], f, True)
        lines.append(f"  {name:9s} ref {r:5.1f} ours {o:5.1f} diff {o - r:+5.1f}")
    lines.append("")
    lines.append("front runs (x from centre, % of height, '<from>..<to>'):")
    for name, f in BANDS:
        lines.append(f"  {name:9s} ref {band_runs(results['front'][0], f)}")
        lines.append(f"  {'':9s} our {band_runs(results['front'][1], f)}")
    lines.append("")
    for view in VIEWS:
        ref, our, shift = results[view]
        full = iou(ref, our)
        core = iou(core_region(ref, view), core_region(our, view))
        ious[view] = (full, core)
        lines.append(f"IoU {view:5s} full {full:.3f} core {core:.3f}  (ref shift {shift:+d}px)")
    text = "\n".join(lines)
    with open(os.path.join(out, f"fit_{opt['n']}_table.txt"), "w") as fh:
        fh.write(text + "\n")
    print(text)
    for view in VIEWS:
        ref, our, _ = results[view]
        save_png(os.path.join(out, f"fit_{opt['n']}_{view}.png"), overlay(sheet, view, ref, our))


def load_png(path):
    import numpy as np
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.array(img.pixels[:], np.float32).reshape(h, w, 4)[::-1]
    bpy.data.images.remove(img)
    return px[:, :, :3]


def save_png(path, rgb):
    import numpy as np
    h, w = rgb.shape[:2]
    img = bpy.data.images.new("fit_out", w, h)
    px = np.ones((h, w, 4), np.float32)
    px[:, :, :3] = np.clip(rgb, 0, 1)
    img.pixels.foreach_set(px[::-1].ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def resize(a, h, w):
    import numpy as np
    a = a.astype(np.float32)
    ys = np.linspace(0, a.shape[0] - 1, h)
    xs = np.linspace(0, a.shape[1] - 1, w)
    y0 = np.floor(ys).astype(int)
    y1 = np.minimum(y0 + 1, a.shape[0] - 1)
    x0 = np.floor(xs).astype(int)
    x1 = np.minimum(x0 + 1, a.shape[1] - 1)
    fy = (ys - y0).reshape((-1,) + (1,) * (a.ndim - 1))
    fx = (xs - x0).reshape((1, -1) + (1,) * (a.ndim - 2))
    top = a[y0][:, x0] * (1 - fx) + a[y0][:, x1] * fx
    bot = a[y1][:, x0] * (1 - fx) + a[y1][:, x1] * fx
    return top * (1 - fy) + bot * fy


def silhouette_masks(sheet):
    import numpy as np
    x0, y0, x1, y1 = SIL_BOX
    dark = sheet[y0:y1, x0:x1].mean(2) < SIL_DARK
    cols = np.where(dark.any(0))[0]
    groups, start, prev = [], cols[0], cols[0]
    for c in cols[1:]:
        if c - prev > 6:
            groups.append((start, prev))
            start = c
        prev = c
    groups.append((start, prev))
    groups = [g for g in groups if g[1] - g[0] > 15]
    if len(groups) != 3:
        raise SystemExit(f"expected 3 silhouettes, found {len(groups)}")
    top = int(np.where(dark.any(1))[0][0])
    bottom = int(np.where(dark.any(1))[0][-1])
    masks = {}
    for view, (a, b) in zip(VIEWS, groups):
        crop = dark[top:bottom + 1, a:b + 1].astype(np.float32)
        s = FIG_H / crop.shape[0]
        masks[view] = place(resize(crop, FIG_H, max(1, int(round(crop.shape[1] * s)))) > 0.5)
    return masks


def place(m):
    """Put a figure mask (feet on the bottom row) on the canvas, horizontally centred on its bbox."""
    import numpy as np
    canvas = np.zeros((CANVAS_H, CANVAS_W), bool)
    xs = np.where(m.any(0))[0]
    cx = (xs[0] + xs[-1]) // 2
    x_off = CANVAS_W // 2 - cx
    for y in range(m.shape[0]):
        row = np.where(m[y])[0] + x_off
        row = row[(row >= 0) & (row < CANVAS_W)]
        canvas[FOOT_Y - m.shape[0] + y + 1, row] = True
    return canvas


def fit_ref(ref, our):
    import numpy as np
    best, best_s = -1, 0
    for s in range(-int(0.03 * FIG_H), int(0.03 * FIG_H) + 1):
        v = iou(np.roll(ref, s, 1), our)
        if v > best:
            best, best_s = v, s
    return np.roll(ref, best_s, 1), best_s


def iou(a, b):
    return float((a & b).sum() / max(1, (a | b).sum()))


def core_region(m, view):
    import numpy as np
    m = m.copy()
    m[:FOOT_Y - int(0.80 * FIG_H)] = False
    if view != "side":
        cut = FOOT_Y - int(0.40 * FIG_H)
        lim = int(0.17 * FIG_H)
        m[:cut, :CANVAS_W // 2 - lim] = False
        m[:cut, CANVAS_W // 2 + lim:] = False
    return m


def band_width(m, f, core=False, view="front"):
    import numpy as np
    widths = []
    for dy in range(-5, 6):
        row = m[FOOT_Y - int(f * FIG_H) + dy].copy()
        if view != "side" and 0.36 < f < 0.5:
            lim = int(0.15 * FIG_H)
            row[:CANVAS_W // 2 - lim] = False
            row[CANVAS_W // 2 + lim:] = False
        xs = np.where(row)[0]
        if not len(xs):
            continue
        if core:
            c = CANVAS_W // 2
            if not row[c]:
                continue
            a = b = c
            while a > 0 and row[a - 1]:
                a -= 1
            while b < len(row) - 1 and row[b + 1]:
                b += 1
            widths.append(b - a + 1)
        else:
            widths.append(xs[-1] - xs[0] + 1)
    return 100.0 * (sum(widths) / len(widths)) / FIG_H if widths else 0.0


def band_runs(m, f):
    import numpy as np
    row = m[FOOT_Y - int(f * FIG_H)]
    d = np.diff(np.concatenate([[0], row.astype(int), [0]]))
    a, b = np.where(d == 1)[0], np.where(d == -1)[0] - 1
    return " ".join(f"{100.0 * (x - CANVAS_W // 2) / FIG_H:+.1f}..{100.0 * (y - CANVAS_W // 2) / FIG_H:+.1f}" for x, y in zip(a, b))


def rasterise_views(glb, arms):
    import math
    import numpy as np
    from mathutils import Euler
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    bpy.ops.import_scene.gltf(filepath=glb)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    arm.animation_data_clear()
    r_obj = arm.matrix_world.to_3x3()
    for side, s in (("Left", 1), ("Right", -1)):
        pb = arm.pose.bones[f"{side}UpperArm"]
        pb.rotation_mode = "QUATERNION"
        r_rest = pb.bone.matrix_local.to_3x3()
        r_world = Euler((0, math.radians(arms) * s, 0), "XYZ").to_matrix()
        pb.rotation_quaternion = (r_rest.inverted() @ r_obj.inverted() @ r_world @ r_obj @ r_rest).to_quaternion()
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    verts, tris = [], []
    for o in bpy.data.objects:
        if o.type != "MESH" or o.parent != arm:
            continue
        me = o.evaluated_get(dg).to_mesh()
        me.calc_loop_triangles()
        base = len(verts)
        mw = o.matrix_world
        verts += [tuple(mw @ v.co) for v in me.vertices]
        tris += [tuple(base + i for i in t.vertices) for t in me.loop_triangles]
    v = np.array(verts, np.float32)
    t = np.array(tris, int)
    zmin, zmax = v[:, 2].min(), v[:, 2].max()
    print(f"[fit] model height {zmax - zmin:.3f} m (feet z {zmin:.3f}), tris {len(t)}")
    scale = FIG_H / (zmax - zmin)
    out = {}
    for view, (axis, sign) in {"front": (0, 1), "side": (1, -1), "back": (0, -1)}.items():
        u = CANVAS_W / 2 + sign * v[:, axis] * scale
        w = FOOT_Y - (v[:, 2] - zmin) * scale
        out[view] = raster(np.stack([u, w], 1), t)
    return out


def raster(p, tris):
    import numpy as np
    m = np.zeros((CANVAS_H, CANVAS_W), bool)
    for t in tris:
        a, b, c = p[t[0]], p[t[1]], p[t[2]]
        x0, x1 = int(max(0, np.floor(min(a[0], b[0], c[0])))), int(min(CANVAS_W - 1, np.ceil(max(a[0], b[0], c[0]))))
        y0, y1 = int(max(0, np.floor(min(a[1], b[1], c[1])))), int(min(CANVAS_H - 1, np.ceil(max(a[1], b[1], c[1]))))
        if x1 < x0 or y1 < y0:
            continue
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-9:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        l1 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / den
        l2 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / den
        inside = (l1 >= -0.02) & (l2 >= -0.02) & (1 - l1 - l2 >= -0.02)
        m[y0:y1 + 1, x0:x1 + 1] |= inside
    return m


def outline(m):
    import numpy as np
    e = m.copy()
    e[1:-1, 1:-1] = m[1:-1, 1:-1] & m[:-2, 1:-1] & m[2:, 1:-1] & m[1:-1, :-2] & m[1:-1, 2:]
    return m & ~e


def overlay(sheet, view, ref, our):
    import numpy as np
    img = np.full((CANVAS_H, CANVAS_W, 3), 0.12, np.float32)
    img[ref & ~our] = (1.0, 0.25, 0.2)
    img[our & ~ref] = (0.2, 0.5, 1.0)
    img[ref & our] = (0.82, 0.82, 0.82)
    for _, f in BANDS:
        y = FOOT_Y - int(f * FIG_H)
        img[y, ::4] = (0.5, 0.5, 0.5)
    x0, y0, x1, y1 = COLOR_BOXES[view]
    fig = sheet[y0:y1, x0:x1]
    s = FIG_H / fig.shape[0]
    fig = resize(fig, FIG_H, int(round(fig.shape[1] * s)))
    right = np.full((CANVAS_H, CANVAS_W, 3), 0.12, np.float32)
    ox = CANVAS_W // 2 - fig.shape[1] // 2
    right[FOOT_Y - FIG_H + 1:FOOT_Y + 1, ox:ox + fig.shape[1]] = fig
    right[outline(our)] = (0.0, 1.0, 1.0)
    a, b = CANVAS_W // 2 - CROP_HALF, CANVAS_W // 2 + CROP_HALF
    return np.concatenate([img[:, a:b], right[:, a:b]], 1)


if __name__ == "__main__":
    if bpy is None:
        launch()
    main()
