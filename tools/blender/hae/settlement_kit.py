"""Shared detail helpers for the settlement props (houses, keep, gates, walls, bridges, clutter): tiled roofs, thatch, moss,
heraldic banners, framed windows and doors, coursed stone. Palette is slightly darker and more desaturated than the first
art pass; heraldry is kingdom blue + gold. Blender axes: front -Y, Z up."""
import math

from mathutils import Vector

from hae import architecture as a
from hae import common as c

STONE = ["#8C8576", "#7C766A", "#999083", "#716B60"]
STONE_DARK = "#625D54"
MORTAR = "#6A655B"
TERRACOTTA = ["#93412F", "#82382B", "#A04B37", "#8A3E2E"]
SLATE = ["#58788F", "#4E6C85", "#6486A0", "#567490"]
OCHRE = ["#A8662E", "#975A29", "#B5742F", "#9E5F2B"]
THATCH = ["#B89A52", "#A68844", "#C4A860", "#9A7E3E"]
WOOD = ["#6E4526", "#7B4A2A", "#5E3B20", "#855530"]
PLASTER = ["#DCCBA2", "#D3C196", "#E2D2AD"]
BLUE = "#2F5D8A"
BLUE_DARK = "#244A6E"
GOLD = "#D9A441"
MOSS = ["#3F5A2C", "#486634", "#394F27"]
IRON = "#43474F"
GLASS = "#5F8199"


def tile(mb, p_lo_l, p_lo_r, p_up_l, p_up_r, n, thick, color):
    """Closed overlapping roof tile: lower edge p_lo (thick above the surface along normal n), upper edge tucked in."""
    n = Vector(n) * thick
    ll, lr, ul, ur = (Vector(p) for p in (p_lo_l, p_lo_r, p_up_l, p_up_r))
    pts = [ll, lr, ll + n, lr + n, ul + n * 0.15, ur + n * 0.15]
    a.solid(mb, pts, [(0, 1, 3, 2), (2, 3, 5, 4), (0, 4, 5, 1), (0, 2, 4), (1, 5, 3)], color)


def roof_slope(mb, rng, x0, x1, y_eave, z_eave, y_ridge, z_ridge, rows, tile_w, colors, thick=0.07, lift=0.0):
    """Rows of staggered tiles from the eave (y_eave, z_eave) up to the ridge; the slope may face +Y or -Y."""
    d = Vector((0, y_ridge - y_eave, z_ridge - z_eave))
    length = d.length
    d.normalize()
    n = Vector((0, -d.z, d.y)) if y_ridge < y_eave else Vector((0, d.z, -d.y))
    if n.z < 0:
        n = -n
    step = length / rows
    span = x1 - x0
    for r in range(rows):
        s0 = r * step
        s1 = min(length, s0 + step * 1.45)
        off = (tile_w * 0.5) if r % 2 else 0.0
        x = x0 - off
        while x < x1 - 0.02:
            xa, xb = max(x, x0), min(x + tile_w, x1)
            if xb - xa > 0.06:
                lo = Vector((0, y_eave, z_eave)) + d * s0 + n * lift
                up = Vector((0, y_eave, z_eave)) + d * s1 + n * lift
                tile(mb, (xa + 0.012, lo.y, lo.z), (xb - 0.012, lo.y, lo.z), (xa + 0.012, up.y, up.z), (xb - 0.012, up.y, up.z), n,
                     thick * (1.0 + 0.5 * (r == 0)), rng.choice(colors))
            x += tile_w
        if span <= 0:
            break


def gable_roof(mb, rng, run, rise, base, length, colors, rows=7, tile_w=0.7, overhang=0.0, rake=0.0):
    """Tiled gable roof, ridge along X at z base+rise: tile courses, rounded ridge cap, fascia, rafter tails and barge boards."""
    x0, x1 = -length / 2, length / 2
    eave_out = 0.0
    for sy in (-1, 1):
        roof_slope(mb, rng, x0, x1, sy * (run + eave_out), base, 0.0, base + rise, rows, tile_w, colors)
        a.block(mb, (0, sy * (run + 0.03), base - 0.06), (length - 0.04, 0.12, 0.22), WOOD[2])
        for i in range(int(length / 0.9) + 1):
            x = x0 + 0.25 + i * (length - 0.5) / max(1, int(length / 0.9))
            a.obox(mb, (x, sy * (run - 0.05), base - 0.16), (x, sy * (run + 0.22), base - 0.02), 0.09, 0.08, WOOD[2], side=(1, 0, 0))
    seg = 0.8
    xs = x0 - 0.05
    while xs < x1:
        xe = min(xs + seg, x1 + 0.05)
        a.block(mb, ((xs + xe) / 2, 0, base + rise + 0.07), (xe - xs - 0.03, 0.34, 0.2), rng.choice(colors), taper=0.05)
        xs += seg
    a.block(mb, (0, 0, base + rise + 0.18), (length + 0.06, 0.12, 0.06), WOOD[2])
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.obox(mb, (sx * (length / 2 + 0.03), sy * run, base - 0.02), (sx * (length / 2 + 0.03), 0, base + rise + 0.08), 0.1, 0.07,
                   WOOD[2], side=(1, 0, 0))


def thatch_roof(mb, rng, run, rise, base, length, rows=7, cx=0.0):
    """Thick shaggy thatch: stacked wavy-edged bundles with a hanging eave fringe and a ridge roll."""
    x0, x1 = cx - length / 2, cx + length / 2
    for sy in (-1, 1):
        d = Vector((0, -sy * run, rise)).normalized()
        n = Vector((0, sy * rise, run)).normalized()
        slope = math.hypot(run, rise)
        step = slope / rows
        for r in range(rows):
            s0, s1 = r * step - 0.05, (r + 1.5) * step
            lo = Vector((0, sy * run, base)) + d * s0
            hi = Vector((0, sy * run, base)) + d * min(s1, slope)
            x = x0 - (0.28 if r % 2 else 0.0)
            while x < x1:
                w = rng.uniform(0.45, 0.75)
                xa, xb = max(x, x0), min(x + w, x1)
                if xb - xa > 0.08:
                    drop = rng.uniform(0.0, 0.1) if r == 0 else 0.0
                    ll, lr = lo + Vector((0, 0, -drop)), lo + Vector((0, 0, -drop))
                    tile(mb, (xa, ll.y, ll.z), (xb - 0.02, lr.y, lr.z), (xa, hi.y, hi.z), (xb - 0.02, hi.y, hi.z), n,
                         0.16 + 0.04 * rng.random(), rng.choice(THATCH))
                x += w
    xs = x0 - 0.05
    while xs < x1:
        xe = min(xs + 0.7, x1 + 0.05)
        a.block(mb, ((xs + xe) / 2, 0, base + rise + 0.09), (xe - xs - 0.02, 0.5, 0.26), rng.choice(THATCH), taper=0.07)
        xs += 0.7


def chimney(mb, rng, x, y, z0, height, size=0.9):
    """Coursed stone chimney with a corbelled cap and a flue pot."""
    n = max(3, int(height / 0.32))
    h = height / n
    for i in range(n):
        s = size * (1 + 0.0 * i)
        a.block(mb, (x, y, z0 + h * (i + 0.5)), (s - 0.02 + rng.uniform(-0.03, 0.03), s - 0.02 + rng.uniform(-0.03, 0.03), h - 0.02),
                rng.choice(STONE), taper=0.015, yaw=rng.uniform(-2, 2))
    a.block(mb, (x, y, z0 + height + 0.06), (size + 0.2, size + 0.2, 0.12), STONE[1], taper=0.03)
    a.block(mb, (x, y, z0 + height + 0.16), (size + 0.08, size + 0.08, 0.08), STONE[0], taper=0.02)
    a.tube(mb, (x, y, z0 + height + 0.2), (x, y, z0 + height + 0.5), [(0, .17, .17), (.3, .14, .14), (1, .17, .17)], 8, "#8B4A32")
    a.tube(mb, (x, y, z0 + height + 0.18), (x, y, z0 + height + 0.2), [(0, .3, .3), (1, .3, .3)], 4, STONE_DARK)


def moss_tufts(mb, rng, x0, x1, y, z, count, depth=0.3, scale=1.0):
    """Moss cushions and grass tufts along a base line."""
    for _ in range(count):
        x = rng.uniform(x0, x1)
        s = rng.uniform(0.18, 0.4) * scale
        a.block(mb, (x, y + rng.uniform(-depth, depth) * 0.3, z + 0.03 * s), (s * 1.6, s, 0.1 * scale + rng.uniform(0, 0.05)), rng.choice(MOSS),
                taper=0.04, yaw=rng.uniform(0, 180))


def banner(mb, x, y, z_top, w=0.7, h=1.7, yaw=0.0, facing=-1, pole=True):
    """Hanging heraldic banner: blue cloth with a gold border, a gold chevron-and-star emblem and a swallow-tail hem.
    The cloth faces `facing` (-1 = -Y) after rotating by yaw about Z."""
    co, si = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))

    def P(px, py, pz):
        return (x + px * co - py * si, y + px * si + py * co, pz)

    if pole:
        a.obox(mb, P(-w / 2 - 0.06, 0, z_top + 0.03), P(w / 2 + 0.06, 0, z_top + 0.03), 0.07, 0.07, WOOD[2], side=(0, 0, 1))
        for sx in (-1, 1):
            a.block(mb, P(sx * (w / 2 + 0.08), 0, z_top + 0.03), (0.1, 0.1, 0.1), GOLD, yaw=yaw)
    fy = facing * 0.02
    a.block(mb, P(0, fy, z_top - h / 2 + 0.1), (w, 0.03, h - 0.2), BLUE, yaw=yaw)
    for sx in (-1, 1):
        a.block(mb, P(sx * (w / 2 - 0.035), fy + facing * 0.012, z_top - h / 2 + 0.1), (0.07, 0.03, h - 0.2), GOLD, yaw=yaw)
    a.block(mb, P(0, fy + facing * 0.012, z_top - 0.07), (w, 0.03, 0.12), GOLD, yaw=yaw)
    pts = [P(-w / 2, fy, z_top - h + 0.2), P(w / 2, fy, z_top - h + 0.2), P(0, fy, z_top - h + 0.02)]
    a.solid(mb, [(p[0], p[1] - 0.015, p[2]) for p in pts] + [(p[0], p[1] + 0.015, p[2]) for p in pts],
            [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], BLUE_DARK)
    ey = fy + facing * 0.014
    a.solid(mb, [P(-w * 0.28, ey, z_top - h * 0.5), P(0, ey, z_top - h * 0.5 - 0.22), P(w * 0.28, ey, z_top - h * 0.5),
                 P(w * 0.28, ey, z_top - h * 0.5 - 0.1), P(0, ey, z_top - h * 0.5 - 0.34), P(-w * 0.28, ey, z_top - h * 0.5 - 0.1)],
            [(0, 1, 4, 5), (1, 2, 3, 4)], GOLD)
    a.block(mb, P(0, ey, z_top - h * 0.5 + 0.2), (0.16, 0.025, 0.16), GOLD, yaw=yaw + 45)


def shield_plaque(mb, x, y, z, yaw=0.0, size=0.5):
    """Wall-mounted blue heater shield with gold rim and cross."""
    co, si = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))

    def P(px, py, pz):
        return (x + px * co - py * si, y + px * si + py * co, z + pz)

    s = size
    outer = [P(-s / 2, 0, s / 2), P(s / 2, 0, s / 2), P(s / 2, 0, 0), P(0, 0, -s * 0.62), P(-s / 2, 0, 0)]
    a.solid(mb, [(p[0], p[1] - 0.04, p[2]) for p in outer] + [(p[0], p[1] + 0.02, p[2]) for p in outer],
            [(4, 3, 2, 1, 0), (5, 6, 7, 8, 9)] + [(i, (i + 1) % 5, 5 + (i + 1) % 5, 5 + i) for i in range(5)], GOLD)
    inner = [P(-s * 0.4, 0, s * 0.42), P(s * 0.4, 0, s * 0.42), P(s * 0.4, 0, 0.02), P(0, 0, -s * 0.5), P(-s * 0.4, 0, 0.02)]
    a.solid(mb, [(p[0], p[1] - 0.06, p[2]) for p in inner] + [(p[0], p[1] + 0.02, p[2]) for p in inner],
            [(4, 3, 2, 1, 0), (5, 6, 7, 8, 9)] + [(i, (i + 1) % 5, 5 + (i + 1) % 5, 5 + i) for i in range(5)], BLUE)
    a.block(mb, P(0, -0.07, s * 0.12), (0.07, 0.03, s * 0.7), GOLD, yaw=yaw)
    a.block(mb, P(0, -0.07, s * 0.2), (s * 0.55, 0.03, 0.07), GOLD, yaw=yaw)


def window(mb, x, y, z, w=0.9, h=1.1, depth=0.14, side=-1, shutters=True, frame=None, flowers=False, yaw_axis="x", shutter_col="#2F5D8A"):
    """Framed leaded window on a wall facing `side` (-1 = -Y, +1 = +Y; yaw_axis 'y' puts it on an X-facing wall).
    Glass, mullion cross, sill, lintel, optional blue shutters and flower box."""
    frame = frame or WOOD[0]
    f = 0.07
    sd = side

    def col(px, py, pz, sx, sy, sz, color):
        if yaw_axis == "x":
            a.block(mb, (x + px, y + sd * py, z + pz), (sx, sy, sz), color)
        else:
            a.block(mb, (x + sd * py, y + px, z + pz), (sy, sx, sz), color)

    col(0, 0, 0, w, 0.06, h, GLASS)
    for sx in (-1, 1):
        col(sx * (w / 2 + f / 2), depth * 0.3, 0, f, depth, h + 2 * f, frame)
    col(0, depth * 0.3, h / 2 + f / 2, w + 2 * f, depth, f, frame)
    col(0, depth * 0.3, -h / 2 - f / 2, w + 2 * f, depth, f, frame)
    col(0, depth * 0.5, 0, 0.045, depth * 0.8, h, frame)
    col(0, depth * 0.5, 0.1, w, depth * 0.8, 0.045, frame)
    col(0, depth * 1.6, -h / 2 - f - 0.04, w + 0.3, depth * 3.0, 0.08, STONE[1])
    col(0, depth * 0.8, h / 2 + f + 0.06, w + 0.34, depth * 1.6, 0.12, STONE[0])
    if shutters:
        for sx in (-1, 1):
            col(sx * (w / 2 + f + 0.2), depth * 1.3, 0, 0.36, 0.05, h + 0.1, shutter_col)
            col(sx * (w / 2 + f + 0.2), depth * 1.3 + 0.03, 0.16, 0.2, 0.02, 0.5, BLUE_DARK)
    if flowers:
        col(0, depth * 3.4, -h / 2 - 0.2, w + 0.2, 0.28, 0.2, WOOD[0])
        for i in range(5):
            col(-w / 2 + 0.1 + i * (w - 0.2) / 4, depth * 3.4, -h / 2 - 0.02, 0.15, 0.17, 0.16, ["#C8402E", "#D9A441", "#7DA33B", "#E4D2A8", "#C8402E"][i])


def door(mb, x, y, z0, w=1.4, h=2.4, side=-1, depth=0.14, arch=False, color="#7B4A2A", step2=False):
    """Plank door with iron straps, ring handle, stone threshold and frame."""
    sd = side
    for i in range(4):
        a.block(mb, (x - w * 0.375 + i * w / 4, y + sd * 0.03, z0 + h / 2), (w / 4 - 0.01, 0.07, h), WOOD[i % 2 + 1] if color == "#7B4A2A" else color, taper=0.008)
    for sx in (-1, 1):
        a.block(mb, (x + sx * (w / 2 + 0.07), y + sd * 0.06, z0 + h / 2 + 0.07), (0.14, depth, h + 0.14), WOOD[0])
    a.block(mb, (x, y + sd * 0.06, z0 + h + 0.14), (w + 0.4, depth, 0.16), WOOD[2])
    a.block(mb, (x, y + sd * 0.1, z0 + h + 0.3), (w + 0.5, depth * 1.4, 0.16), STONE[0], taper=0.02)
    for z in (0.35, h - 0.4):
        a.block(mb, (x, y + sd * 0.075, z0 + z), (w - 0.1, 0.03, 0.12), IRON)
        a.block(mb, (x - w * 0.34, y + sd * 0.09, z0 + z), (0.1, 0.03, 0.18), IRON, taper=0.02)
    a.tube(mb, (x + w * 0.3, y + sd * 0.08, z0 + h * 0.46), (x + w * 0.3, y + sd * 0.14, z0 + h * 0.46), [(0, .05, .05), (1, .05, .05)], 6, IRON)
    a.block(mb, (x, y + sd * 0.4, z0 - 0.02), (w + 0.6, 0.8, 0.14), STONE[0], taper=0.03)
    if step2:
        a.block(mb, (x, y + sd * 0.95, z0 - 0.08), (w + 0.2, 0.5, 0.08), STONE[2], taper=0.03)


def stone_blocks(mb, rng, x0, x1, z0, z1, y, depth, row_h=0.45, wmin=0.45, wmax=0.9, colors=None, face=-1):
    """Fine-coursed ashlar: many small blocks so the stone reads as masonry (use sparingly for tri budget)."""
    a.courses(mb, rng, x0, x1, z0, z1, depth, row_h, wmin, wmax, colors=colors or STONE, y=y)


def brace_beam(mb, p0, p1, w=0.14, t=0.1, color=None, side=(0, 1, 0)):
    a.obox(mb, p0, p1, w, t, color or WOOD[0], side=side)


def cone_roof(mb, rng, cx, cy, z0, z1, r0, rows, colors, n=18, lip=0.07, profile=None):
    """Tiled conical roof as stacked flared bands: radius follows profile(t) (default linear to a point) from r0 at z0."""
    prof = profile or (lambda t: r0 * (1 - t))
    for i in range(rows):
        t0, t1 = i / rows, (i + 1) / rows
        ta = min(1.0, t1 + 0.9 / rows)
        ra0, ra1 = prof(t0) + lip, max(0.0, prof(ta))
        zb0, zb1 = z0 + (z1 - z0) * t0, z0 + (z1 - z0) * ta
        mb.tube((cx, cy, zb0), (cx, cy, zb1), [(0, ra0, ra0), (0.1, ra0 - lip * 0.6, ra0 - lip * 0.6), (1, ra1, ra1)], n, B_, [(1.0, rng.choice(colors))], 1)


B_ = [(0, "x")]


def corbels(mb, rng, x0, x1, y, z, count, depth=0.2, w=0.26, h=0.3, axis="x", color=None):
    """Stepped stone brackets under a parapet (machicolation line) along X at fixed y, or along Y at fixed x (axis='y')."""
    step = (x1 - x0) / count
    sgn = 1 if y >= 0 else -1
    for i in range(count):
        p = x0 + step * (i + 0.5)
        pos = (p, y, z) if axis == "x" else (y, p, z)
        size = (w, depth, h) if axis == "x" else (depth, w, h)
        a.block(mb, pos, size, color or rng.choice(STONE), taper=0.04)


def arrow_slit(mb, x, y, z, side=-1, axis="x", h=0.9, w=0.14):
    """Narrow stone-framed arrow slit on a wall; axis 'x' = wall faces +-Y, 'y' = wall faces +-X."""
    def put(px, py, pz, sx, sy, sz, col):
        if axis == "x":
            a.block(mb, (x + px, y + side * py, z + pz), (sx, sy, sz), col)
        else:
            a.block(mb, (x + side * py, y + px, z + pz), (sy, sx, sz), col)
    put(0, 0.0, 0, w, 0.06, h, "#1F2730")
    put(0, 0.03, 0, w + 0.22, 0.06, h + 0.22, STONE[2])
    put(0, 0.04, h / 2 + 0.16, w + 0.36, 0.1, 0.1, STONE[3])


def barrel_bands(mb, z_list, r_fn, n=14):
    for z in z_list:
        r = r_fn(z)
        mb.tube((0, 0, z - 0.025), (0, 0, z + 0.025), [(0, r, r), (1, r, r)], n, B_, [(1.0, IRON)], 1)
