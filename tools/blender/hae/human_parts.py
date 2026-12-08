"""Sculpted humanoid parts: head with painted face, hair, hands with fingers, boots (humanoid_base only)."""
import math

from hae import common as c
from hae import humanoid as h

SKIN = "#D6A075"
HAIR_DARK, HAIR_LIGHT = "#33200F", "#8A5A32"
F = (0, "Head")


def _hex_rgb(hx):
    hx = c.PALETTE.get(hx, hx).lstrip("#")
    return [int(hx[i:i + 2], 16) for i in (0, 2, 4)]


def mix(a, b, k):
    k = max(0.0, min(1.0, k))
    ra, rb = _hex_rgb(a), _hex_rgb(b)
    return "#%02X%02X%02X" % tuple(int(round(x + (y - x) * k)) for x, y in zip(ra, rb))


def _g(x, z, x0, z0, sx, sz):
    return math.exp(-(((x - x0) / sx) ** 2 + ((z - z0) / sz) ** 2))


def _sm(x, e0, e1):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def _hash(a, b):
    return (math.sin(a * 127.1 + b * 311.7) * 43758.5453) % 1.0


HEAD_BOTTOM, HEAD_TOP = h.HEAD_C[2] - h.HEAD_R[2], h.HEAD_C[2] + h.HEAD_R[2]


def head_radii(z):
    cz = h.HEAD_C[2]
    a, b, cc = h.HEAD_R
    f = max(0.0, 1 - ((z - cz) / cc) ** 2) ** 0.5
    q = _sm(1.70 - z, 0, 0.1)
    return a * f * (1 - 0.15 * q), b * f * (1 - 0.06 * q)


def face_offset(x, z):
    ax = abs(x)
    d = 0.012 * _g(0, z, 0, 1.745, 1, .009) * max(0.0, 1 - (ax / .085) ** 2)
    d -= .011 * _g(ax, z, .037, 1.717, .02, .014)
    d += .009 * _g(ax, z, .07, 1.682, .024, .016)
    d -= .004 * _g(ax, z, .062, 1.648, .02, .014)
    d -= .005 * _g(ax, z, 0, 1.633, .026, .004)
    d += .005 * _g(ax, z, 0, 1.642, .02, .006)
    d += .007 * _g(ax, z, 0, 1.620, .02, .007)
    d += .021 * _g(ax, z, 0, 1.601, .028, .013)
    d += .010 * _g(ax, z, .062, 1.634, .022, .016)
    return d


def head_pos(th, z):
    rx, ry = head_radii(z)
    x0 = rx * math.sin(th)
    w = max(0.0, math.cos(th)) ** 1.5
    d = face_offset(x0, z) * w
    return ((rx + d * 0.5) * math.sin(th), h.HEAD_C[1] - (ry + d) * math.cos(th), z)


def face_pt(x, z, lift=0.0):
    rx = head_radii(z)[0]
    th = math.asin(max(-.97, min(.97, x / max(rx, 1e-3))))
    for _ in range(3):
        p = head_pos(th, z)
        rx_eff = p[0] / math.sin(th) if abs(math.sin(th)) > 1e-3 else rx
        th = math.asin(max(-.97, min(.97, x / max(rx_eff, 1e-3))))
    p = head_pos(th, z)
    return (p[0], p[1] - lift, p[2])


def head_color(x, z, th):
    w = max(0.0, math.cos(th))
    ax = abs(x)
    col = SKIN
    col = mix(col, "#E8987A", .45 * _g(ax, z, .066, 1.675, .03, .022) * w)
    col = mix(col, "#8A5444", .55 * _g(ax, z, .037, 1.717, .026, .016) * w)
    col = mix(col, "#C07A5A", .28 * _g(ax, z, 0, 1.74, .06, .012) * w)
    col = mix(col, "#A8704F", .35 * _g(ax, z, .09, 1.69, .03, .035) * (1 - w * .6))
    lips = max(_g(ax, z, 0, 1.643, .03, .007), _g(ax, z, 0, 1.619, .028, .008)) * w
    col = mix(col, "#B05A4E", .7 * lips)
    stub = _sm(1.668 - z, 0, .02) * (1 - lips) * (0.65 + 0.35 * _hash(th * 9, z * 200))
    col = mix(col, "#43301F", .3 * stub * (0.4 + 0.6 * _sm(w + .6, .4, 1.0)))
    col = mix(col, "#9A6244", .5 * _sm(1.626 - z, 0, .03))
    col = mix(col, "#EBB98E", .16 * _g(0, z, 1.79, .05, 1, .05) * w)
    col = mix(col, "#EBB98E", .12 * _g(ax, z, .05, 1.755, .03, .01) * w)
    return mix(col, "#B8825E", .05 * _hash(th * 17, z * 90))


def _theta(j, n):
    phi = 2 * math.pi * j / n
    return phi - 0.5 * math.sin(phi)


HEAD_ZS = [1.60, 1.61, 1.62, 1.63, 1.64, 1.65, 1.66, 1.675, 1.69, 1.72, 1.735, 1.75,
           1.77, 1.79, 1.815, 1.835]
NOSE_PROFILE = [(1.748, 0.0, .005), (1.735, .007, .0075), (1.72, .0145, .0085), (1.705, .0225, .0095), (1.693, .029, .0115),
                (1.684, .0345, .0135), (1.677, .029, .013), (1.671, .014, .011), (1.668, 0.0, .006)]


def build_head(mb, n=26):
    cy = h.HEAD_C[1]
    rings = [(0.0, [((0, cy, HEAD_BOTTOM), c.rgba(mix(SKIN, "#9A6244", .6)))])]
    for z in HEAD_ZS:
        pts = []
        for j in range(n):
            th = _theta(j, n)
            p = head_pos(th, z)
            pts.append((p, c.rgba(head_color(p[0], z, th))))
        rings.append((0.5, pts))
    rings.append((1.0, [((0, cy, HEAD_TOP), c.rgba(SKIN))]))
    mb.rings(rings, [F])

    z_top, z_bot = NOSE_PROFILE[0][0], NOSE_PROFILE[-1][0]
    y_top, y_bot = face_pt(0, z_top)[1] + .006, face_pt(0, z_bot)[1] + .006
    prof = []
    for z, d, w in NOSE_PROFILE:
        t = (z_top - z) / (z_top - z_bot)
        axis_y = y_top + (y_bot - y_top) * t
        front = face_pt(0, z)[1] - d
        prof.append((t, w, max(.003, axis_y - front)))
    prof[0] = (0.0, 0, 0)
    prof[-1] = (1.0, 0, 0)
    mb.tube((0, y_top, z_top), (0, y_bot, z_bot), prof, 8, [F], mix(SKIN, "#E0906C", .16), 1)
    for s in (1, -1):
        e = face_pt(s * .036, 1.717)
        ec = (e[0], e[1] + .001, e[2])
        mb.ellipsoid(ec, (.0145, .0095, .0095), 8, 4, [F], "#EFE6D2")
        mb.ellipsoid((ec[0], ec[1] - .0078, ec[2]), (.0082, .0035, .0082), 10, 4, [F], "#4A3A28")
        mb.ellipsoid((ec[0], ec[1] - .0108, ec[2]), (.0038, .0018, .0038), 8, 3, [F], "#17121A")
        pts = [face_pt(s * x, z, .0015) for x, z in ((.016, 1.7295), (.035, 1.7325), (.055, 1.7285))]
        for a, b in zip(pts, pts[1:]):
            mb.tube(a, b, [(0, .0024, .0022), (1, .0024, .0022)], 4, [F], "#4A2E22")
        pts = [face_pt(s * x, z, .003) for x, z in ((.014, 1.7555), (.036, 1.7585), (.064, 1.7505))]
        for a, b, (r0, r1) in zip(pts, pts[1:], ((.0068, .0062), (.0062, .0034))):
            mb.tube(a, b, [(0, r0, r0), (1, r1, r1)], 5, [F], HAIR_DARK)
        mb.tube((s * .094, .014, 1.703), (s * .118, .008, 1.706),
                [(0, .026, .014), (.4, .031, .018), (1, .026, .009)], 8, [F], mix(SKIN, "#C98A68", .25))
        mb.tube((s * .104, .011, 1.701), (s * .119, .006, 1.703),
                [(0, .015, .007), (1, .013, .005)], 6, [F], "#A8654A")
        mb.tube(face_pt(s * .045, 1.60), (s * .02, -.03, 1.505),
                [(0, .014, .014), (1, .012, .012)], 6, [(0, "Neck"), (1, "UpperChest")], mix(SKIN, "#B27A58", .2))
        ala = face_pt(s * .0125, 1.678)
        mb.ellipsoid((ala[0], ala[1] - .0105, ala[2] + .001), (.0095, .0105, .0095), 8, 4, [F], mix(SKIN, "#E0906C", .3))
        mb.ellipsoid((s * .0068, ala[1] - .0185, ala[2] - .005), (.0042, .004, .0028), 6, 2, [F], "#4A2A22")
    pts = [face_pt(x, 1.633 + dz, .0015) for x, dz in ((-.031, .003), (-.016, -.0005), (0, -.0012), (.016, -.0005), (.031, .003))]
    for a, b in zip(pts, pts[1:]):
        mb.tube(a, b, [(0, .0022, .0022), (1, .0022, .0022)], 4, [F], "#5A2A24")


def _hairline(th):
    a = abs((th + math.pi) % (2 * math.pi) - math.pi)
    z = 1.787 - .02 * _sm(a, .35, 1.0) - .02 * _sm(a, 1.0, 1.25)
    z -= .075 * _sm(a, 1.2, 1.4) * (1 - _sm(a, 1.45, 1.6))
    z -= .02 * _sm(a, 1.45, 1.75) * (1 - _sm(a, 2.0, 2.4))
    z -= .1 * _sm(a, 2.1, 2.9)
    return z


def hair_pt(th, v, extra=0.0, locks=True):
    """Point on the hair shell: th around the head (0 = front), v from the hairline (0) to the crown (1)."""
    cy, cz = h.HEAD_C[1], h.HEAD_C[2]
    ath = abs((th + math.pi) % (2 * math.pi) - math.pi)
    back = _sm(ath, 1.2, 2.9)
    front = max(0.0, math.cos(th))
    side = math.sin(min(ath, math.pi / 2)) * (1 - back)
    lobe = math.exp(-(((th + .5) / .5) ** 2 + ((v - .3) / .28) ** 2))
    off = (.006 + .012 * back) * _sm(v, 0, .2) + (.01 * front + .03 * back + .002 * side) * _sm(v, .25, .6)
    off += .016 * lobe + .006 * math.exp(-(((th - .4) / .5) ** 2 + ((v - .35) / .3) ** 2))
    off *= 1 - .3 * _sm(v, .8, 1.0)
    if locks:
        off += .0065 * math.sin(9 * th + 3.0 * v) * _sm(v, .08, .35) * (1 - _sm(v, .8, 1.0))
    off += .003 + extra
    hl = _hairline(th) - .014 * lobe - .011 * (.5 + .5 * math.sin(9 * th + 1.0)) * (1 - _sm(ath, 1.1, 1.4))
    top = cz + h.HEAD_R[2] + .01 + extra
    psi0 = math.asin(max(-1.0, min(1.0, (hl - cz) / (top - cz))))
    z = cz + (top - cz) * math.sin(psi0 + (math.pi / 2 - psi0) * min(1.0, v))
    ra, rb = head_radii(min(z, cz + h.HEAD_R[2] - .001))
    fz = max(0.0, 1 - ((z - cz) / (top - cz)) ** 2) ** 0.5
    ra += off * fz
    rb += off * fz * (1 + .6 * back)
    return (ra * math.sin(th), cy - rb * math.cos(th), z)


def hair_color(th, v, dark, light):
    st = 0.5 + 0.5 * math.sin(9 * th + 3.0 * v + .6)
    col = mix(dark, light, .1 + .95 * st * (0.35 + 0.8 * v))
    return mix(col, dark, .6 * (1 - _sm(v, 0, .3)))


def build_hair(mb, n=40, nv=9, color_dark=HAIR_DARK, color_light=HAIR_LIGHT):
    rings = []
    for k in range(nv):
        v = k / (nv - 1)
        if k == nv - 1:
            rings.append((0.5, [((0, h.HEAD_C[1], h.HEAD_C[2] + h.HEAD_R[2] + .01), c.rgba(mix(color_dark, color_light, .5)))]))
            break
        pts = []
        for j in range(n):
            th = _theta(j, n)
            pts.append((hair_pt(th, v), c.rgba(hair_color(th, v, color_dark, color_light))))
        rings.append((0.5, pts))
    mb.rings(rings, [F])


def _norm(v):
    m = math.sqrt(sum(x * x for x in v))
    return tuple(x / m for x in v)


def build_hand(mb, side, s, skin=SKIN):
    wrist, tip = h.hand_p(s)
    k = h.ARM_DIR
    d = (s * k, 0.0, -k)
    n = (-s * k, 0.0, -k)
    y = (0.0, 1.0, 0.0)
    B = [(0, f"{side}Hand")]

    def P(a, bb=0.0, cc=0.0):
        return tuple(wrist[i] + d[i] * a + y[i] * bb + n[i] * cc for i in range(3))

    def comb(*pairs):
        return _norm(tuple(sum(w * v[i] for w, v in pairs) for i in range(3)))

    palm = mix(skin, "#C58B63", .15)
    mb.tube(P(0), P(.1), [(0, .021, .034), (.35, .026, .048), (1, .023, .054)], 12, B, skin)
    mb.ellipsoid(P(.034, -.036, .012), (.026, .024, .028), 8, 4, B, skin)
    mb.ellipsoid(P(.05, .03, .014), (.022, .022, .024), 8, 4, B, palm)
    for i, (bb, kf) in enumerate(((-.0405, 1.0), (-.0135, 1.1), (.0135, 1.04), (.0405, .86))):
        fc = skin if i % 2 == 0 else mix(skin, '#B27A58', .22)
        pos = P(.097, bb, .002)
        for seg, (L, ang, r0, r1) in enumerate(((.046, 12, .0138, .0128), (.034, 38, .0128, .0116), (.028, 62, .0116, .0095))):
            a = math.radians(ang)
            dv = tuple(d[q] * math.cos(a) + n[q] * math.sin(a) for q in range(3))
            end = tuple(pos[q] + dv[q] * L * kf for q in range(3))
            mb.tube(pos, end, [(0, r0, r0 * 1.02), (1, r1, r1 * 1.02)], 5, B, fc, 1, seg == 0)
            pos = end
    ny = tuple(-q for q in y)
    pos = P(.02, -.045, .006)
    for L, vv, r0, r1 in ((.038, comb((.7, d), (.55, ny), (.28, n)), .0158, .0138),
                          (.034, comb((.75, d), (.2, ny), (.55, n)), .0138, .0112)):
        end = tuple(pos[q] + vv[q] * L for q in range(3))
        mb.tube(pos, end, [(0, r0, r0), (1, r1, r1)], 7, B, skin)
        pos = end


def build_boot(mb, side, s, leather="#6B4426", sole="#2A1C14", heel="#3A261A", cap="#8A5E38", lace="#DCCDAA", shaft=True):
    """shaft=False skips the shaft cuff ring and shin laces (the hero body sculpts its own boot shaft)."""
    x = s * h.LEG_XA
    dy = h.FOOT_DY
    fb = [(0.66, f"{side}Foot"), (0.78, f"{side}Toes")]
    mb.tube((x, .127 + dy, .017), (x, -.255 + dy, .017),
            [(0, .016, .048), (.12, .017, .056), (.45, .017, .06), (.72, .017, .068), (.9, .016, .062), (.97, .012, .046), (1, 0, 0)],
            12, fb, sole)
    p0, p1 = h.foot_p(s)
    mb.tube(p0, p1, h.FOOT_ROWS, 12, fb, leather)
    mb.ellipsoid((x, .087 + dy, .036), (.052, .042, .03), 8, 4, [(0, f"{side}Foot")], heel)
    mb.ellipsoid((x, -.195 + dy, .05), (.062, .054, .036), 10, 4, [(0, f"{side}Toes")], cap)
    cx = s * h.leg_x(.46)
    if shaft:
        mb.tube((cx, dy * .6, .44), (cx, dy * .6, .485), [(0, .082, .104), (1, .084, .106)], 12, [(0, f"{side}LowerLeg")], "#7E5230")
    for zz in ((.17, .22, .29, .36) if shaft else ()):
        xx = s * h.leg_x(zz)
        pts = [(xx - .03, -.0625 + dy, zz), (xx, -.0725 + dy, zz), (xx + .03, -.0625 + dy, zz)]
        for a, b in zip(pts, pts[1:]):
            mb.tube(a, b, [(0, .0052, .0052), (1, .0052, .0052)], 4, [(0, f"{side}LowerLeg")], lace)
    rows = h.FOOT_ROWS
    for yy in (-.04, -.09, -.14):
        yy += dy
        t = (p0[1] - yy) / (p0[1] - p1[1])
        rx = next(r[1] for r in rows if r[0] >= t)
        zc = p0[2] + (p1[2] - p0[2]) * t
        top = zc + rx
        pts = [(x - .047, yy, top - .02), (x, yy, top + .008), (x + .047, yy, top - .02)]
        for a, b in zip(pts, pts[1:]):
            mb.tube(a, b, [(0, .0065, .0065), (1, .0065, .0065)], 4, fb, lace)


def paint(mb, tunic, pants, boot):
    """Hand-painted variation on the vertex colours: shirt and trouser folds with cool shadows and warm lights,
    mottled leather, warm and cool zones on the skin (head and hair keep their own painting)."""
    ref = {k: c.rgba(v)[:3] for k, v in (("tunic", tunic), ("pants", pants), ("boot", boot), ("skin", SKIN),
                                         ("cuff", "#1F3F5C"), ("belt", "#5A3A22"), ("boot2", "#7E5230"))}

    def near(col, key, r=.07):
        return sum((a - b) ** 2 for a, b in zip(col[:3], ref[key])) < r * r

    for v, col in list(mb.colors.items()):
        if not v.is_valid:
            continue
        x, y, z = v.co
        ang = math.atan2(x, y)
        k, warm = 1.0, 0.0
        if near(col, "tunic"):
            k = 1 + .1 * (z - 1.25) / .3 + .07 * math.sin(23 * z + 5 * ang) + .04 * math.sin(41 * z - 3 * x)
            warm = .05 * math.sin(23 * z + 5 * ang)
        elif near(col, "pants") or near(col, "belt", .04):
            k = 1 + .09 * math.sin(4 * ang + 9 * z) + .05 * math.sin(27 * z + 2 * x) - (.1 if abs(x) < .07 and z < 1.0 else 0)
            warm = .04 * math.sin(4 * ang + 9 * z)
        elif near(col, "boot") or near(col, "boot2", .05):
            k = 1 + .12 * math.sin(33 * z + 9 * x) * math.sin(17 * y + 4 * z) + .1 * (y < -.12) - .1 * (z < .035)
            warm = .06 * math.sin(33 * z + 9 * x)
        elif near(col, "skin", .12) and z < 1.55:
            k = 1 + .05 * math.sin(14 * z + 3 * x)
            warm = .05 * math.sin(9 * z + 4 * y) + .05 * (z < .95)
        else:
            continue
        mb.colors[v] = (col[0] * k * (1 + warm), col[1] * k, col[2] * k * (1 - warm), col[3])
