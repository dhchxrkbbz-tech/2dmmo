"""Modular city-building parts on the 4 m grid. Footprint centred on the origin, ground at z=0, front is -Y.
Wall pieces are 4.0 m wide (X), 0.5 m deep and 3.2 m tall; roofs and gables are built at wall-top height."""
import math
import random

from mathutils import Vector

from hae import common as c

WALL_W, WALL_T, WALL_H = 4.0, 0.5, 3.2
PLASTER = "#E4D2A8"
TIMBER = "#6E4526"
TIMBER_DARK = "#54331C"
STONE = ["#9C9182", "#8A8070", "#A89E8E", "#7E7566"]
ROOF = ["#A6402F", "#94362A", "#B24A36"]
IRON = "#4B4F5C"
B = [(0, "x")]


def new(seed: int, bevel: bool = False):
    c.reset_scene()
    mb = c.MeshBuilder()
    mb.bevel_boxes = bevel
    return mb, random.Random(seed)


def solid(mb, pts, faces, color):
    verts = []
    for p in pts:
        v = mb.bm.verts.new(p)
        mb.colors[v] = c.rgba(color)
        verts.append(v)
    for f in faces:
        mb.bm.faces.new([verts[i] for i in f])


def obox(mb, a, b, w, t, color, side=(0, 1, 0), taper=0.0):
    """Box from point a to b with a w x t cross-section; `side` fixes the w direction; taper shrinks the b end."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    u = Vector(side)
    u = (u - d * u.dot(d)).normalized()
    v = d.cross(u)
    pts = []
    for end, k in ((a, 0.0), (b, taper)):
        for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            pts.append(end + u * (su * (w / 2 - k)) + v * (sv * (t / 2 - k)))
    faces = [(0, 1, 2, 3), (7, 6, 5, 4)] + [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)]
    solid(mb, pts, faces, color)


def block(mb, centre, size, color, taper=0.0, yaw=0.0):
    mb.box(centre, size, color, taper=taper, yaw=yaw)


def tube(mb, p0, p1, profile, n, colors, subdiv=1):
    mb.tube(p0, p1, profile, n, B, colors, subdiv)


def _panel(mb, rng, x0, x1, z0, z1, brace=True):
    w, h = x1 - x0, z1 - z0
    if w < 0.05 or h < 0.05:
        return
    block(mb, ((x0 + x1) / 2, rng.uniform(-0.01, 0.01), (z0 + z1) / 2), (w, 0.4, h), PLASTER, taper=0.02)
    if brace and w > 0.9 and h > 1.0:
        left, right = (x0 + 0.05, x1 - 0.05)
        a, b = (left, right) if rng.random() < 0.5 else (right, left)
        obox(mb, (a, 0, z0 + 0.04), (b, 0, z1 - 0.04), 0.13, 0.46, TIMBER)


def _post(mb, x, z0, z1, w=0.2):
    block(mb, (x, 0, (z0 + z1) / 2), (w, 0.5, z1 - z0), TIMBER)


def _stone_base(mb, rng, x0, x1):
    x = x0
    while x < x1 - 0.01:
        w = min(rng.uniform(0.6, 1.0), x1 - x)
        if x1 - x - w < 0.3:
            w = x1 - x
        block(mb, (x + w / 2, 0, 0.24), (w - 0.03, 0.58 - rng.uniform(0, 0.04), 0.48), rng.choice(STONE), taper=0.03)
        x += w


def timber_wall(mb, rng, kind=None):
    """kind None | door | window: solid wall, 1.4 x 2.6 m door, or 1.0 m window opening with shutters."""
    half = WALL_W / 2
    top = WALL_H
    block(mb, (0, 0, top - 0.15), (WALL_W, 0.52, 0.3), TIMBER_DARK)
    for sx in (-1, 1):
        _post(mb, sx * (half - 0.11), 0.48, top - 0.3, 0.22)
    if kind is None:
        _stone_base(mb, rng, -half, half)
        _post(mb, 0, 0.48, top - 0.3, 0.2)
        _panel(mb, rng, -half + 0.22, -0.1, 0.5, top - 0.3)
        _panel(mb, rng, 0.1, half - 0.22, 0.5, top - 0.3)
        block(mb, (0, 0, 0.55), (WALL_W - 0.4, 0.5, 0.12), TIMBER)
    elif kind == "door":
        _stone_base(mb, rng, -half, -0.8)
        _stone_base(mb, rng, 0.8, half)
        for sx in (-1, 1):
            _post(mb, sx * 0.78, 0.0, 2.9, 0.16)
        _panel(mb, rng, -half + 0.22, -0.86, 0.5, top - 0.3)
        _panel(mb, rng, 0.86, half - 0.22, 0.5, top - 0.3)
        block(mb, (0, 0, 2.67), (1.7, 0.5, 0.14), TIMBER_DARK)
        _panel(mb, rng, -0.7, 0.7, 2.74, top - 0.3, False)
        for i in range(4):
            block(mb, (-0.525 + i * 0.35, -0.1, 1.28), (0.34, 0.1, 2.5), "#7B4A2A" if i % 2 else "#8B5A2B", taper=0.01)
        for z in (0.55, 2.0):
            block(mb, (0, -0.17, z), (1.34, 0.04, 0.14), IRON)
        block(mb, (0.45, -0.19, 1.2), (0.1, 0.05, 0.1), "#D9A441")
        block(mb, (0, -0.42, 0.05), (1.9, 0.9, 0.1), STONE[0], taper=0.04)
    else:
        _stone_base(mb, rng, -half, half)
        for sx in (-1, 1):
            _post(mb, sx * 0.58, 0.48, 2.9, 0.16)
        _panel(mb, rng, -half + 0.22, -0.66, 0.5, top - 0.3)
        _panel(mb, rng, 0.66, half - 0.22, 0.5, top - 0.3)
        _panel(mb, rng, -0.5, 0.5, 0.5, 1.2, False)
        _panel(mb, rng, -0.5, 0.5, 2.3, top - 0.3, False)
        block(mb, (0, 0, 1.2), (1.2, 0.5, 0.1), TIMBER)
        block(mb, (0, 0, 2.28), (1.2, 0.5, 0.12), TIMBER)
        block(mb, (0, -0.02, 1.75), (1.0, 0.1, 1.0), "#6C8FA6")
        block(mb, (0, -0.05, 1.75), (0.06, 0.12, 1.0), TIMBER)
        block(mb, (0, -0.05, 1.75), (1.0, 0.12, 0.06), TIMBER)
        block(mb, (0, -0.33, 1.1), (1.3, 0.3, 0.1), TIMBER_DARK)
        for sx in (-1, 1):
            obox(mb, (sx * 0.52, -0.27, 1.75), (sx * 0.97, -0.52, 1.75), 1.0, 0.05, "#A6402F", side=(0, 0, 1))


def gable_wall(mb):
    """Triangular gable-end infill above a 4 m wall: base z 3.2, apex z 4.7."""
    half = WALL_W / 2
    z0, z1 = WALL_H - 0.02, 4.75
    pts = [(-half, -0.2, z0), (half, -0.2, z0), (0, -0.2, z1), (-half, 0.2, z0), (half, 0.2, z0), (0, 0.2, z1)]
    solid(mb, pts, [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)], PLASTER)
    for sx in (-1, 1):
        obox(mb, (sx * (half - 0.05), 0, z0), (sx * 0.06, 0, z1 - 0.02), 0.16, 0.5, TIMBER, side=(0, 1, 0))
    block(mb, (0, 0, 3.5), (WALL_W - 0.5, 0.5, 0.14), TIMBER)
    block(mb, (0, 0, 4.0), (0.14, 0.5, 0.9), TIMBER)
    block(mb, (0, -0.22, 3.95), (0.34, 0.1, 0.46), "#2B3A4A")
    block(mb, (0, -0.26, 3.69), (0.5, 0.14, 0.08), TIMBER_DARK)


def gable_roof(mb, rng, run=2.4, rise=1.9, base=3.1, length=4.0):
    """Thick-overhang gable roof, ridge along X, five stepped shingle courses per slope."""
    n = 5
    for sy in (-1, 1):
        for k in range(n):
            t0, t1 = k / n, (k + 1) / n
            obox(mb, (0, sy * run * (1 - t0), base + rise * t0), (0, sy * run * (1 - t1), base + rise * t1),
                 length - 0.04 + 0.1 * (k % 2), 0.16 + 0.05 * (n - k) / n, rng.choice(ROOF), side=(1, 0, 0))
        block(mb, (0, sy * (run - 0.02), base - 0.12), (length - 0.1, 0.16, 0.26), TIMBER_DARK)
    block(mb, (0, 0, base + rise + 0.06), (length + 0.04, 0.4, 0.28), "#7E2D22")
    block(mb, (0, 0, base), (length - 0.1, 2 * run - 0.4, 0.2), TIMBER_DARK)


def courses(mb, rng, x0, x1, z0, z1, depth, row_h=0.55, wmin=0.7, wmax=1.2, colors=STONE, y=0.0):
    """Irregular coursed masonry: staggered rows, per-block size/depth/yaw/colour jitter, ragged top."""
    rows = max(1, round((z1 - z0) / row_h))
    hs = [rng.uniform(0.8, 1.2) for _ in range(rows)]
    hs = [h * (z1 - z0) / sum(hs) for h in hs]
    z = z0
    for r, h in enumerate(hs):
        x = x0 - (rng.uniform(0, 0.5) if r % 2 else 0.0)
        while x < x1 - 0.01:
            w = rng.uniform(wmin, wmax)
            xa, xb = max(x, x0), min(x + w, x1)
            if x1 - xb < wmin * 0.5:
                xb = x1
            if xb - xa > 0.1:
                top = h - (rng.uniform(0, 0.05) if r == rows - 1 else 0.0)
                block(mb, ((xa + xb) / 2, y + rng.uniform(-0.03, 0.03), z + top / 2),
                      (xb - xa - 0.03, depth - rng.uniform(0, 0.08), top - 0.02), rng.choice(colors),
                      taper=rng.uniform(0.01, 0.05), yaw=rng.uniform(-1.5, 1.5))
            x = xb if xb == x1 else x + w
        z += h


def stone_ring(mb, rng, radius, count, size, z, colors=STONE):
    for i in range(count):
        a = 2 * math.pi * i / count + rng.uniform(-0.03, 0.03)
        block(mb, (radius * math.cos(a), radius * math.sin(a), z + rng.uniform(-0.02, 0.02)), size,
              rng.choice(colors), taper=0.03, yaw=math.degrees(a) + 90)


def crenellations(mb, rng, x0, x1, y, z, depth, count, h=0.55):
    step = (x1 - x0) / count
    for i in range(0, count, 2):
        block(mb, (x0 + step * (i + 0.5), y, z + h / 2), (step * 0.95, depth, h), rng.choice(STONE), taper=0.03)


def arch(mb, rng, centre_z, radius, thick, depth, n=9):
    """Semicircular stone arch of voussoirs about X=0 over an opening of the given radius."""
    for i in range(n):
        am = math.pi * (i + 0.5) / n
        w = math.pi / n * (radius + thick / 2) * 1.05
        d = Vector((math.cos(am), 0, math.sin(am)))
        mid = Vector((0, 0, centre_z)) + d * (radius + thick / 2)
        obox(mb, mid - d * (thick / 2), mid + d * (thick / 2), depth, w, rng.choice(STONE), side=(0, 1, 0))
