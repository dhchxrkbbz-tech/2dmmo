"""Parametric weapon and off-hand builders (tier 1 = plain iron/wood, tier 2 = better material + gold)."""
import math

from hae import common as c

B = [(0, "x")]
STEEL, IRON, GOLD, SHADOW = "#D6DBE6", "#A9AEB8", "gold", "metal_shadow"


def sword(mb, t):
    p = {1: dict(blade=IRON, guard=SHADOW, pommel=SHADOW, wing=.13, top=.9),
         2: dict(blade=STEEL, guard=GOLD, pommel=GOLD, wing=.16, top=.98)}[t]
    mb.tube((0, 0, -0.07), (0, 0, 0.09), [(0, .022, .022), (.5, .026, .026), (1, .022, .022)], 10, B,
            "leather" if t == 1 else [(0.5, "leather"), (1.0, "#5A3720")], 2)
    mb.ellipsoid((0, 0, -0.095), (.034, .034, .03), 12, 6, B, p["pommel"])
    w = p["wing"]
    mb.tube((-w, 0, 0.105), (w, 0, 0.105), [(0, .018, .024), (.5, .03, .034), (1, .018, .024)], 10, B, p["guard"], 2)
    mb.tube((0, 0, 0.11), (0, 0, p["top"]), [(0, .04, .013), (.1, .052, .015), (.75, .044, .012), (.93, .03, .008), (1, 0, 0)], 4, B,
            [(0.08, SHADOW), (1.0, p["blade"])], 4)
    mb.tube((0, 0, 0.12), (0, 0, 0.72), [(0, .014, .02), (1, .01, .018)], 6, B, SHADOW, 2)
    if t == 2:
        mb.ellipsoid((0, -.03, 0.105), (.02, .012, .026), 8, 4, B, "#C0392B")


def mace(mb, t):
    n, head, band = (8, "#A5AAB4", None) if t == 1 else (10, STEEL, GOLD)
    reach = .17 if t == 1 else .2
    mb.tube((0, 0, -0.08), (0, 0, 0.56), [(0, .032, .032), (.5, .036, .036), (1, .042, .042)], 10, B,
            [(0.3, "leather"), (1.0, "wood")], 3)
    mb.ellipsoid((0, 0, -0.09), (.04, .04, .035), 12, 6, B, band or SHADOW)
    mb.ellipsoid((0, 0, 0.65), (.095, .095, .105), 14, 8, B, head)
    for i in range(n):
        a = 2 * math.pi * i / n
        mb.tube((.07 * math.cos(a), .07 * math.sin(a), 0.65), (reach * math.cos(a), reach * math.sin(a), 0.65),
                [(0, .035, .045), (1, .0, .0)], 6, B, SHADOW)
    mb.tube((0, 0, 0.74), (0, 0, 0.83), [(0, .03, .03), (1, 0, 0)], 6, B, SHADOW)
    mb.tube((0, 0, 0.54), (0, 0, 0.58), [(0, .045, .045), (1, .045, .045)], 10, B, band or "gold")
    if t == 2:
        mb.tube((0, 0, 0.58), (0, 0, 0.6), [(0, .06, .06), (1, .06, .06)], 10, B, GOLD)


def staff(mb, t):
    wood = "wood" if t == 1 else "#6B4426"
    mb.tube((0, 0, -0.45), (0, 0, 1.0), [(0, .03, .03), (.5, .036, .036), (1, .045, .045)], 10, B,
            [(0.06, GOLD if t == 2 else SHADOW), (0.45, wood), (0.6, "leather"), (1.0, wood)], 3)
    if t == 1:
        mb.ellipsoid((0, 0, 1.06), (.055, .055, .07), 12, 6, B, "#6B4426")
        for i in range(3):
            a = 2 * math.pi * i / 3
            mb.tube((.03 * math.cos(a), .03 * math.sin(a), 1.0), (.075 * math.cos(a), .075 * math.sin(a), 1.16),
                    [(0, .016, .016), (1, .008, .008)], 5, B, wood)
    else:
        mb.tube((0, 0, 0.98), (0, 0, 1.02), [(0, .05, .05), (1, .05, .05)], 10, B, GOLD)
        for i in range(4):
            a = 2 * math.pi * i / 4
            mb.tube((.045 * math.cos(a), .045 * math.sin(a), 1.02), (.07 * math.cos(a), .07 * math.sin(a), 1.2),
                    [(0, .014, .014), (1, .008, .008)], 5, B, GOLD)
        mb.ellipsoid((0, 0, 1.12), (.05, .05, .1), 8, 5, B, "#6FD3E8")


def bow(mb, t):
    seg, half, bulge = 8, (.65 if t == 1 else .7), (.16 if t == 1 else .2)
    wood = "wood" if t == 1 else "#9A5B3A"

    def pt(sign, k):
        u = k / seg
        return (0.0, bulge - bulge * math.cos(u * math.pi / 2) ** 1.5 + 0.1 * u ** 3, sign * half * u)

    for sign in (1, -1):
        for k in range(seg):
            u = k / seg
            r0, r1 = .036 - .018 * u, .036 - .018 * (u + 1 / seg)
            mb.tube(pt(sign, k), pt(sign, k + 1), [(0, r0, r0), (1, r1, r1)], 6, B, wood if u > .15 else "leather")
        if t == 2:
            mb.ellipsoid(pt(sign, seg), (.022, .022, .03), 8, 4, B, GOLD)
    mb.tube(pt(-1, seg), pt(1, seg), [(0, .006, .006), (1, .006, .006)], 4, B, "#D8C9A0")
    mb.tube((0, -.02, -0.07), (0, -.02, 0.07), [(0, .03, .03), (.5, .034, .034), (1, .03, .03)], 8, B,
            "leather" if t == 1 else GOLD, 2)


def shield(mb, t):
    r = 0.34 if t == 1 else 0.36
    rim = SHADOW if t == 1 else GOLD
    face = "wood" if t == 1 else "#8C919C"
    mb.tube((0, 0, 0.0), (0, 0, 0.16),
            [(0, r * .9, r * .9), (.06, r * 1.06, r * 1.06), (.5, r * 1.06, r * 1.06), (.56, r * .9, r * .9),
             (.7, r * .86, r * .86), (.88, r * .6, r * .6), (1, 0, 0)],
            16, B, [(0.56, rim), (1.0, face)], 1)
    mb.ellipsoid((0, 0, 0.15), (.13, .13, .09), 14, 7, B, GOLD if t == 2 else "#6B7078")
    mb.tube((0, 0, 0.2), (0, 0, 0.3), [(0, .03, .03), (1, 0, 0)], 6, B, GOLD if t == 2 else SHADOW)
    for k in (-1, 0, 1):
        mb.box((k * r * .5, 0, 0.115), (.022, r * 1.5 * math.cos(k * .45) * .98, .02), SHADOW)
    for k in range(6):
        a = 2 * math.pi * k / 6
        mb.ellipsoid((.27 * r / .34 * math.cos(a), .27 * r / .34 * math.sin(a), 0.115), (.022, .022, .016), 6, 3, B, rim)
    mb.tube((0, -.17, -0.03), (0, .17, -0.03), [(0, .03, .018), (.5, .04, .022), (1, .03, .018)], 8, B, "leather", 2)
    mb.tube((-.17, 0, 0.0), (.17, 0, 0.0), [(0, .02, .012), (1, .02, .012)], 6, B, SHADOW)


def quiver(mb, t):
    """Back-socket quiver: origin at the attach point, body leaning along +Z, arrows up top."""
    leather = "leather" if t == 1 else "cloth_green"
    trim = GOLD if t == 2 else "#5A3720"
    p0, p1 = (-.03, .08, -.2), (.07, .08, .3)
    mb.tube(p0, p1, [(0, .06, .06), (.7, .068, .068), (1, .078, .078)], 12, B,
            [(0.06, trim), (0.9, leather), (1.0, trim)], 2)
    for i, (dx, dy) in enumerate(((0, 0), (.03, .02), (-.025, .02), (.015, -.03))):
        top = (p1[0] + dx + .035, p1[1] + dy, p1[2] + .18 - .02 * i)
        base = (p1[0] + dx, p1[1] + dy, p1[2] - .04)
        mb.tube(base, top, [(0, .006, .006), (1, .006, .006)], 4, B, "#D8C9A0")
        mb.tube((top[0] - .004, top[1], top[2] - .06), top, [(0, .003, .003), (.4, .02, .006), (1, .004, .004)], 4, B,
                "#C0392B" if t == 1 else "lightest")


def tome(mb, t):
    """Book held in the left hand: cover faces +Z (outward), spine toward -X."""
    cover = "#5B3A8E" if t == 1 else "#8C2B2B"
    mb.box((0, 0, 0.05), (.2, .28, .06), "lightest")
    for z in (0.02, 0.08):
        mb.box((0, 0, z), (.22, .3, .014), cover)
    mb.box((-.105, 0, 0.05), (.03, .3, .08), cover)
    if t == 2:
        for sx in (-1, 1):
            for sy in (-1, 1):
                mb.box((sx * .1, sy * .14, 0.088), (.04, .04, .012), GOLD)
        mb.ellipsoid((0, 0, 0.098), (.04, .04, .02), 10, 5, B, GOLD)
    else:
        mb.ellipsoid((0, 0, 0.095), (.03, .03, .014), 10, 5, B, "#C9B27A")


SCALE = {"sword": 1.4, "mace": 1.4, "staff": 1.3, "bow": 1.3, "shield": 1.3, "quiver": 1.25, "tome": 1.25}
BUILDERS = {"sword": sword, "mace": mace, "staff": staff, "bow": bow,
            "shield": shield, "quiver": quiver, "tome": tome}


def build(kind: str, tier: int, name: str) -> None:
    """Build one weapon/off-hand GLB at the --out path."""
    c.reset_scene()
    mb = c.MeshBuilder()
    BUILDERS[kind](mb, tier)
    k = SCALE[kind]
    for v in mb.bm.verts:
        v.co *= k
    c.finish_static(mb, name, wear=f"t{tier}", pbr="full")
