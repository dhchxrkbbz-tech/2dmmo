"""Kingdom bridges (wood, stone, stone_large). Bridges run along X, pivot at the centre, ground (y = 0 in Godot) at both ends, flat deck
in the middle, ramps down to the ground at both ends. Numbers (length x width, deck top over the flat middle / ramp length):
  wood         8.0 x 2.4, deck top +0.8, flat 4.0 m, 2.0 m ramps; posts and rails 1.05 m above the deck
  stone        12.0 x 3.0, deck top +1.2, flat 6.0 m, 3.0 m ramps; 2 arches, crown clearance 0.8 m
  stone_large  24.0 x 6.0, deck top +2.0, flat 16.0 m, 4.0 m ramps; 4 arches, crown clearance 1.6 m
Deck top at the ends is 0.0; parapets rise 0.3-0.9 m above the deck. Safe X scale 0.75-1.5."""
import math
import random

from hae import architecture as a
from hae import common as c
from hae import settlement_kit as K

STONE = K.STONE
WOOD = ["#7B4A2A", "#6E4526", "#8B5A2B", "#5E3B20"]
WOOD_D = "#4A2E19"


def _surf(x, half, flat_half, h):
    ax = abs(x)
    if ax <= flat_half:
        return h
    return h * max(0.0, (half - ax) / (half - flat_half))


def _along(mb, x0, x1, half, flat_half, h, y, w, t, dz, color):
    xs = sorted({x0, x1, *[v for v in (-flat_half, flat_half) if x0 < v < x1]})
    for a0, a1 in zip(xs, xs[1:]):
        a.obox(mb, (a0, y, _surf(a0, half, flat_half, h) + dz), (a1, y, _surf(a1, half, flat_half, h) + dz), w, t, color, side=(0, 1, 0))


def _prism_xz(mb, pts, y0, y1, color):
    verts = []
    for y in (y0, y1):
        for x, z in pts:
            v = mb.bm.verts.new((x, y, z))
            mb.colors[v] = c.rgba(color)
            verts.append(v)
    f = mb.bm.faces.new
    f(verts[0:4])
    f(verts[4:8][::-1])
    for k in range(4):
        m = (k + 1) % 4
        f((verts[k], verts[m], verts[4 + m], verts[4 + k]))


def _wood_bridge(mb, rng, length, width, flat, h):
    half, fh, hw = length / 2, flat / 2, width / 2
    n = int(length / .26)
    for i in range(n):
        x0, x1 = -half + i * length / n, -half + (i + 1) * length / n
        yj = rng.uniform(-0.03, 0.03)
        a.obox(mb, (x0 + .015, yj, _surf(x0, half, fh, h) - .05), (x1 - .015, yj, _surf(x1, half, fh, h) - .05),
               width - .3 + rng.uniform(-0.06, 0.0), .1, rng.choice(WOOD), side=(0, 1, 0))
    for sy in (-1, 1):
        y = sy * (hw - .25)
        _along(mb, -half, half, half, fh, h, y, .22, .2, -.2, WOOD_D)
        _along(mb, -half, half, half, fh, h, sy * (hw - .08), .1, .1, .95, rng.choice(WOOD))
        _along(mb, -half, half, half, fh, h, sy * (hw - .08), .1, .1, .55, rng.choice(WOOD))
        for x in (-half + .15, -fh, 0.0, fh, half - .15):
            top = _surf(x, half, fh, h)
            a.block(mb, (x, sy * (hw - .08), (top + 1.05 - .4) / 2), (.2, .2, top + 1.45), WOOD[1], taper=.02)
            a.block(mb, (x, sy * (hw - .08), top + 1.07), (.28, .28, .08), WOOD_D, taper=.03)
        for x in (-half + 1.0, -fh * 0.5, fh * 0.5, half - 1.0):
            top = _surf(x, half, fh, h)
            a.block(mb, (x, sy * (hw - .08), top + 0.75), (0.07, 0.07, 0.4), WOOD[3])
    for x in (-fh, fh):
        for sy in (-1, 1):
            a.block(mb, (x, sy * (hw - .25), (h - .6) / 2 - .2), (.3, .3, h + .4), WOOD_D)
            a.block(mb, (x, sy * (hw - .25), -0.5), (.46, .46, .14), STONE[1], taper=.04)
        a.block(mb, (x, 0, h - 0.5), (0.2, width - 0.4, 0.2), WOOD_D)
    for sx in (-1, 1):
        a.block(mb, (sx * (half - .1), 0, -.02), (.4, width - .3, .14), WOOD_D)
        a.block(mb, (sx * (half - 0.05), 0, 0.02), (0.7, width, 0.1), STONE[0], taper=0.03)
        for sy in (-1, 1):
            K.moss_tufts(mb, rng, sx * (half - 0.4), sx * (half - 0.4) + 0.3, sy * (hw - 0.2), 0.0, 2, scale=0.8)

def _stone_bridge(mb, rng, length, width, flat, h, clear, arches):
    half, fh, hw = length / 2, flat / 2, width / 2
    top_u = h - 0.4
    for sx in (-1, 1):
        xe, xf = sx * half, sx * fh
        _prism_xz(mb, [(xe, -0.3), (xf, -0.3), (xf, h - 0.06), (xe, -0.06)], -hw, hw, "#625D54")
    a.block(mb, (0, 0, h - 0.23), (flat, width, 0.34), STONE[2])
    span = flat / arches
    pw = max(0.5, span * 0.2)
    rx = (span - pw) / 2
    zs = clear * 0.45
    rz = clear - zs
    for k in range(1, arches):
        a.block(mb, (-fh + k * span, 0, (top_u - 0.3) / 2), (pw, width, top_u + 0.3), "#625D54")
        for sy in (-1, 1):
            a.block(mb, (-fh + k * span, sy * (hw + 0.02), (top_u - 0.3) / 2 - 0.1), (pw + 0.5, 0.3, top_u + 0.1), STONE[3], taper=0.1)
    for k in range(arches):
        xc = -fh + (k + .5) * span
        steps = 8
        for side in (-1, 1):
            for q in range(steps):
                t0, t1 = q * 1.5708 / steps, (q + 1) * 1.5708 / steps
                xa, xb = xc + side * rx * math.cos(t0), xc + side * rx * math.cos(t1)
                za, zb = zs + rz * math.sin(t0), zs + rz * math.sin(t1)
                _prism_xz(mb, [(xa, za), (xb, zb), (xb, clear + .08), (xa, clear + .08)], -hw, hw, "#625D54")
        nv = 12 if arches <= 2 else 14
        for q in range(nv):
            t0, t1 = 3.14159 * q / nv, 3.14159 * (q + 1) / nv
            tm = (t0 + t1) / 2
            ca, sa = math.cos(tm), math.sin(tm)
            tl = math.hypot(-sa * rx, ca * rz)
            for sy in (-1, 1):
                a.obox(mb, (xc + ca * rx, sy * (hw + .02), zs + sa * rz),
                       (xc + ca * (rx + .34), sy * (hw + .02), zs + sa * (rz + .34)), (t1 - t0) * rx * 1.05, .14,
                       rng.choice(STONE) if q != nv // 2 else STONE[0], side=(-sa * rx / tl, 0, ca * rz / tl))
    n_p = int(length * 1.0)
    for q in range(n_p):
        x0, x1 = -half + length * q / n_p, -half + length * (q + 1) / n_p
        for j in range(2 if width < 4 else 4):
            wj = (width - .7) / (2 if width < 4 else 4)
            y = -(width - .7) / 2 + wj * (j + 0.5)
            a.obox(mb, (x0 + 0.02, y, _surf(x0, half, fh, h) - .06), (x1 - 0.02, y, _surf(x1, half, fh, h) - .06), wj - 0.03, .12,
                   rng.choice(STONE), side=(0, 1, 0))
    for sy in (-1, 1):
        _along(mb, -half, half, half, fh, h, sy * (hw - .2), .36, .6, .3, rng.choice(STONE))
        _along(mb, -half, half, half, fh, h, sy * (hw - .2), .46, .1, .62, STONE[3])
        for x in (-half + .2, -fh, 0.0, fh, half - .2):
            a.block(mb, (x, sy * (hw - .2), _surf(x, half, fh, h) + .72), (.52, .52, .24), STONE[0], taper=.05)
    for _ in range(6 if arches <= 2 else 10):
        x = rng.uniform(-half + 1, half - 1)
        a.block(mb, (x, rng.choice((-1, 1)) * (hw - .2), _surf(x, half, fh, h) + .62), (.5, .32, .1), rng.choice(K.MOSS), taper=.05)


def bridge(kind, seed, name):
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    mb.bevel_boxes = False
    if kind == "wood":
        _wood_bridge(mb, rng, 8.0, 2.4, 4.0, 0.8)
    elif kind == "stone_large":
        _stone_bridge(mb, rng, 24.0, 6.0, 16.0, 2.0, 1.6, 4)
    else:
        _stone_bridge(mb, rng, 12.0, 3.0, 6.0, 1.2, 0.8, 2)
    c.finish_static(mb, name, 1024 if kind != "stone_large" else 2048, 8.0, wear=("wild", {"dirt": .2, "moss": .25}), pbr="full")
