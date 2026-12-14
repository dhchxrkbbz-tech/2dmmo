"""Tree-city and outpost building kit (timber, shingle, rope, blue #2F5D8A and gold) for the concept renders.
All coordinates are world metres; every piece is built into an MB (mesh builder) by material."""
import math
import random

from mathutils import Matrix, Vector

from cl_core import MB, point

LIGHTS = []   # (pos, color, watts, radius)


def add_light(p, color="#ff9a45", watts=120, radius=0.25):
    LIGHTS.append((Vector(p), color, watts, radius))


def emit_lights(limit=40, shadow_first=0, center=None):
    pts = LIGHTS
    if center is not None:
        pts = sorted(LIGHTS, key=lambda L: (L[0] - Vector(center)).length)
    for i, (p, c, w, r) in enumerate(pts[:limit]):
        point(p, c, w, r, shadow=(i < shadow_first))
    LIGHTS.clear()


def basis(a, b):
    x = (Vector(b) - Vector(a))
    x.normalize()
    y = Vector((0, 0, 1)).cross(x)
    if y.length < 1e-4:
        y = Vector((0, 1, 0))
    y.normalize()
    z = x.cross(y)
    return Matrix((x, y, z)).transposed()


def seg(mb, mat, a, b, w=0.12, h=0.12, jit=0.1, tint=None):
    a, b = Vector(a), Vector(b)
    mb.box(mat, (a + b) / 2, ((b - a).length, w, h), basis=basis(a, b), jit=jit, tint=tint)


def rope(mb, pts, r=0.035, mat="rope"):
    if len(pts) > 1:
        mb.tube(mat, pts, r, sides=5)


def post(mb, p, h, w=0.14, mat="beam", jit=0.15):
    mb.box(mat, (p[0], p[1], p[2] + h / 2), (w, w, h), jit=jit)


def lantern(mb, p, warm=True, light=True, size=1.0, watts=90):
    """Hanging cage lantern centred at p (glowing core, iron caps, gold finial)."""
    x, y, z = p
    s = size
    mb.box("glow_amber", (x, y, z), (0.2 * s, 0.2 * s, 0.3 * s))
    mb.box("iron", (x, y, z + 0.18 * s), (0.28 * s, 0.28 * s, 0.05 * s))
    mb.box("iron", (x, y, z - 0.17 * s), (0.26 * s, 0.26 * s, 0.05 * s))
    for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        mb.box("iron", (x + dx * 0.1 * s, y + dy * 0.1 * s, z), (0.025 * s, 0.025 * s, 0.31 * s))
    mb.box("gold", (x, y, z + 0.23 * s), (0.07 * s, 0.07 * s, 0.07 * s))
    if light:
        add_light((x, y, z), "#ff9a45", watts * s, 0.15)


def banner(mb, p, yaw, w=0.9, h=2.4, rng=None):
    """Blue banner with gold trim and a gold leaf emblem, hanging from a bar at p (top centre)."""
    m = Matrix.Rotation(yaw, 3, "Z")
    x, y, z = p
    mb.box("beam", (x, y, z), (w + 0.3, 0.08, 0.08), basis=m)
    mb.box("cloth_blue", (x, y, z - h / 2), (w, 0.03, h), basis=m, jit=0.1)
    mb.box("gold", (x, y, z - 0.08), (w, 0.04, 0.1), basis=m)
    mb.box("gold", (x, y, z - h + 0.05), (w, 0.04, 0.1), basis=m)
    e = m @ Vector((0, -0.03, 0))
    mb.box("gold", (x + e.x, y + e.y, z - h * 0.45), (0.16, 0.03, 0.42), basis=m @ Matrix.Rotation(0.0, 3, "Y"))
    mb.box("gold", (x + e.x, y + e.y, z - h * 0.45), (0.3, 0.03, 0.12), basis=m @ Matrix.Rotation(0.5, 3, "Y"))


def rail_run(mb, a, b, h=1.1, step=1.8, ropes=True, timber=False):
    """Post-and-rope (or timber) railing from a to b along the deck edge."""
    a, b = Vector(a), Vector(b)
    L = (b - a).length
    n = max(1, int(L / step))
    ps = [a.lerp(b, i / n) for i in range(n + 1)]
    for p in ps:
        post(mb, p, h + 0.1, 0.13)
    top = [p + Vector((0, 0, h)) for p in ps]
    mid = [p + Vector((0, 0, h * 0.5)) for p in ps]
    if timber:
        seg(mb, "beam", top[0], top[-1], 0.1, 0.1)
        seg(mb, "beam", mid[0], mid[-1], 0.08, 0.08)
    else:
        for i in range(n):
            sag = Vector((0, 0, -0.06))
            for line in (top, mid):
                m = (line[i] + line[i + 1]) / 2 + sag
                rope(mb, [line[i], m, line[i + 1]], 0.03)


def planks_along(mb, pts, width, thick=0.14, pw=0.52, mat="plank", rng=None, gap=0.04):
    """Planks across a ribbon defined by centreline pts (3D)."""
    rng = rng or random
    for i in range(len(pts) - 1):
        a, b = Vector(pts[i]), Vector(pts[i + 1])
        d = b - a
        L = d.length
        n = max(1, int(L / pw))
        bs = basis(a, b)
        for k in range(n):
            c = a + d * ((k + 0.5) / n)
            mb.box(mat, c, (L / n - gap, width, thick), basis=bs, jit=0.28, faces=("+z", "-z", "+y", "-y", "+x", "-x"))
    for s in (-1, 1):
        for i in range(len(pts) - 1):
            a, b = Vector(pts[i]), Vector(pts[i + 1])
            bs = basis(a, b)
            off = bs @ Vector((0, s * (width / 2 - 0.1), -thick))
            seg(mb, "beam", a + off, b + off, 0.2, 0.22)


def bridge(mb, p0, p1, width=2.4, sag=1.2, tower_h=3.4, mid_h=1.15, rng=None):
    """Suspension bridge: sagging plank deck, two main ropes over end posts, vertical hangers."""
    rng = rng or random
    p0, p1 = Vector(p0), Vector(p1)
    L = (p1 - p0).length
    n = max(8, int(L / 1.2))

    def deck(t):
        return p0.lerp(p1, t) - Vector((0, 0, sag * 4 * t * (1 - t)))
    pts = [deck(i / n) for i in range(n + 1)]
    planks_along(mb, pts, width, rng=rng)
    d = (p1 - p0)
    d.z = 0
    d.normalize()
    side = Vector((-d.y, d.x, 0))
    for s in (-1, 1):
        off = side * (s * (width / 2 + 0.05))
        for t in (0.0, 1.0):
            post(mb, deck(t) + off, tower_h, 0.28, jit=0.1)
        cable = []
        for i in range(n + 1):
            t = i / n
            hh = tower_h - (tower_h - mid_h) * 4 * t * (1 - t) * 0.0 - (tower_h - mid_h - sag * 0.1) * 4 * t * (1 - t)
            cable.append(deck(t) + off + Vector((0, 0, max(hh, mid_h))))
        rope(mb, cable, 0.06)
        low = [deck(i / n) + off + Vector((0, 0, 0.55)) for i in range(n + 1)]
        rope(mb, low, 0.03)
        for i in range(0, n + 1, 2):
            t = i / n
            rope(mb, [deck(t) + off, cable[i]], 0.025)
            if i % 6 == 0 and 0 < i < n:
                mb.box("beam", deck(t) + off + Vector((0, 0, 0.15)), (0.14, 0.14, 0.4))
    for t in (0.0, 1.0):
        for s in (-1, 1):
            e = deck(t) + side * (s * (width / 2 + 0.05)) + Vector((0, 0, tower_h))
            mb.box("gold", e, (0.2, 0.2, 0.12))
    return deck


def arc_pts(c, r, a0, a1, z, step=1.0):
    n = max(2, int(abs(a1 - a0) * r / step))
    return [Vector((c.x + math.cos(a0 + (a1 - a0) * i / n) * r, c.y + math.sin(a0 + (a1 - a0) * i / n) * r, z))
            for i in range(n + 1)]


def arc_deck(mb, c, r_in, r_out, a0, a1, z, thick=0.2, rng=None, rail_out=True, rail_in=False, lights=True):
    """Planked ring-sector deck around the trunk axis c. Planks run radially."""
    rng = rng or random
    rm = (r_in + r_out) / 2
    n = max(3, int((a1 - a0) * rm / 0.56))
    for k in range(n):
        a = a0 + (a1 - a0) * (k + 0.5) / n
        dirv = Vector((math.cos(a), math.sin(a), 0))
        bs = Matrix((dirv, Vector((-dirv.y, dirv.x, 0)), Vector((0, 0, 1)))).transposed()
        pw = (a1 - a0) / n * rm - 0.04
        ctr = Vector((c.x, c.y, z)) + dirv * rm
        mb.box("plank", ctr, (r_out - r_in, pw, thick), basis=bs, jit=0.3)
    for r in (r_in + 0.12, r_out - 0.12):
        pp = arc_pts(c, r, a0, a1, z - thick, 1.1)
        for i in range(len(pp) - 1):
            seg(mb, "beam", pp[i], pp[i + 1], 0.24, 0.26)
    if rail_out:
        pp = arc_pts(c, r_out - 0.15, a0, a1, z + thick / 2, 1.8)
        for i in range(len(pp) - 1):
            rail_run(mb, pp[i], pp[i + 1], step=1.9)
    if rail_in:
        pp = arc_pts(c, r_in + 0.15, a0, a1, z + thick / 2, 1.8)
        for i in range(len(pp) - 1):
            rail_run(mb, pp[i], pp[i + 1], step=1.9)
    return n


def braces(mb, c, r_in, r_out, a0, a1, z, trunk_r_fn, drop=7.0, every=3.2):
    """Diagonal timber braces from the deck underside back to the trunk, plus rope stays upward."""
    n = max(2, int((a1 - a0) * r_out / every))
    for k in range(n + 1):
        a = a0 + (a1 - a0) * k / n
        dv = Vector((math.cos(a), math.sin(a), 0))
        p_out = Vector((c.x, c.y, z - 0.4)) + dv * (r_out - 0.6)
        zt = z - drop
        p_in = Vector((c.x, c.y, zt)) + dv * (trunk_r_fn(zt) * 0.95)
        seg(mb, "beam", p_in, p_out, 0.34, 0.34)
        p_mid = Vector((c.x, c.y, z - 0.4)) + dv * (r_in + 0.5)
        seg(mb, "beam", p_mid, Vector((c.x, c.y, z - 0.4)) + dv * (r_in - 3.2), 0.3, 0.3)


def stays(mb, c, r_out, a0, a1, z, up=16.0, trunk_r_fn=None, every=7.0):
    n = max(1, int((a1 - a0) * r_out / every))
    for k in range(n + 1):
        a = a0 + (a1 - a0) * k / n
        dv = Vector((math.cos(a), math.sin(a), 0))
        top = Vector((c.x, c.y, z + up)) + dv * (trunk_r_fn(z + up) * 0.98)
        bot = Vector((c.x, c.y, z + 1.1)) + dv * (r_out - 0.15)
        m = (top + bot) / 2 - Vector((0, 0, 0.5))
        rope(mb, [bot, m, top], 0.045)


# ------------------------------------------------------------------ houses
def roof_gable(mb, c, w, d, yaw, z0, rise, over=0.7, curl=0.35, mat="shingle", strips=5, ridge_gold=True):
    """Gable roof, ridge along local x. Concave slopes with upturned eaves (leaf-like)."""
    m = Matrix.Rotation(yaw, 3, "Z")
    c = Vector(c)
    hw = w / 2 + over
    hd = d / 2 + over

    def P(x, y, z):
        return c + m @ Vector((x, y, z0 + z))

    def prof(t):
        return rise * (1 - t) + curl * t ** 3
    for side in (-1, 1):
        for i in range(strips):
            t0, t1 = i / strips, (i + 1) / strips
            y0, y1 = side * hd * t0, side * hd * t1
            mb.quad(mat, [P(-hw, y0, prof(t0)), P(hw, y0, prof(t0)), P(hw, y1, prof(t1)), P(-hw, y1, prof(t1))] if side > 0
                    else [P(hw, y0, prof(t0)), P(-hw, y0, prof(t0)), P(-hw, y1, prof(t1)), P(hw, y1, prof(t1))],
                    jit=0.12, uv_scale=1.0)
    for side in (-1, 1):
        mb.box("beam", P(0, side * (hd - 0.02), prof(1.0) * 0.5 + 0.05), (w + 2 * over, 0.18, 0.2), basis=m)
    if ridge_gold:
        mb.box("gold", P(0, 0, rise + 0.02), (w + 2 * over + 0.2, 0.3, 0.14), basis=m)
        for s in (-1, 1):
            mb.box("gold", P(s * (hw + 0.1), 0, rise + 0.3), (0.12, 0.1, 0.8), basis=m @ Matrix.Rotation(s * 0.35, 3, "Y"))
    for s in (-1, 1):
        g = [P(s * w / 2, -d / 2 - over * 0.0, 0), P(s * w / 2, d / 2, 0), P(s * w / 2, 0, rise * 0.95)]
        mb.quad("plank", g if s > 0 else g[::-1], jit=0.15)


def house(mb, c, yaw, w=6.0, d=5.0, h=3.4, floors=1, rng=None, door_side=-1, lit=True, roof_mat="shingle"):
    """Timber-frame house on a deck at c (base centre). Front faces local -y."""
    rng = rng or random
    m = Matrix.Rotation(yaw, 3, "Z")
    c = Vector(c)

    def W(x, y, z):
        return c + m @ Vector((x, y, z))
    z = 0.0
    for fl in range(floors):
        jet = 0.0 if fl == 0 else 0.45
        ww, dd = w + jet * 2, d + jet * 2
        hh = h if fl == 0 else h * 0.85
        mb.box("plaster", W(0, 0, z + hh / 2), (ww - 0.2, dd - 0.2, hh), basis=m, jit=0.08)
        for sx in (-1, 1):
            for sy in (-1, 1):
                mb.box("beam", W(sx * ww / 2, sy * dd / 2, z + hh / 2), (0.3, 0.3, hh + 0.05), basis=m)
        for zz in (z + 0.1, z + hh - 0.1):
            mb.box("beam", W(0, -dd / 2, zz), (ww, 0.22, 0.22), basis=m)
            mb.box("beam", W(0, dd / 2, zz), (ww, 0.22, 0.22), basis=m)
            mb.box("beam", W(-ww / 2, 0, zz), (0.22, dd, 0.22), basis=m)
            mb.box("beam", W(ww / 2, 0, zz), (0.22, dd, 0.22), basis=m)
        nst = max(1, int(ww / 1.8))
        for i in range(1, nst):
            x = -ww / 2 + ww * i / nst
            mb.box("beam", W(x, -dd / 2, z + hh / 2), (0.14, 0.2, hh), basis=m)
        mb.box("beam", W(0, -dd / 2 - 0.02, z + hh * 0.5), (ww, 0.18, 0.14), basis=m)
        for i in range(nst):
            x = -ww / 2 + ww * (i + 0.5) / nst
            if fl == 0 and abs(x - door_side * ww * 0.18) < 0.9:
                mb.box("cloth_blue", W(x, -dd / 2 - 0.1, z + 1.05), (1.0, 0.1, 2.1), basis=m)
                mb.box("gold", W(x + 0.3, -dd / 2 - 0.18, z + 1.0), (0.08, 0.06, 0.08), basis=m)
                lantern(mb, W(x + 0.9, -dd / 2 - 0.55, z + 2.35), light=lit, size=0.9)
            else:
                gl = "glow_window" if (lit and rng.random() < 0.8) else "plank_dark"
                mb.box(gl, W(x, -dd / 2 - 0.08, z + hh * 0.58), (0.7, 0.06, 0.8), basis=m)
                mb.box("cloth_blue", W(x - 0.5, -dd / 2 - 0.12, z + hh * 0.58), (0.25, 0.06, 0.82), basis=m)
                mb.box("cloth_blue", W(x + 0.5, -dd / 2 - 0.12, z + hh * 0.58), (0.25, 0.06, 0.82), basis=m)
                mb.box("beam", W(x, -dd / 2 - 0.12, z + hh * 0.58 - 0.5), (1.0, 0.18, 0.1), basis=m)
        if fl > 0:
            mb.box("beam", W(0, 0, z - 0.1), (ww + 0.1, dd + 0.1, 0.25), basis=m)
        z += hh
    roof_gable(mb, c, w + (0.9 if floors > 1 else 0), d + (0.9 if floors > 1 else 0), yaw, z, (d / 2 + 0.7) * 0.95,
               mat=roof_mat)
    return z


def round_house(mb, c, r, h=3.4, rng=None, lit=True):
    rng = rng or random
    c = Vector(c)
    n = 12
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        p = [Vector((c.x + math.cos(a) * r, c.y + math.sin(a) * r, c.z + zz)) for a, zz in ((a0, 0), (a1, 0), (a1, h), (a0, h))]
        mb.quad("plaster", p, jit=0.1)
        am = (a0 + a1) / 2
        mb.box("beam", (c.x + math.cos(a0) * r, c.y + math.sin(a0) * r, c.z + h / 2), (0.25, 0.25, h), yaw=a0)
        if i % 3 == 1:
            mb.box("glow_window" if lit else "plank_dark", (c.x + math.cos(am) * (r + 0.05), c.y + math.sin(am) * (r + 0.05), c.z + h * 0.58),
                   (0.7, 0.06, 0.8), yaw=am + math.pi / 2)
        if i == 0:
            mb.box("cloth_blue", (c.x + math.cos(am) * (r + 0.05), c.y + math.sin(am) * (r + 0.05), c.z + 1.2), (1.4, 0.1, 2.4),
                   yaw=am + math.pi / 2)
            lantern(mb, (c.x + math.cos(am) * (r + 0.6), c.y + math.sin(am) * (r + 0.6), c.z + 2.4), light=lit, size=0.9)
    for z in (0.1, h - 0.1):
        pp = [Vector((c.x + math.cos(2 * math.pi * i / n) * r, c.y + math.sin(2 * math.pi * i / n) * r, c.z + z)) for i in range(n + 1)]
        for i in range(n):
            seg(mb, "beam", pp[i], pp[i + 1], 0.2, 0.2)
    rr = r + 0.8
    rows = 6
    rise = r * 1.3
    for k in range(rows):
        t0, t1 = k / rows, (k + 1) / rows
        r0 = rr * (1 - t0) ** 1.1 + 0.001
        r1 = rr * (1 - t1) ** 1.1 + 0.001
        za = h + (rise * (1 - (1 - t0) ** 1.6)) + 0.35 * (1 - t0) ** 3
        zb = h + (rise * (1 - (1 - t1) ** 1.6)) + 0.35 * (1 - t1) ** 3
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            mb.quad("shingle", [Vector((c.x + math.cos(a0) * r0, c.y + math.sin(a0) * r0, c.z + za)),
                                Vector((c.x + math.cos(a1) * r0, c.y + math.sin(a1) * r0, c.z + za)),
                                Vector((c.x + math.cos(a1) * r1, c.y + math.sin(a1) * r1, c.z + zb)),
                                Vector((c.x + math.cos(a0) * r1, c.y + math.sin(a0) * r1, c.z + zb))], jit=0.12)
    mb.box("gold", (c.x, c.y, c.z + h + rise + 0.25), (0.14, 0.14, 0.9))
    mb.blob("gold", (c.x, c.y, c.z + h + rise + 0.8), 0.22, sub=1, squash=1.8, amp=0.0)


# ------------------------------------------------------------------ spiral ramp
def spiral_ramp(mb, c_fn, R_fn, z0, z1, slope=1 / 6, width=3.4, a0=0.0, rng=None, rail=True, post_every=3.0,
                brace_to=None, direction=1):
    """Constant-slope ramp winding around the trunk. c_fn(z)->Vector centre, R_fn(z)->inner radius."""
    rng = rng or random
    sl = math.atan(slope)
    ds = 0.9
    a, z = a0, z0
    pts = []
    n = 0
    while z < z1:
        c = c_fn(z)
        R = R_fn(z) + width / 2
        pts.append((Vector((c.x + math.cos(a) * R, c.y + math.sin(a) * R, z)), a, R, c))
        a += direction * ds * math.cos(sl) / R
        z += ds * math.sin(sl)
        n += 1
    for i in range(len(pts) - 1):
        p, a_, R, c = pts[i]
        q = pts[i + 1][0]
        d = q - p
        bs = basis(p, q)
        radial = Vector((math.cos(a_), math.sin(a_), 0))
        t = (q - p).normalized()
        mb.box("plank", p + d / 2, (d.length + 0.02, width, 0.16), basis=bs, jit=0.28)
        if i % 2 == 0:
            mb.box("beam", p + d / 2 - Vector((0, 0, 0.2)), (0.28, width + 0.3, 0.26), basis=bs)
        for s in (-1, 1):
            off = (Vector((0, 0, 1)).cross(t)).normalized() * (s * (width / 2 - 0.1))
            mb.box("beam", p + d / 2 + off - Vector((0, 0, 0.13)), (d.length + 0.02, 0.24, 0.24), basis=bs)
        if brace_to and i % int(post_every / ds * 2) == 0:
            rd = radial
            inner = c + rd * (brace_to(p.z) * 0.95)
            seg(mb, "beam", inner - Vector((0, 0, 1.8)), p - Vector((0, 0, 0.3)) - rd * (width / 2 - 0.2), 0.3, 0.3)
    if rail:
        for s in (-1, 1):
            line = []
            for p, a_, R, c in pts:
                Rr = R + s * (width / 2 - 0.1)
                line.append(Vector((c.x + math.cos(a_) * Rr, c.y + math.sin(a_) * Rr, p.z)))
            for i in range(0, len(line), int(post_every / ds)):
                post(mb, line[i], 1.2, 0.13)
            top = [l + Vector((0, 0, 1.1)) for l in line]
            mid = [l + Vector((0, 0, 0.55)) for l in line]
            rope(mb, top, 0.04)
            rope(mb, mid, 0.03)
            if s > 0:
                for i in range(6, len(line), int(24 / ds)):
                    lantern(mb, line[i] + Vector((0, 0, 2.3)), light=True, size=0.9, watts=70)
                    post(mb, line[i], 2.1, 0.14)
    return pts


# ------------------------------------------------------------------ outpost / camp bits
def torch_post(mb, p, h=2.2, light=True, watts=160):
    post(mb, p, h, 0.12)
    mb.blob("glow_amber", (p[0], p[1], p[2] + h + 0.18), 0.17, sub=2, squash=1.4, amp=0.1)
    mb.box("iron", (p[0], p[1], p[2] + h - 0.1), (0.2, 0.2, 0.1))
    if light:
        add_light((p[0], p[1], p[2] + h + 0.3), "#ff8a35", watts, 0.2)


def palisade(mb, pts, rng, h=3.6, gate=None, closed=True):
    """Log palisade along polyline pts (list of Vector, ground supplied by caller in z)."""
    for i in range(len(pts) - (0 if closed else 1)):
        a, b = Vector(pts[i]), Vector(pts[(i + 1) % len(pts)])
        L = (b - a).length
        n = max(1, int(L / 0.45))
        for k in range(n):
            p = a.lerp(b, (k + 0.5) / n)
            if gate and (p - gate[0]).length < gate[1]:
                continue
            hh = h * rng.uniform(0.85, 1.15)
            mb.tube("bark_iso", [Vector((p.x, p.y, p.z - 0.4)), Vector((p.x, p.y, p.z + hh - 0.5)), Vector((p.x, p.y, p.z + hh))],
                    [0.22, 0.2, 0.02], sides=7, cap0=False)
        for zz in (0.9, 2.3):
            seg(mb, "beam", a + Vector((0, 0, zz)), b + Vector((0, 0, zz)), 0.12, 0.16)


def signpost(mb, p, yaw, texts=3, rng=None):
    rng = rng or random
    post(mb, p, 3.0, 0.2)
    for i in range(texts):
        a = yaw + rng.uniform(-0.6, 0.6)
        z = p[2] + 2.6 - i * 0.55
        c = Vector((p[0] + math.cos(a) * 0.7, p[1] + math.sin(a) * 0.7, z))
        mb.box("plank", c, (1.5, 0.08, 0.36), yaw=a, jit=0.2)
        tip = c + Vector((math.cos(a) * 0.85, math.sin(a) * 0.85, 0))
        mb.box("plank", tip, (0.35, 0.08, 0.3), yaw=a + 0.78, jit=0.2)
        mb.box("gold", c, (0.9, 0.09, 0.07), yaw=a)
    mb.box("cloth_blue", (p[0], p[1], p[2] + 3.15), (0.3, 0.3, 0.2))


def crate(mb, p, s=0.8, yaw=0.0):
    mb.box("plank_dark", (p[0], p[1], p[2] + s / 2), (s, s, s), yaw=yaw, jit=0.3)
    mb.box("beam", (p[0], p[1], p[2] + s / 2), (s + 0.04, s * 0.15, s + 0.04), yaw=yaw)


def barrel(mb, p, r=0.4, h=0.95):
    mb.tube("plank_dark", [Vector((p[0], p[1], p[2])), Vector((p[0], p[1], p[2] + h / 2)), Vector((p[0], p[1], p[2] + h))],
            [r * 0.85, r, r * 0.85], sides=10)
    for z in (0.2, 0.75):
        mb.tube("iron", [Vector((p[0], p[1], p[2] + h * z)), Vector((p[0], p[1], p[2] + h * z + 0.05))], r * 1.02, sides=10)


def tent(mb, c, yaw, w=3.0, d=3.4, h=2.2, mat="cloth_red"):
    m = Matrix.Rotation(yaw, 3, "Z")
    c = Vector(c)

    def P(x, y, z):
        return c + m @ Vector((x, y, z))
    for s in (-1, 1):
        mb.quad(mat, [P(s * w / 2, -d / 2, 0), P(s * w / 2, d / 2, 0), P(0, d / 2, h), P(0, -d / 2, h)] if s > 0
                else [P(s * w / 2, d / 2, 0), P(s * w / 2, -d / 2, 0), P(0, -d / 2, h), P(0, d / 2, h)], jit=0.1)
    for s in (-1, 1):
        mb.quad(mat, [P(-w / 2, s * d / 2, 0), P(w / 2, s * d / 2, 0), P(0, s * d / 2, h)] if s < 0
                else [P(w / 2, s * d / 2, 0), P(-w / 2, s * d / 2, 0), P(0, s * d / 2, h)], jit=0.05)
    mb.box("beam", P(0, 0, h), (0.12, d + 0.4, 0.12), basis=m)
    mb.box("gold", P(0, -d / 2 - 0.2, h - 0.1), (0.3, 0.1, 0.3), basis=m)


def hut(mb, c, yaw, w=4.5, d=4.0, h=2.6, rng=None, lit=True):
    return house(mb, c, yaw, w, d, h, 1, rng, lit=lit)


def lamp_post(mb, p, h=3.2, light=True, watts=110):
    post(mb, p, h, 0.16)
    seg(mb, "beam", (p[0], p[1], p[2] + h - 0.2), (p[0] + 0.7, p[1], p[2] + h), 0.1, 0.1)
    lantern(mb, (p[0] + 0.7, p[1], p[2] + h - 0.35), light=light, size=1.0, watts=watts)


# ------------------------------------------------------------------ enterable-scale houses, great hall, plaza
def door_frame(mb, W, z, wdt=1.4, hgt=2.4, openness=0.0, lit=True, yaw_basis=None, dd=0.0, rng=None):
    """Doorway 1.4 x 2.4 m on the front face (local y=-dd/2). openness 0..1: swung-open leaf and a lit room behind."""
    m = yaw_basis
    y = -dd / 2
    for sx in (-1, 1):
        mb.box("beam", W(sx * (wdt / 2 + 0.12), y - 0.1, z + hgt / 2), (0.24, 0.3, hgt + 0.1), basis=m)
    mb.box("beam", W(0, y - 0.1, z + hgt + 0.1), (wdt + 0.7, 0.32, 0.26), basis=m)
    mb.box("gold", W(0, y - 0.28, z + hgt + 0.32), (0.5, 0.06, 0.18), basis=m)
    mb.box("plank", W(0, y - 0.45, z + 0.05), (wdt + 0.5, 0.7, 0.14), basis=m, jit=0.2)
    if openness > 0:
        mb.box("glow_window" if lit else "plank_dark", W(0, y + 0.02, z + hgt / 2), (wdt, 0.12, hgt), basis=m)
        mb.box("plank_dark", W(0, y + 0.1, z + 0.08), (wdt, 0.1, 0.1), basis=m)
        mb.box("glow_warm", W(0, y + 0.2, z + 0.1), (wdt * 0.9, 0.04, 0.05), basis=m)
        ang = math.radians(100 * openness)
        hinge = W(-wdt / 2, y - 0.1, z + hgt / 2)
        lm = m @ Matrix.Rotation(-ang, 3, "Z")
        mb.box("cloth_blue", hinge + lm @ Vector((wdt / 2 * 0.95, 0.0, 0)), (wdt * 0.9, 0.09, hgt - 0.1), basis=lm, jit=0.1)
        if lit:
            add_light(W(0, y - 0.6, z + 1.4), "#ff9a45", 70, 0.3)
    else:
        mb.box("cloth_blue", W(0, y - 0.06, z + hgt / 2), (wdt, 0.1, hgt), basis=m, jit=0.1)
        mb.box("gold", W(wdt * 0.3, y - 0.14, z + 1.1), (0.08, 0.06, 0.08), basis=m)


def house2(mb, c, yaw, w=8.0, d=6.6, h=3.3, floors=1, rng=None, open_door=0.0, lit=True, roof_mat="shingle", door_x=None):
    """Enterable-scale timber house: inner room >= (w-0.6) x (d-0.6), door 1.4 x 2.4, ceiling 3 m."""
    rng = rng or random
    m = Matrix.Rotation(yaw, 3, "Z")
    c = Vector(c)

    def W(x, y, z):
        return c + m @ Vector((x, y, z))
    z = 0.0
    dx = door_x if door_x is not None else (-w * 0.2 if rng.random() < 0.5 else w * 0.2)
    for fl in range(floors):
        jet = 0.0 if fl == 0 else 0.5
        ww, dd = w + jet * 2, d + jet * 2
        hh = h if fl == 0 else h * 0.9
        mb.box("plaster", W(0, 0, z + hh / 2), (ww - 0.2, dd - 0.2, hh), basis=m, jit=0.08)
        for sx in (-1, 1):
            for sy in (-1, 1):
                mb.box("beam", W(sx * ww / 2, sy * dd / 2, z + hh / 2), (0.34, 0.34, hh + 0.05), basis=m)
        for zz in (z + 0.1, z + hh - 0.1):
            for sy in (-1, 1):
                mb.box("beam", W(0, sy * dd / 2, zz), (ww, 0.24, 0.24), basis=m)
            for sx in (-1, 1):
                mb.box("beam", W(sx * ww / 2, 0, zz), (0.24, dd, 0.24), basis=m)
        nst = max(2, int(ww / 2.0))
        for i in range(1, nst):
            x = -ww / 2 + ww * i / nst
            mb.box("beam", W(x, -dd / 2, z + hh / 2), (0.16, 0.22, hh), basis=m)
            mb.box("beam", W(x, dd / 2, z + hh / 2), (0.16, 0.22, hh), basis=m)
        mb.box("beam", W(0, -dd / 2 - 0.02, z + hh * 0.5), (ww, 0.2, 0.15), basis=m)
        for i in range(nst):
            x = -ww / 2 + ww * (i + 0.5) / nst
            if fl == 0 and abs(x - dx) < 1.3:
                continue
            gl = "glow_window" if (lit and rng.random() < 0.8) else "plank_dark"
            mb.box(gl, W(x, -dd / 2 - 0.08, z + hh * 0.58), (0.8, 0.06, 0.95), basis=m)
            for s in (-1, 1):
                mb.box("cloth_blue", W(x + s * 0.58, -dd / 2 - 0.12, z + hh * 0.58), (0.3, 0.06, 0.97), basis=m)
            mb.box("beam", W(x, -dd / 2 - 0.12, z + hh * 0.58 - 0.55), (1.1, 0.2, 0.1), basis=m)
            for sx in (-1, 1):
                mb.box("glow_window" if lit else "plank_dark", W(sx * (ww / 2 + 0.02), 0, z + hh * 0.58), (0.06, 0.8, 0.95), basis=m)
        if fl == 0:
            door_frame(mb, lambda x, y, zz: W(dx + x, y + 0, zz), 0.0, 1.4, 2.4, open_door, lit, m, dd, rng)
            lantern(mb, W(dx + 1.35, -dd / 2 - 0.6, 2.55), light=lit, size=0.9)
        if fl > 0:
            mb.box("beam", W(0, 0, z - 0.12), (ww + 0.1, dd + 0.1, 0.28), basis=m)
        z += hh
    roof_gable(mb, c, w + (1.0 if floors > 1 else 0), d + (1.0 if floors > 1 else 0), yaw, z, (d / 2 + 0.7) * 0.9, mat=roof_mat)
    return z


def great_hall(mb, c, yaw, L=22.0, Wd=11.0, wall_h=5.5, lit=True, rng=None):
    """Great hall: local +x long axis, open gate at +x. Returns ridge height above deck."""
    rng = rng or random
    m = Matrix.Rotation(yaw, 3, "Z")
    c = Vector(c)

    def W(x, y, z):
        return c + m @ Vector((x, y, z))
    hl, hw = L / 2, Wd / 2
    gate_w, gate_h = 5.4, 5.0
    nb = 8
    for sy in (-1, 1):
        mb.box("plaster", W(0, sy * (hw - 0.2), wall_h / 2), (L - 0.4, 0.4, wall_h), basis=m, jit=0.06)
        for i in range(nb + 1):
            x = -hl + L * i / nb
            mb.box("beam", W(x, sy * hw, wall_h / 2), (0.5, 0.5, wall_h + 0.1), basis=m)
        for i in range(nb):
            x = -hl + L * (i + 0.5) / nb
            mb.box("glow_window" if lit else "plank_dark", W(x, sy * (hw + 0.02), wall_h * 0.55), (1.3, 0.08, 2.5), basis=m)
            for s in (-1, 1):
                mb.box("cloth_blue", W(x + s * 0.85, sy * (hw + 0.1), wall_h * 0.55), (0.4, 0.08, 2.55), basis=m)
            mb.box("beam", W(x, sy * (hw + 0.1), wall_h * 0.55 - 1.4), (1.8, 0.25, 0.14), basis=m)
            mb.box("glow_window" if lit else "plank_dark", W(x, sy * (hw - 0.43), wall_h * 0.55), (1.3, 0.06, 2.5), basis=m)
        for zz in (0.12, wall_h * 0.28, wall_h - 0.15):
            mb.box("beam", W(0, sy * hw, zz), (L + 0.2, 0.4, 0.26), basis=m)
    mb.box("plaster", W(-hl + 0.2, 0, wall_h / 2), (0.4, Wd - 0.4, wall_h), basis=m, jit=0.06)
    mb.box("beam", W(-hl, 0, wall_h - 0.15), (0.4, Wd, 0.26), basis=m)
    side = (Wd - gate_w) / 2
    for sy in (-1, 1):
        mb.box("plaster", W(hl - 0.2, sy * (gate_w / 2 + side / 2), wall_h / 2), (0.4, side, wall_h), basis=m, jit=0.06)
        mb.box("beam", W(hl, sy * (gate_w / 2 + 0.3), gate_h / 2), (0.6, 0.6, gate_h + 0.2), basis=m)
        mb.box("gold", W(hl + 0.02, sy * (gate_w / 2 + 0.3), 1.2), (0.64, 0.64, 0.2), basis=m)
        lantern(mb, W(hl + 0.9, sy * (gate_w / 2 + 1.4), 3.6), light=lit, size=1.4, watts=260)
        banner(mb, W(hl + 0.35, sy * (gate_w / 2 + 2.9), wall_h - 0.5), yaw + math.pi / 2, w=1.2, h=3.4)
        door = m @ Matrix.Rotation(sy * math.radians(105), 3, "Z")
        hinge = W(hl, sy * gate_w / 2, gate_h / 2)
        mb.box("beam", hinge + door @ Vector((1.3, 0, 0)), (2.6, 0.18, gate_h - 0.2), basis=door, jit=0.2)
        mb.box("gold", hinge + door @ Vector((1.3, 0.1, 0)), (2.4, 0.04, 0.12), basis=door)
    mb.box("beam", W(hl, 0, gate_h + 0.25), (0.7, gate_w + 1.6, 0.6), basis=m)
    mb.box("gold", W(hl + 0.38, 0, gate_h + 0.25), (0.08, gate_w + 0.8, 0.14), basis=m)
    mb.box("beam", W(hl, 0, (gate_h + wall_h) / 2 + 0.2), (0.4, gate_w, wall_h - gate_h), basis=m)
    z0 = wall_h
    rise = (hw + 1.0) * 0.8
    roof_gable(mb, c, L, Wd, yaw, z0, rise, over=1.0, curl=0.5, strips=7)
    e = W(hl + 0.05, 0, z0 + rise * 0.45)
    mb.box("glow_window" if lit else "plank_dark", e, (0.06, 1.6, 1.6), basis=m)
    mb.box("gold", W(hl + 0.1, 0, z0 + rise * 0.45 + 1.1), (0.06, 0.5, 1.0), basis=m)
    mb.box("gold", W(hl + 0.1, 0, z0 + rise * 0.45 - 1.1), (0.06, 0.5, 0.5), basis=m @ Matrix.Rotation(0.7, 3, "X"))
    for i in range(nb + 1):
        x = -hl + L * i / nb
        mb.box("beam", W(x, 0, wall_h + 0.1), (0.4, Wd, 0.5), basis=m)
        for sy in (-1, 1):
            seg(mb, "beam", W(x, sy * hw, wall_h), W(x, sy * (hw * 0.45), wall_h + rise * 0.55), 0.3, 0.3)
        mb.box("beam", W(x, 0, wall_h + 1.0), (0.3, 0.3, 1.6), basis=m)
    mb.box("plank_dark", W(0, 0, wall_h - 0.2), (L - 0.6, Wd - 0.6, 0.12), basis=m)
    for sy in (-1, 1):
        for i in range(nb + 1):
            x = -hl + L * i / nb
            mb.box("beam", W(x, sy * 3.4, wall_h / 2), (0.55, 0.55, wall_h), basis=m)
            mb.box("gold", W(x, sy * 3.4, wall_h - 0.4), (0.7, 0.7, 0.3), basis=m)
            mb.box("gold", W(x, sy * 3.4, 0.3), (0.65, 0.65, 0.18), basis=m)
    for sy in (-0.5, 0.5):
        mb.box("plank_dark", W(-1.0, sy * 3.4, 0.9), (L * 0.62, 1.0, 0.1), basis=m, jit=0.1)
        mb.box("plank", W(-1.0, sy * 3.4 + 0.0, 0.92), (L * 0.62, 0.9, 0.04), basis=m, jit=0.2)
        for t in range(6):
            mb.box("beam", W(-1.0 + (t - 2.5) * 2.4, sy * 3.4, 0.45), (0.12, 0.9, 0.9), basis=m)
        for sb in (-1, 1):
            mb.box("plank", W(-1.0, sy * 3.4 + sb * 0.95, 0.5), (L * 0.62, 0.35, 0.08), basis=m)
    mb.box("glow_amber", W(hl - 6.0, 0, 0.25), (1.8, 1.8, 0.3), basis=m)
    mb.box("rock", W(hl - 6.0, 0, 0.15), (2.4, 2.4, 0.3), basis=m)
    mb.box("beam", W(-hl + 1.3, 0, 0.5), (2.6, Wd * 0.62, 0.5), basis=m)
    mb.box("plank", W(-hl + 1.3, 0, 0.77), (2.6, Wd * 0.62, 0.06), basis=m)
    mb.box("cloth_blue", W(-hl + 0.45, 0, wall_h * 0.52), (0.06, 4.2, 4.4), basis=m)
    mb.box("gold", W(-hl + 0.5, 0, wall_h * 0.52), (0.06, 0.8, 2.6), basis=m)
    mb.box("gold", W(-hl + 0.5, 0, wall_h * 0.52), (0.06, 2.4, 0.5), basis=m @ Matrix.Rotation(0.6, 3, "X"))
    for x in (-hl * 0.55, hl * 0.05, hl * 0.62):
        mb.tube("iron", [W(x, 0, wall_h + 1.2), W(x, 0, wall_h - 1.3)], 0.03, sides=4)
        ring = [W(x + math.cos(a) * 1.3, math.sin(a) * 1.3, wall_h - 1.4) for a in [k * 2 * math.pi / 12 for k in range(13)]]
        mb.tube("gold", ring, 0.07, sides=5)
        for k in range(8):
            a = k * 2 * math.pi / 8
            mb.box("glow_amber", W(x + math.cos(a) * 1.3, math.sin(a) * 1.3, wall_h - 1.7), (0.2, 0.2, 0.3), basis=m)
        add_light(W(x, 0, wall_h - 1.8), "#ffa050", 700, 0.6)
    add_light(W(hl - 6.0, 0, 1.2), "#ff7a30", 500, 0.5)
    pd_ = 5.5
    pw_ = gate_w + 2.6
    for sy in (-1, 1):
        for xx in (hl + 0.4, hl + pd_ - 0.4):
            mb.box("beam", W(xx, sy * pw_ / 2, (gate_h + 0.9) / 2), (0.5, 0.5, gate_h + 0.9), basis=m)
            mb.box("gold", W(xx, sy * pw_ / 2, 0.3), (0.6, 0.6, 0.2), basis=m)
        mb.box("beam", W(hl + pd_ / 2, sy * pw_ / 2, gate_h + 0.7), (pd_, 0.4, 0.4), basis=m)
    mb.box("beam", W(hl + pd_ - 0.4, 0, gate_h + 0.7), (0.4, pw_, 0.4), basis=m)
    mb.box("plank", W(hl + pd_ / 2, 0, 0.08), (pd_, pw_, 0.16), basis=m, jit=0.2)
    roof_gable(mb, W(hl + pd_ / 2 - 0.3, 0, 0), pd_ + 0.4, pw_ - 0.2, yaw, gate_h + 0.9, 2.6, over=0.8, curl=0.4)
    for sy in (-1, 1):
        lantern(mb, W(hl + pd_ - 0.5, sy * (pw_ / 2 - 0.5), gate_h - 0.3), light=lit, size=1.3, watts=300)
    for s in (-1, 1):
        mb.box("gold", W(0, s * (hw + 1.0), z0 + rise * 0.0 + 0.0), (L + 2.2, 0.3, 0.18), basis=m)
    mb.box("gold", W(-hl - 0.9, 0, z0 + rise + 0.9), (0.3, 0.3, 2.2), basis=m @ Matrix.Rotation(0.3, 3, "Y"))
    mb.box("gold", W(hl + 0.9, 0, z0 + rise + 0.9), (0.3, 0.3, 2.2), basis=m @ Matrix.Rotation(-0.3, 3, "Y"))
    add_light(W(hl + 3.0, 0, 2.0), "#ffa050", 600, 0.8)
    return z0 + rise


def plaza(mb, c, z, R=12.5, rng=None, rail_gap=None, lit=True):
    """Open-air plaza deck: central beacon, ring benches, lantern posts, stalls, string lights."""
    rng = rng or random
    c = Vector(c)
    arc_deck(mb, c, 0.3, R, 0.0, 2 * math.pi, z + 0.04, thick=0.24, rng=rng, rail_out=True)
    for k in range(12):
        a = 2 * math.pi * k / 12
        if rail_gap and abs((a - rail_gap + math.pi) % (2 * math.pi) - math.pi) < 0.5:
            continue
        p = c + Vector((math.cos(a) * (R - 0.8), math.sin(a) * (R - 0.8), z))
        lamp_post(mb, p, 3.6, watts=170)
    top = c + Vector((0, 0, z + 7.5))
    mb.tube("beam", [c + Vector((0, 0, z)), c + Vector((0, 0, z + 3.5)), top - Vector((0, 0, 0.5))], [0.65, 0.5, 0.38], sides=10)
    for zz in (1.2, 3.3):
        mb.tube("gold", [c + Vector((0, 0, z + zz)), c + Vector((0, 0, z + zz + 0.22))], 0.62 - zz * 0.05, sides=10)
    mb.blob("rock", c + Vector((0, 0, z + 0.2)), 1.7, sub=2, squash=0.35, amp=0.2, freq=1.0, seed=2)
    mb.blob("glow_amber", top, 0.8, sub=2, squash=1.3, amp=0.05)
    mb.tube("gold", [top - Vector((0, 0, 0.4)), top - Vector((0, 0, 0.55))], 1.0, sides=10)
    add_light(top, "#ffb060", 1400, 0.6)
    for k in range(8):
        a = 2 * math.pi * k / 8 + 0.2
        if rail_gap and abs((a - rail_gap + math.pi) % (2 * math.pi) - math.pi) < 0.7:
            continue
        for s in (-1, 1):
            b = a + s * 0.17
            bc = c + Vector((math.cos(b) * 4.3, math.sin(b) * 4.3, z + 0.25))
            mb.box("plank", bc + Vector((0, 0, 0.2)), (1.7, 0.5, 0.1), yaw=b + math.pi / 2, jit=0.2)
            for t in (-0.7, 0.7):
                mb.box("beam", bc + Vector((math.cos(b + math.pi / 2) * t, math.sin(b + math.pi / 2) * t, -0.0)), (0.12, 0.4, 0.4), yaw=b + math.pi / 2)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        sc = c + Vector((math.cos(a) * 8.2, math.sin(a) * 8.2, z + 0.1))
        yaw = a + math.pi / 2
        mm = Matrix.Rotation(yaw, 3, "Z")

        def S(x, y, zz, sc=sc, mm=mm):
            return sc + mm @ Vector((x, y, zz))
        for sx in (-1, 1):
            for sy in (-1, 1):
                mb.box("beam", S(sx * 1.7, sy * 1.0, 1.4), (0.14, 0.14, 2.8), basis=mm)
        mb.quad("cloth_blue", [S(-2.1, -1.5, 2.8), S(2.1, -1.5, 2.8), S(2.1, 1.2, 3.3), S(-2.1, 1.2, 3.3)], jit=0.1)
        mb.box("gold", S(0, -1.5, 2.8), (4.2, 0.08, 0.12), basis=mm)
        mb.box("plank", S(0, -0.9, 0.55), (3.2, 0.7, 1.1), basis=mm, jit=0.2)
        for t in range(3):
            crate(mb, (S(-1.1 + t * 1.1, -0.9, 1.1).x, S(-1.1 + t * 1.1, -0.9, 1.1).y, S(0, 0, 1.1).z), 0.45, yaw)
        lantern(mb, S(0, -1.2, 2.5), light=lit, size=0.9, watts=90)
    for k in range(8):
        a = 2 * math.pi * k / 8
        p = c + Vector((math.cos(a) * (R - 0.8), math.sin(a) * (R - 0.8), z + 3.6))
        mid = (p + top) / 2 - Vector((0, 0, 2.2))
        pts = [p + (top - p) * (i / 10) - Vector((0, 0, 4 * 1.6 * (i / 10) * (1 - i / 10))) for i in range(11)]
        rope(mb, pts, 0.03)
        for i in (3, 5, 7):
            lantern(mb, pts[i] - Vector((0, 0, 0.3)), light=False, size=0.6)
