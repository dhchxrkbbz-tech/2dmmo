"""Town modules and clutter: timber walls, gable wall, roof module, market stall, well, lantern post, barrel, crate, fences.
Blender axes: front -Y (glTF +Z), Z up, base-centre pivot unless a builder docstring says otherwise. Contracts per builder."""
import math

from mathutils import Vector

from hae import architecture as a
from hae import common as c
from hae import settlement_kit as K

W = K.WOOD
ST = K.STONE
WALL_W, WALL_H = 4.0, 3.2


def _plaster(rng):
    return rng.choice(K.PLASTER)


def _panel(mb, rng, x0, x1, z0, z1, brace=True):
    w, h = x1 - x0, z1 - z0
    if w < 0.05 or h < 0.05:
        return
    a.block(mb, ((x0 + x1) / 2, rng.uniform(-0.01, 0.01), (z0 + z1) / 2), (w, 0.4, h), _plaster(rng), taper=0.02)
    if brace and w > 0.9 and h > 1.0:
        left, right = (x0 + 0.05, x1 - 0.05)
        p, q = (left, right) if rng.random() < 0.5 else (right, left)
        a.obox(mb, (p, 0, z0 + 0.04), (q, 0, z1 - 0.04), 0.13, 0.46, W[0])
        for z in (z0 + h * 0.3, z0 + h * 0.7):
            a.block(mb, ((x0 + x1) / 2 + rng.uniform(-0.2, 0.2), -0.215, z), (0.1, 0.02, 0.08), K.STONE_DARK)


def _post(mb, x, z0, z1, w=0.2):
    a.block(mb, (x, 0, (z0 + z1) / 2), (w, 0.5, z1 - z0), W[0])


def _stone_base(mb, rng, x0, x1):
    a.courses(mb, rng, x0, x1, 0.0, 0.48, 0.58, 0.24, 0.5, 0.9, colors=ST, y=0.0)


def timber_wall(mb, rng, kind=None):
    """kind None | door | window: solid wall, 1.4 x 2.6 m door, or 1.0 m window opening with shutters."""
    half, top = WALL_W / 2, WALL_H
    a.block(mb, (0, 0, top - 0.15), (WALL_W, 0.52, 0.3), W[2])
    for sx in (-1, 1):
        _post(mb, sx * (half - 0.11), 0.48, top - 0.3, 0.22)
    if kind is None:
        _stone_base(mb, rng, -half, half)
        _post(mb, 0, 0.48, top - 0.3, 0.2)
        _panel(mb, rng, -half + 0.22, -0.1, 0.5, top - 0.3)
        _panel(mb, rng, 0.1, half - 0.22, 0.5, top - 0.3)
        a.block(mb, (0, 0, 0.55), (WALL_W - 0.4, 0.5, 0.12), W[0])
        a.block(mb, (0, 0, 2.2), (WALL_W - 0.4, 0.5, 0.1), W[0])
        K.moss_tufts(mb, rng, -half, half, -0.3, 0.0, 4)
    elif kind == "door":
        _stone_base(mb, rng, -half, -0.8)
        _stone_base(mb, rng, 0.8, half)
        for sx in (-1, 1):
            _post(mb, sx * 0.78, 0.0, 2.9, 0.16)
        _panel(mb, rng, -half + 0.22, -0.86, 0.5, top - 0.3)
        _panel(mb, rng, 0.86, half - 0.22, 0.5, top - 0.3)
        a.block(mb, (0, 0, 2.67), (1.7, 0.5, 0.14), W[2])
        _panel(mb, rng, -0.7, 0.7, 2.74, top - 0.3, False)
        K.door(mb, 0.0, -0.1, 0.1, w=1.3, h=2.5, side=-1)
    else:
        _stone_base(mb, rng, -half, half)
        for sx in (-1, 1):
            _post(mb, sx * 0.58, 0.48, 2.9, 0.16)
        _panel(mb, rng, -half + 0.22, -0.66, 0.5, top - 0.3)
        _panel(mb, rng, 0.66, half - 0.22, 0.5, top - 0.3)
        _panel(mb, rng, -0.5, 0.5, 0.5, 1.2, False)
        _panel(mb, rng, -0.5, 0.5, 2.3, top - 0.3, False)
        a.block(mb, (0, 0, 1.2), (1.2, 0.5, 0.1), W[0])
        a.block(mb, (0, 0, 2.28), (1.2, 0.5, 0.12), W[0])
        K.window(mb, 0, -0.02, 1.75, w=1.0, h=1.0, side=-1, flowers=True)


def gable_wall(mb, rng):
    """Triangular gable-end infill above a 4 m wall: base z 3.2, apex z 4.7."""
    half = WALL_W / 2
    z0, z1 = WALL_H - 0.02, 4.75
    pts = [(-half, -0.2, z0), (half, -0.2, z0), (0, -0.2, z1), (-half, 0.2, z0), (half, 0.2, z0), (0, 0.2, z1)]
    a.solid(mb, pts, [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)], K.PLASTER[0])
    for sx in (-1, 1):
        a.obox(mb, (sx * (half - 0.05), 0, z0), (sx * 0.06, 0, z1 - 0.02), 0.16, 0.5, W[0], side=(0, 1, 0))
    a.block(mb, (0, 0, 3.5), (WALL_W - 0.5, 0.5, 0.14), W[0])
    a.block(mb, (0, 0, 4.0), (0.14, 0.5, 0.9), W[0])
    K.window(mb, 0, -0.2, 3.95, w=0.4, h=0.5, side=-1, shutters=False)


def wall_prop(kind):
    seeds = {None: 21, "door": 22, "window": 23}
    mb, rng = a.new(seeds[kind])
    timber_wall(mb, rng, kind)
    name = {None: "plaster", "door": "door", "window": "window"}[kind]
    c.finish_static(mb, f"prop_wall_{name}", 1024, 10.0, wear=("city", {"moss": 0.15}), pbr="full")


def wall_gable():
    mb, rng = a.new(24)
    gable_wall(mb, rng)
    c.finish_static(mb, "prop_wall_gable", 1024, 10.0, wear=("city", {"moss": 0.1}), pbr="full")


def roof_gable():
    """prop_roof_gable: 4 m roof module, ridge along X, 4.8 m deep with thick eaves; built at wall-top height (z 3.1)."""
    mb, rng = a.new(25)
    K.gable_roof(mb, rng, run=2.4, rise=1.9, base=3.1, length=4.0, colors=K.TERRACOTTA, rows=6, tile_w=0.8)
    a.block(mb, (0, 0, 3.1), (3.9, 4.4, 0.2), W[2])
    c.finish_static(mb, "prop_roof_gable", 1024, 14.0, wear=("city", {"moss": 0.1}), pbr="full")


def market_stall():
    """prop_market_stall: 3.0 x 2.0 m market stall with striped blue/cream awning; footprint 3.2 x 2.2 m."""
    mb, rng = a.new(34)
    for sx in (-1, 1):
        a.block(mb, (sx * 1.45, 0.9, 1.15), (0.14, 0.14, 2.3), W[0])
        a.block(mb, (sx * 1.45, -0.9, 0.95), (0.14, 0.14, 1.9), W[0])
        a.obox(mb, (sx * 1.45, -0.9, 0.2), (sx * 1.45, 0.9, 0.2), 0.07, 0.07, W[2], side=(1, 0, 0))
    a.block(mb, (0, -0.55, 0.45), (2.8, 0.7, 0.9), W[2], taper=0.02)
    for i in range(6):
        a.block(mb, (-1.2 + i * 0.48, -0.9, 0.45), (0.46, 0.04, 0.84), W[i % 3], taper=0.01)
    a.block(mb, (0, -0.55, 0.93), (2.95, 0.85, 0.1), W[0])
    a.block(mb, (0, 0.9, 1.0), (2.9, 0.1, 1.6), W[1])
    for z in (0.5, 1.0, 1.5):
        a.block(mb, (0, 0.84, z), (2.9, 0.05, 0.08), W[2])
    a.block(mb, (-1.0, 0.45, 0.22), (0.7, 0.7, 0.44), W[2], taper=0.02)
    a.block(mb, (-1.0, 0.45, 0.46), (0.76, 0.76, 0.06), W[0])
    a.block(mb, (1.1, 0.5, 0.27), (0.55, 0.45, 0.54), "#B79A62", taper=0.1)
    for i in range(7):
        col = K.BLUE if i % 2 == 0 else "#E4D2A8"
        x0, x1 = -1.65 + i * 0.4714, -1.65 + (i + 1) * 0.4714
        a.obox(mb, ((x0 + x1) / 2, 1.05, 2.32), ((x0 + x1) / 2, -1.2, 1.88), 0.47, 0.07, col, side=(1, 0, 0))
        a.block(mb, ((x0 + x1) / 2, -1.2, 1.78), (0.47, 0.06, 0.18), col if i % 2 else K.GOLD, taper=0.02)
    a.block(mb, (0, -1.22, 1.9), (3.3, 0.05, 0.05), K.GOLD)
    for x, col in ((-1.0, "#C8402E"), (-0.45, "#D9A441"), (0.1, "#7DA33B"), (0.65, "#C8402E")):
        a.block(mb, (x, -0.55, 1.03), (0.4, 0.4, 0.1), W[3])
        mb.ellipsoid((x, -0.55, 1.14), (0.18, 0.18, 0.13), 8, 4, a.B, [(1.0, col)])
    a.block(mb, (1.05, -0.55, 1.12), (0.5, 0.4, 0.14), "#F4EAD5", taper=0.03)
    a.tube(mb, (1.45, 0.9, 2.0), (1.45, -0.9, 2.0), [(0, .02, .02), (1, .02, .02)], 4, "#B79A62")
    for x in (-1.1, -0.4, 0.4):
        a.block(mb, (x, -0.9, 1.7), (0.05, 0.05, 0.28), W[3])
        a.block(mb, (x, -0.92, 1.45), (0.14, 0.1, 0.28), ["#B24A36", "#D9A441", "#6E8F4A"][int(x * 3) % 3], taper=0.04)
    K.banner(mb, 1.45, -0.98, 2.15, w=0.38, h=0.7, facing=-1, pole=False)
    c.finish_static(mb, "prop_market_stall", 1024, 10.0, wear=("city", {"moss": 0.05}), pbr="full")


def well():
    """prop_well: stone well with a small tiled roof; footprint circle radius 1.3 m."""
    mb, rng = a.new(35)
    for row, (z, n) in enumerate(((0.12, 14), (0.38, 14), (0.64, 14), (0.88, 14))):
        a.stone_ring(mb, rng, 0.95 - row * 0.0, n, (0.5, 0.42, 0.25), z, ST)
    a.tube(mb, (0, 0, 0.2), (0, 0, 0.75), [(0, .8, .8), (1, .8, .8)], 16, "#26323A")
    a.stone_ring(mb, rng, 0.95, 16, (0.46, 0.5, 0.1), 1.03, [ST[0], ST[2]])
    a.tube(mb, (0, 0, 0.0), (0, 0, 0.2), [(0, 1.2, 1.2), (1, 1.1, 1.1)], 16, "#6E675B")
    for sx in (-1, 1):
        a.block(mb, (sx * 1.15, 0, 1.2), (0.16, 0.16, 2.4), W[0])
        a.block(mb, (sx * 1.15, 0, 0.15), (0.36, 0.36, 0.3), ST[1], taper=0.04)
        a.obox(mb, (sx * 1.15, 0, 0.5), (sx * 0.6, 0, 2.2), 0.08, 0.08, W[2], side=(0, 1, 0))
    a.obox(mb, (-1.15, 0, 2.3), (1.15, 0, 2.3), 0.16, 0.16, W[2], side=(0, 1, 0))
    a.tube(mb, (-0.3, 0, 2.3), (0.3, 0, 2.3), [(0, .12, .12), (1, .12, .12)], 8, W[2])
    a.obox(mb, (0.3, 0, 2.3), (0.5, 0, 2.3), 0.06, 0.06, K.IRON, side=(0, 1, 0))
    a.obox(mb, (0.5, 0, 2.3), (0.5, 0, 2.05), 0.06, 0.06, K.IRON, side=(0, 1, 0))
    a.block(mb, (0.25, 0, 1.65), (0.04, 0.04, 1.2), "#C9B27C")
    a.tube(mb, (0.25, 0, 0.92), (0.25, 0, 1.2), [(0, .17, .17), (.5, .2, .2), (1, .17, .17)], 8, W[1])
    a.tube(mb, (0.25, 0, 0.91), (0.25, 0, 0.95), [(0, .2, .2), (1, .2, .2)], 8, K.IRON)
    K.gable_roof(mb, rng, run=1.45, rise=0.9, base=2.45, length=2.9, colors=K.SLATE, rows=4, tile_w=0.75)
    c.finish_static(mb, "prop_well", 1024, 10.0, wear=("city", {"moss": 0.35}), pbr="full")


def lantern_post():
    """prop_lantern_post: 3.2 m street lantern on a stone foot, footprint radius 0.3 m; wrought iron bracket, glowing glass."""
    mb, rng = a.new(33)
    a.block(mb, (0, 0, 0.2), (0.56, 0.56, 0.4), ST[0], taper=0.06)
    a.block(mb, (0, 0, 0.42), (0.4, 0.4, 0.08), ST[2], taper=0.03)
    a.tube(mb, (0, 0, 0.35), (0, 0, 3.1), [(0, .13, .13), (.08, .1, .1), (.4, .075, .075), (1, .065, .065)], 10, "#2E3138")
    a.tube(mb, (0, 0, 1.2), (0, 0, 1.3), [(0, .11, .11), (1, .11, .11)], 10, "#3A3D45")
    a.obox(mb, (0, 0, 2.95), (0.75, 0, 2.95), 0.07, 0.07, "#2E3138", side=(0, 1, 0))
    a.obox(mb, (0, 0, 2.3), (0.7, 0, 2.9), 0.05, 0.05, "#2E3138", side=(0, 1, 0))
    for i in range(6):
        ang = math.pi * 0.5 + i * 0.5
        a.block(mb, (0.3 + 0.1 * math.cos(ang), 0, 2.78 + 0.1 * math.sin(ang)), (0.04, 0.04, 0.04), "#2E3138")
    a.block(mb, (0.75, 0, 2.87), (0.1, 0.1, 0.08), K.IRON)
    a.block(mb, (0.75, 0, 2.55), (0.3, 0.3, 0.42), "glow_amber", taper=0.03)
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.block(mb, (0.75 + sx * 0.16, sy * 0.16, 2.55), (0.045, 0.045, 0.5), "#2E3138")
    a.block(mb, (0.75, 0, 2.3), (0.38, 0.38, 0.06), "#2E3138")
    a.obox(mb, (0.75, 0, 2.86), (0.75, 0, 2.74), 0.46, 0.46, "#2E3138", side=(1, 0, 0), taper=0.1)
    a.obox(mb, (0.75, 0, 2.97), (0.75, 0, 2.86), 0.34, 0.34, "#2E3138", side=(1, 0, 0), taper=0.1)
    a.block(mb, (0.75, 0, 3.02), (0.06, 0.06, 0.1), K.GOLD)
    a.block(mb, (0, -0.075, 1.8), (0.14, 0.03, 0.2), K.BLUE)
    a.block(mb, (0, -0.095, 1.8), (0.06, 0.02, 0.1), K.GOLD)
    c.finish_static(mb, "prop_lantern_post", 512, 12.0, wear=("city", {"moss": 0.1}), pbr="full", emissive=True)


def barrel():
    """prop_barrel: 0.95 m oak barrel with iron hoops, footprint radius 0.46 m (bulged stave body with painted seams, planked lid)."""
    mb, rng = a.new(32)

    def rad(z):
        t = z / 0.95
        return 0.36 + 0.11 * (1 - abs(2 * t - 1) ** 2) ** 0.8

    a.tube(mb, (0, 0, 0), (0, 0, 0.95), [(0, .36, .36), (.15, .42, .42), (.5, .47, .47), (.85, .42, .42), (1, .36, .36)], 12,
           [(0.5, "#8B5A2B"), (1.0, "#7B4A2A")], 2)
    n = 8
    for i in range(n):
        ang = 2 * math.pi * (i + 0.5) / n
        for z0, z1 in ((0.0, 0.32), (0.32, 0.64), (0.64, 0.95)):
            r0, r1 = rad(z0) + 0.005, rad(z1) + 0.005
            a.obox(mb, (r0 * math.cos(ang), r0 * math.sin(ang), z0), (r1 * math.cos(ang), r1 * math.sin(ang), z1), 0.02, 0.03, "#4A2E19",
                   side=(-math.sin(ang), math.cos(ang), 0))
    a.tube(mb, (0, 0, 0.9), (0, 0, 0.96), [(0, .33, .33), (1, .31, .31)], 12, W[3])
    for k in range(3):
        a.block(mb, (-0.16 + k * 0.16, 0, 0.965), (0.15, 0.6, 0.02), W[k % 3 + 1])
    for t in (0.1, 0.32, 0.68, 0.9):
        r = rad(0.95 * t) + 0.03
        a.tube(mb, (0, 0, 0.95 * t - 0.025), (0, 0, 0.95 * t + 0.025), [(0, r, r), (1, r, r)], 12, K.IRON)
    c.finish_static(mb, "prop_barrel", 512, 12.0, wear=("city", {"moss": 0.05}), pbr="full")


def crate():
    """prop_crate: 0.9 m wooden crate, footprint 0.9 x 0.9 m (planked, braced, rope handles)."""
    mb, rng = a.new(31)
    a.block(mb, (0, 0, 0.45), (0.78, 0.78, 0.78), "#4A2E19")
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.block(mb, (sx * 0.4, sy * 0.4, 0.45), (0.12, 0.12, 0.9), W[0])
    for z in (0.06, 0.84):
        for k in range(2):
            a.block(mb, (0, -0.22 + k * 0.44, z), (0.9, 0.42, 0.12), W[k + 1])
    for i in range(4):
        z = 0.2 + i * 0.19
        for sy in (-1, 1):
            a.block(mb, (0, sy * 0.415, z), (0.68, 0.04, 0.17), W[(i + (sy > 0)) % 3 + 0], taper=0.005)
            a.block(mb, (sy * 0.415, 0, z), (0.04, 0.68, 0.17), W[(i + (sy > 0) + 1) % 3], taper=0.005)
    for sy in (-1, 1):
        a.obox(mb, (-0.32, sy * 0.44, 0.16), (0.32, sy * 0.44, 0.74), 0.09, 0.04, W[3], side=(0, 0, 1))
    a.block(mb, (0, -0.455, 0.45), (0.2, 0.03, 0.08), "#C9B27C")
    c.finish_static(mb, "prop_crate", 512, 12.0, wear=("city", {"moss": 0.05}), pbr="full")


def _fpost(mb, rng, x, y, h=1.15, w=.2):
    a.block(mb, (x, y, h / 2), (w, w, h), rng.choice(W), taper=.02, yaw=rng.uniform(-8, 8))
    a.block(mb, (x, y, h + .02), (w * 1.2, w * 1.2, .06), W[3], taper=.03)
    a.block(mb, (x, y, h + .08), (w * 0.7, w * 0.7, .08), W[3], taper=.06)


def fence(kind, seed, name):
    """Fences: post (single 1.2 m post on a stone foot), wood (4 m, posts at x = -1.9, 0, 1.9, two plank rails), rope (posts at
    x = +-1.9, two sagging ropes)."""
    mb, rng = a.new(seed)
    if kind == "post":
        _fpost(mb, rng, 0, 0, 1.2, .24)
        a.block(mb, (0, 0, .05), (.4, .4, .12), ST[1])
        for i in range(5):
            ang = 2 * math.pi * i / 5
            a.block(mb, (0.22 * math.cos(ang), 0.22 * math.sin(ang), 0.1), (0.14, 0.12, 0.14), rng.choice(ST), taper=0.03, yaw=math.degrees(ang))
        a.block(mb, (0, -0.125, 0.8), (0.1, 0.03, 0.1), K.IRON)
        K.moss_tufts(mb, rng, -0.2, 0.2, 0.0, 0.0, 3, scale=0.6)
    elif kind == "wood":
        for x in (-1.9, 0, 1.9):
            _fpost(mb, rng, x, 0)
        for z0 in (.4, .8):
            for i in range(4):
                xc = -2 + i + .5
                a.block(mb, (xc, -0.1 + rng.uniform(-.01, .01), z0 + rng.uniform(-.02, .02)), (0.96, .07, .16), rng.choice(W))
                for xn in (xc - 0.4, xc + 0.4):
                    a.block(mb, (xn, -0.14, z0), (0.03, 0.02, 0.03), K.IRON)
        a.obox(mb, (-1.85, 0.08, 0.15), (-0.05, 0.08, 0.95), 0.08, 0.06, W[3], side=(0, 1, 0))
        a.obox(mb, (0.05, 0.08, 0.95), (1.85, 0.08, 0.15), 0.08, 0.06, W[3], side=(0, 1, 0))
        K.moss_tufts(mb, rng, -1.9, 1.9, 0.0, 0.0, 4, scale=0.7)
    elif kind == "rope":
        for x in (-1.9, 1.9):
            a.block(mb, (x, 0, .6), (.2, .2, 1.2), rng.choice(W), taper=.02)
            mb.ellipsoid((x, 0, 1.3), (.14, .14, .14), 8, 5, a.B, "#7A4E26")
            a.tube(mb, (x, 0, 1.17), (x, 0, 1.21), [(0, .13, .13), (1, .13, .13)], 8, K.IRON)
            a.block(mb, (x, 0, 0.05), (0.34, 0.34, 0.1), ST[1], taper=0.04)
        for z0 in (1.0, .62):
            pts = [(-1.9 + 3.8 * k / 8, 0, z0 - .16 * math.sin(math.pi * k / 8)) for k in range(9)]
            for q, (p0, p1) in enumerate(zip(pts, pts[1:])):
                mb.tube(p0, p1, [(0, .035, .035), (1, .035, .035)], 5, a.B, "#C9B27C" if q % 2 else "#B79A62")
            a.block(mb, (0, 0, z0 - 0.16 - 0.1), (0.06, 0.02, 0.2), K.BLUE)
    c.finish_static(mb, name, 512, 8.0, wear=("wild", {"dirt": .2, "moss": .1}), pbr="full")
