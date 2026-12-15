"""Small separate parts of the quadrupeds (jaw, ears, eyes, nose, teeth, tusks, antlers, bristles) as skinned
MeshBuilder geometry; the SDF body (hae/quad_body.py) carries everything else. Colours are flat sRGB hex; the texel
painter (hae/quad_paint.py) only roughens them."""
import math

from mathutils import Vector

from hae import common as c
from hae.quad_species import P

CREAM, BONE, DARK = "#E8DCC0", "#CDBB96", "#1E1713"


def leaf(mb, base, tip, width, thick, bones, outer, inner, curl=.2, n=8, rings=7):
    """Cupped leaf (ear): base to tip along its axis, widest at ~35 %, `curl` metres of cupping towards its inner face."""
    b, t = Vector(base), Vector(tip)
    d = (t - b)
    length = d.length
    d.normalize()
    ref = Vector((1, 0, 0)) if abs(d.x) < .9 else Vector((0, 1, 0))
    w = d.cross(ref).normalized()
    nrm = d.cross(w)
    if nrm.dot(Vector((b.x, 0, 0))) < 0:
        nrm = -nrm
    # nrm points outward (away from the head's mid-plane); the inner (concave) face looks forward / inwards
    inner_dir = -nrm
    cols = [c.rgba(outer), c.rgba(inner)]
    ringlist = [(0.0, [(tuple(b), cols[0])])]
    for k in range(1, rings):
        u = k / rings
        wid = width * (math.sin(math.pi * u ** .7)) ** .9
        thk = thick * (1 - u * .7)
        centre = b + d * (length * u) + inner_dir * (curl * u * u)
        pts = []
        for i in range(n):
            a = 2 * math.pi * i / n
            pos = centre + w * (wid * math.cos(a)) + nrm * (thk * math.sin(a) + curl * .5 * u * (math.cos(a) ** 2) * (-1))
            pts.append((tuple(pos), cols[1] if math.sin(a) < -.1 and u > .12 else cols[0]))
        ringlist.append((u, pts))
    ringlist.append((1.0, [(tuple(t + inner_dir * curl), cols[0])]))
    mb.rings(ringlist, bones)


def jaw(mb, sp, profile, color, n=9):
    h, ch = sp["jaw"]
    mb.tube(P(*h), P(*ch), profile, n, [(0, "Jaw")], color, 1)


def eyes(mb, s, z, x, r, iris="#B8862C", rim=None):
    for sx in (1, -1):
        mb.ellipsoid((sx * x, -s, z), (r, r * .95, r), 8, 5, [(0, "Head")], rim or DARK)
        mb.ellipsoid((sx * (x + r * .22), -s - r * .12, z), (r * .78, r * .72, r * .78), 8, 4, [(0, "Head")], iris)
        mb.ellipsoid((sx * (x + r * .55), -s - r * .12, z), (r * .34, r * .5, r * .5), 6, 3, [(0, "Head")], "#0D0A08")


def nose(mb, s, z, r, color="#1A1412"):
    mb.ellipsoid((0, -s, z), (r * 1.15, r, r * .9), 8, 5, [(0, "Head")], color)


def cone(mb, a, b, r, bones, color, n=5):
    mb.tube(a, b, [(0, r, r), (1, 0, 0)], n, bones, color)


def branch(mb, pts, r0, r1, bones, color, n=5):
    """Tapered curved limb through points (x, y, z): a tube per segment with a continuous radius."""
    total = sum((Vector(b) - Vector(a)).length for a, b in zip(pts, pts[1:]))
    run = 0.0
    for a, b in zip(pts, pts[1:]):
        seg = (Vector(b) - Vector(a)).length
        ra = r0 + (r1 - r0) * run / total
        run += seg
        rb = r0 + (r1 - r0) * run / total
        mb.tube(a, b, [(0, ra, ra), (1, rb, rb)], n, bones, color, 1, cap_start=False)


def wolf(mb, sp):
    jaw(mb, sp, [(0, .055, .075), (.3, .045, .068), (.7, .034, .05), (1, .026, .034)], "#B8AA92")
    e = sp["ear"]
    for sx in (1, -1):
        bones = [(0, "Head"), (.25, "Ear_L" if sx > 0 else "Ear_R"), (1, "Ear_L" if sx > 0 else "Ear_R")]
        leaf(mb, P(e["base"][0], e["base"][1], sx * e["base"][2]), P(e["tip"][0], e["tip"][1], sx * e["tip"][2]), e["width"],
             e["thick"], bones, "#5A5046", "#B9A48C", .035)
        cone(mb, (sx * .04, -.87, .735), (sx * .04, -.866, .695), .0085, [(0, "Head")], "#EFE6D0", 5)
        cone(mb, (sx * .033, -.9, .72), (sx * .033, -.896, .752), .0075, [(0, "Jaw")], "#EFE6D0", 5)
    eyes(mb, .80, .836, .066, .014, "#C9962E")
    nose(mb, .935, .77, .026)


def deer(mb, sp):
    jaw(mb, sp, [(0, .04, .05), (.3, .03, .042), (.7, .022, .028), (1, .016, .02)], "#B8A582")
    e = sp["ear"]
    for sx in (1, -1):
        bones = [(0, "Head"), (.25, "Ear_L" if sx > 0 else "Ear_R"), (1, "Ear_L" if sx > 0 else "Ear_R")]
        leaf(mb, P(e["base"][0], e["base"][1], sx * e["base"][2]), P(e["tip"][0], e["tip"][1], sx * e["tip"][2]), e["width"],
             e["thick"], bones, "#7A5230", "#D8C09A", .04)
        pts = [(sx * .045, -.73, 1.34), (sx * .08, -.71, 1.51), (sx * .13, -.69, 1.64), (sx * .17, -.73, 1.77),
               (sx * .15, -.80, 1.87)]
        pts = [(x, y + .0, z - .0) for x, y, z in pts]
        hb = [(0, "Head")]
        branch(mb, pts, .027, .013, hb, "#C9B48A", 6)
        for i, (j, tip) in enumerate(((1, (sx * .09, -.63, 1.55)), (2, (sx * .2, -.78, 1.61)), (3, (sx * .26, -.67, 1.85)),
                                      (3, (sx * .12, -.55, 1.82)), (4, (sx * .24, -.9, 1.97)), (2, (sx * .05, -.56, 1.72)))):
            a = pts[j]
            mid = ((a[0] + tip[0]) / 2 + sx * .01, (a[1] + tip[1]) / 2, (a[2] + tip[2]) / 2 + .02)
            branch(mb, [a, mid, tip], .016, .006, hb, "#D6C49E", 5)
    eyes(mb, .84, 1.33, .05, .014, "#6A4A22")
    nose(mb, 1.035, 1.19, .022)


def rabbit(mb, sp):
    jaw(mb, sp, [(0, .03, .04), (.5, .022, .03), (1, .014, .018)], "#D8CCB6")
    e = sp["ear"]
    for sx in (1, -1):
        bones = [(0, "Head"), (.2, "Ear_L" if sx > 0 else "Ear_R"), (1, "Ear_L" if sx > 0 else "Ear_R")]
        leaf(mb, P(e["base"][0], e["base"][1], sx * e["base"][2]), P(e["tip"][0], e["tip"][1], sx * e["tip"][2]), e["width"],
             e["thick"], bones, "#8A7358", "#D9B4A4", .03, rings=8)
        mb.ellipsoid((sx * .03, .525 - .0, .318), (.011, .014, .011), 6, 3, [(0, "Head")], "#EFE8DA")
    eyes(mb, .50, .375, .068, .021, "#4A2E1C", "#2A1C14")
    nose(mb, .6, .297, .014, "#B9877E")
    for sx in (1, -1):
        mb.ellipsoid((sx * .02, .515, .305), (.004, .01, .004), 4, 3, [(0, "Jaw")], "#EFE8DA")


def boar(mb, sp):
    jaw(mb, sp, [(0, .06, .075), (.35, .05, .065), (.75, .036, .048), (1, .028, .036)], "#7E6A5C")
    e = sp["ear"]
    for sx in (1, -1):
        bones = [(0, "Head"), (.25, "Ear_L" if sx > 0 else "Ear_R"), (1, "Ear_L" if sx > 0 else "Ear_R")]
        leaf(mb, P(e["base"][0], e["base"][1], sx * e["base"][2]), P(e["tip"][0], e["tip"][1], sx * e["tip"][2]), e["width"],
             e["thick"], bones, "#2A211C", "#6A5144", .02)
        pts = [(sx * .075, -.9, .395), (sx * .095, -.98, .44), (sx * .085, -1.02, .51), (sx * .055, -1.025, .565)]
        branch(mb, pts, .017, .004, [(0, "Jaw")], "#EFE6D0", 6)
        branch(mb, [(sx * .06, -.99, .43), (sx * .068, -1.03, .47), (sx * .055, -1.05, .5)], .01, .003, [(0, "Head")], "#CDBB96", 5)
        mb.ellipsoid((sx * .03, -1.073, .4), (.011, .008, .009), 6, 3, [(0, "Head")], "#120C0A")
    eyes(mb, .85, .545, .092, .013, "#7A4E24")
    sps = sp["sp"]
    prof = [(0, .02, .02), (1, 0, 0)]
    for i in range(14):
        u = i / 13
        s = sps[3][0] + .06 - u * (sps[3][0] - sps[0][0] + .1)
        z = (.77 + .015 * math.sin(math.pi * u)) - .1 * u - .01
        bone = "Chest" if u < .3 else ("Spine" if u < .7 else "Hips")
        mb.tube((0, -s, z - .04), (0, -s + .05, z + .08 + .03 * math.sin(math.pi * u)), prof, 4, [(0, bone)], "#1C1511", 1)


PARTS = {"wolf": wolf, "deer": deer, "rabbit": rabbit, "boar": boar}
