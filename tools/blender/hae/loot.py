"""Ground-loot shapes (0.4-0.6 m footprint, origin at ground centre, z up) shared by the loot prop scripts."""
import math

from mathutils import Vector

from hae import common as c
from hae import weapon_models as wm

B = [(0, "root")]


def _tube(mb, p0, p1, r, n, color):
    mb.tube(p0, p1, [(0, r, r), (1, r, r)], n, B, color)


def _coin(mb, x, y, z, r, tx, ty, col):
    n = Vector((tx, ty, 1.0)).normalized()
    p = Vector((x, y, z))
    mb.tube(p - n * .012, p + n * .012, [(0, r, r), (1, r, r)], 8, B, col)


def _crystal(mb, base, tip, r, col, n=6):
    mb.tube(base, tip, [(0, r * .8, r * .8), (.15, r, r), (.62, r * .92, r * .92), (1, 0, 0)], n, B, col)


def _cord(mb, pts, r, col):
    wm.sweep(mb, pts, [(r, r)] * len(pts), 5, col)


def enhance_shard(mb):
    mb.tube((0, 0, 0), (0, 0, .07), [(0, .22, .22), (.4, .2, .2), (1, .15, .15)], 8, B, "#4B4F5C")
    for k in range(5):
        a = k * 1.256 + .3
        mb.box((.17 * math.cos(a), .17 * math.sin(a), .03), (.07, .05, .05), "#6B6F78", yaw=math.degrees(a))
    for dx, dy, h, tx, ty, col, r in ((0, 0, .5, 0, 0, "glow_cyan", .08), (-.12, .05, .32, -.35, .1, "#4BA7C4", .065),
                                      (.12, -.04, .28, .38, -.1, "glow_cyan", .06), (.02, .13, .22, .1, .3, "#4BA7C4", .05),
                                      (-.05, -.12, .2, -.1, -.3, "glow_cyan", .045)):
        _crystal(mb, (dx, dy, .05), (dx + tx * h, dy + ty * h, .05 + h), r, col)
    for dx, dy, dz in ((.2, .1, .25), (-.2, -.05, .3), (.08, -.18, .22)):
        mb.ellipsoid((dx, dy, dz), (.016, .016, .028), 4, 3, B, "glow_cyan")


def arcane_dust(mb):
    mb.tube((0, 0, 0), (0, 0, .24), [(0, 0, 0), (.08, .17, .15), (.45, .22, .2), (.8, .15, .13), (.92, .1, .09),
                                     (1, .115, .1)], 10, B, [(.85, "#6B4A8A"), (1, "#4A3050")], 1)
    mb.tube((0, 0, .22), (0, 0, .26), [(0, .11, .1), (1, .11, .1)], 12, B, "#7E4FC9")
    mb.ellipsoid((0, 0, .27), (.1, .09, .06), 10, 4, B, "#A67BEA")
    mb.ellipsoid((.24, -.1, .03), (.14, .1, .04), 10, 4, B, "#7E4FC9")
    mb.ellipsoid((.24, -.1, .06), (.08, .06, .04), 8, 3, B, "#C7A6F5")
    for dx, dy, dz, r in ((-.12, .05, .38, .028), (.1, .06, .46, .022), (.02, -.08, .54, .026), (-.05, .1, .6, .02),
                          (.14, -.04, .34, .018)):
        mb.ellipsoid((dx, dy, dz), (r, r, r * 1.5), 4, 3, B, "glow_violet")
    mb.tube((0, 0, .21), (0, 0, .25), [(0, .13, .12), (1, .13, .12)], 10, B, "#D9A441")


def bone_dust(mb):
    mb.tube((0, 0, 0), (0, 0, .14), [(0, .1, .1), (.12, .22, .22), (.5, .26, .26), (.9, .24, .24), (1, .26, .26)], 12, B,
            [(.9, "#6B6F78"), (1, "#8A8F99")], 2)
    mb.tube((0, 0, .1), (0, 0, .135), [(0, .22, .22), (1, .22, .22)], 12, B, "#2E2A2A")
    mb.ellipsoid((0, 0, .13), (.21, .21, .07), 12, 4, B, "#E3DAC3")
    mb.ellipsoid((.02, -.02, .18), (.1, .09, .05), 10, 4, B, "#EFE6D0")
    mb.tube((.1, -.04, .2), (-.28, .02, .42), [(0, .035, .035), (1, .03, .03)], 8, B, "#F4EAD5")
    mb.ellipsoid((.11, -.04, .2), (.045, .045, .04), 8, 3, B, "#F4EAD5")
    mb.ellipsoid((-.29, .02, .43), (.04, .04, .035), 8, 3, B, "#F4EAD5")
    mb.ellipsoid((-.28, -.06, .13), (.07, .05, .02), 8, 3, B, "#EFE6D0")
    mb.ellipsoid((.32, .08, .03), (.06, .04, .025), 6, 3, B, "#F4EAD5")


def wolf_pelt(mb):
    mb.ellipsoid((0, 0, .03), (.3, .2, .035), 14, 4, B, "#8A8F99")
    mb.ellipsoid((.02, 0, .055), (.22, .14, .035), 12, 4, B, "#B4B9C2")
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.ellipsoid((sx * .26, sy * .17, .028), (.1, .06, .025), 8, 3, B, "#8A8F99")
    mb.ellipsoid((.36, 0, .04), (.1, .085, .04), 8, 3, B, "#6B6F78")
    mb.tube((.4, 0, .04), (.5, 0, .045), [(0, .05, .03), (1, .018, .014)], 6, B, "#6B6F78")
    for sy in (-1, 1):
        mb.tube((.36, sy * .06, .06), (.38, sy * .075, .12), [(0, .026, .014), (1, 0, 0)], 4, B, "#6B6F78")
    mb.tube((-.28, 0, .035), (-.5, .05, .03), [(0, .07, .035), (.5, .075, .04), (1, 0, 0)], 8, B, "#6B6F78")
    for k in range(7):
        x = -.2 + k * .075
        mb.tube((x, -.16, .05), (x + .02, .16, .05), [(0, .01, .008), (.5, .016, .01), (1, .01, .008)], 4, B,
                "#D8DCE3" if k % 2 else "#6B6F78")
    for sy in (-1, 1):
        mb.ellipsoid((.4, sy * .04, .07), (.02, .016, .012), 4, 3, B, "#1A1612")


def raw_hide(mb):
    mb.ellipsoid((0, 0, .03), (.3, .22, .03), 14, 4, B, "#8A5A3A")
    mb.ellipsoid((.02, 0, .05), (.23, .16, .03), 12, 4, B, "#B07A52")
    for sx, sy, rx, ry in ((1, 1, .1, .06), (1, -1, .1, .06), (-1, 1, .12, .07), (-1, -1, .12, .07)):
        mb.ellipsoid((sx * .29, sy * .18, .028), (rx, ry, .025), 8, 3, B, "#8A5A3A")
    mb.ellipsoid((.36, 0, .035), (.09, .08, .03), 8, 3, B, "#7B4C2E")
    mb.tube((-.28, 0, .03), (-.46, .04, .028), [(0, .05, .03), (1, 0, 0)], 6, B, "#7B4C2E")
    for k in range(6):
        a = k * 1.047
        mb.ellipsoid((.27 * math.cos(a), .19 * math.sin(a), .06), (.018, .012, .01), 4, 3, B, "#E3DAC3")
    mb.tube((-.16, -.12, .065), (.12, .14, .065), [(0, .012, .012), (1, .012, .012)], 5, B, "#D9CDB0")


def boar_tusk(mb):
    for y, ln, col in ((.1, 1.0, "#EFE6D0"), (-.1, .82, "#E3DAC3")):
        n = 7
        prev = None
        for i in range(n + 1):
            a = i / n * 1.5
            p = (-.2 * ln + .34 * ln * math.sin(a), y, .05 + .2 * ln * (1 - math.cos(a)))
            if prev:
                r0, r1 = .055 * (1 - (i - 1) / n) + .006, .055 * (1 - i / n) + .006
                mb.tube(prev, p, [(0, r0, r0), (1, r1, r1)], 7, B, col)
            prev = p
        mb.ellipsoid((-.2 * ln, y, .05), (.06, .06, .06), 7, 3, B, "#8A7358")
    mb.ellipsoid((-.2, 0, .04), (.05, .1, .035), 7, 3, B, "#7B6446")


def bandit_cloth(mb):
    for i, col in enumerate(("#A6402F", "#7E2F23", "#C0583F")):
        mb.box((0, 0, .03 + i * .06), (.46 - i * .04, .36, .055), col, yaw=i * 14 - 10)
    mb.tube((-.26, -.2, .22), (.26, .2, .22), [(0, .03, .03), (1, .03, .03)], 6, B, "#3A2A20")
    mb.box((.02, 0, .22), (.1, .08, .045), "#D9A441", taper=.008, yaw=20)
    mb.box((.02, 0, .225), (.05, .04, .045), "#7E2F23", yaw=20)
    mb.tube((.1, .12, .185), (.3, .02, .02), [(0, .02, .018), (1, .028, .02)], 6, B, "#7E2F23")
    mb.tube((.24, .13, .19), (.34, .05, .02), [(0, .018, .016), (1, .026, .02)], 6, B, "#A6402F")


def quest_skeleton_charm(mb):
    for sgn in (-1, 1):
        mb.tube((-.2, sgn * .1, .05), (.2, -sgn * .1, .05), [(0, .035, .035), (.1, .028, .028), (.9, .028, .028),
                                                           (1, .035, .035)], 8, B, "#E3DAC3")
        for e in (-1, 1):
            for off in (-.035, .035):
                mb.ellipsoid((e * .21, -e * sgn * .1 + off, .05), (.05, .05, .05), 6, 3, B, "#E3DAC3")
    mb.ellipsoid((0, 0, .1), (.1, .11, .09), 10, 5, B, "#EFE6D0")
    mb.ellipsoid((0, -.02, .04), (.06, .07, .04), 8, 3, B, "#E3DAC3")
    for s in (-1, 1):
        mb.ellipsoid((s * .036, -.09, .12), (.026, .02, .03), 6, 3, B, "#1A1612")
    mb.ellipsoid((0, -.1, .09), (.014, .012, .02), 4, 3, B, "#1A1612")
    mb.ellipsoid((0, .0, .2), (.045, .03, .055), 8, 4, B, "glow_violet")
    _cord(mb, [(-.12, .06, .12), (-.1, .13, .06), (0, .17, .03), (.1, .13, .06), (.12, .06, .12)], .011, "#4A2B19")


def loot_bag(mb):
    mb.tube((0, 0, 0), (0, 0, .42), [(0, 0, 0), (.1, .17, .15), (.4, .27, .24), (.7, .19, .17), (.82, .09, .08),
                                    (.9, .13, .12), (1, .1, .09)], 12, B,
            [(.5, "#8A5A34"), (.84, "#7B4A2A"), (1, "#6A3F22")], 1)
    mb.tube((0, 0, .31), (0, 0, .34), [(0, .1, .095), (1, .1, .095)], 12, B, "#E3DAC3")
    mb.tube((0, 0, .39), (0, 0, .43), [(0, .1, .09), (1, .08, .07)], 12, B, "#5A3720")
    for sx in (-1, 1):
        mb.tube((sx * .06, -.09, .3), (sx * .1, -.12, .2), [(0, .016, .014), (1, .011, .01)], 5, B, "#E3DAC3")
    mb.ellipsoid((0, -.1, .31), (.04, .03, .035), 6, 3, B, "#E3DAC3")
    for k in range(4):
        mb.tube((.01 + k * .005, .08, .11 + k * .06), (.02 + k * .005, .17, .13 + k * .06),
                [(0, .01, .01), (1, .01, .01)], 4, B, "#C9B8A0")
    mb.ellipsoid((0, .08, .2), (.05, .014, .06), 6, 3, B, "#5A3720")
    for dx, dy, z in ((.1, -.22, 0), (.22, -.06, 0), (.08, -.3, 0)):
        _coin(mb, dx, dy, .02 + z, .06, .1, .1, "#D9A441")
    _coin(mb, .02, -.06, .43, .06, .5, .2, "#F0C766")
    _coin(mb, -.05, .0, .44, .055, -.4, .3, "#D9A441")


def gold_pile(mb):
    mb.ellipsoid((0, 0, 0), (.27, .23, .27), 12, 5, B, "#D9A441")
    for i in range(13):
        a = i * 2.4
        rr = .03 + .2 * ((i * 0.618) % 1.0) ** .8
        z = .03 + .26 * max(0.0, 1 - (rr / .29) ** 2) ** .5
        _coin(mb, rr * math.cos(a), rr * .88 * math.sin(a), z, .075, math.cos(a) * rr * 2.2, math.sin(a) * rr * 2.2,
              ("#D9A441", "#F0C766", "#B8862F")[i % 3])
    mb.ellipsoid((.06, .02, .31), (.04, .04, .045), 6, 4, B, "#A82626")
    mb.ellipsoid((-.1, -.06, .26), (.032, .032, .04), 6, 4, B, "#3D78C8")
    mb.tube((-.2, .13, .06), (-.2, .13, .21), [(0, .04, .04), (.3, .014, .014), (.6, .02, .02), (1, .046, .046)], 8, B,
            "#F0C766")


BUILDERS = {
    "prop_loot_bag": loot_bag, "prop_gold_pile": gold_pile,
    "material_enhance_shard": enhance_shard, "material_arcane_dust": arcane_dust,
    "material_bone_dust": bone_dust, "material_wolf_pelt": wolf_pelt,
    "material_bandit_cloth": bandit_cloth, "material_raw_hide": raw_hide,
    "material_boar_tusk": boar_tusk, "quest_skeleton_charm": quest_skeleton_charm,
}


SCALE = {"prop_loot_bag": 1.3, "prop_gold_pile": 1.4, "quest_skeleton_charm": 1.5}


def build(name: str) -> None:
    c.reset_scene()
    mb = c.MeshBuilder()
    BUILDERS[name](mb)
    k = SCALE.get(name, 1.6)
    for v in mb.bm.verts:
        v.co *= k
    c.finish_static(mb, name, 512, wear="loot", pbr="lite", emissive=True)
