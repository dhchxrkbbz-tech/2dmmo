"""Ground-loot shapes (0.4-0.6 m footprint, origin at ground centre, z up) shared by the loot prop scripts."""
import math

from hae import common as c

B = [(0, "root")]


def _tube(mb, p0, p1, r, n, color):
    mb.tube(p0, p1, [(0, r, r), (1, r, r)], n, B, color)


def _coin_stack(mb, x, y, count, r, colors):
    for i in range(count):
        z = i * 0.028
        _tube(mb, (x, y, z), (x, y, z + 0.026), r, 10, colors[i % len(colors)])


def enhance_shard(mb):
    _tube(mb, (0, 0, 0), (0, 0, 0.04), 0.2, 10, "#4B4F5C")
    for dx, dy, h, tilt, col in ((0, 0, .46, 0, "#6FD3E8"), (-.13, .04, .3, -.35, "#4BA7C4"),
                                 (.12, -.05, .26, .4, "#8FE6F5"), (.03, .13, .2, .2, "#4BA7C4")):
        mb.tube((dx, dy, .03), (dx + tilt * h, dy, .03 + h), [(0, .075, .06), (.55, .085, .07), (1, 0, 0)], 6, B, col)


def arcane_dust(mb):
    mb.ellipsoid((0, 0, .02), (.24, .2, .08), 12, 5, B, "#7E4FC9")
    mb.ellipsoid((0, -.02, .05), (.16, .13, .1), 12, 5, B, "#A67BEA")
    mb.ellipsoid((0, 0, .1), (.09, .08, .1), 10, 5, B, "#C7A6F5")
    for dx, dy, dz in ((-.14, .02, .1), (.08, .05, .2), (.15, -.05, .08), (-.03, -.08, .13), (0, .1, .12)):
        mb.tube((dx, dy, dz - .03), (dx, dy, dz + .07), [(0, .03, .03), (.5, .036, .036), (1, 0, 0)], 4, B, "#E8D7FF")


def bone_dust(mb):
    mb.ellipsoid((0, 0, .02), (.24, .2, .08), 12, 5, B, "#C9BFA6")
    mb.ellipsoid((0, -.02, .05), (.16, .13, .1), 12, 5, B, "#E3DAC3")
    mb.ellipsoid((0, 0, .1), (.09, .08, .1), 10, 5, B, "#EFE6D0")
    mb.tube((-.1, -.1, .1), (.12, -.08, .12), [(0, .03, .03), (1, .03, .03)], 8, B, "#F4EAD5")
    mb.ellipsoid((.14, .06, .1), (.045, .045, .045), 8, 4, B, "#F4EAD5")


def wolf_pelt(mb):
    mb.ellipsoid((0, 0, .03), (.3, .2, .04), 14, 5, B, "#8A8F99")
    mb.ellipsoid((0, 0, .06), (.22, .14, .035), 12, 4, B, "#B4B9C2")
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.ellipsoid((sx * .27, sy * .13, .03), (.08, .055, .03), 8, 3, B, "#8A8F99")
    mb.ellipsoid((.3, 0, .035), (.1, .08, .035), 8, 4, B, "#6B6F78")
    mb.tube((-.28, 0, .035), (-.46, .04, .03), [(0, .06, .03), (1, 0, 0)], 6, B, "#6B6F78")


def bandit_cloth(mb):
    for i, col in enumerate(("#A6402F", "#7E2F23", "#C0583F")):
        mb.box((0, 0, .03 + i * .06), (.46 - i * .04, .36, .055), col, yaw=i * 14 - 10)


def quest_skeleton_charm(mb):
    mb.tube((-.2, 0, .05), (.2, 0, .05), [(0, .045, .045), (1, .045, .045)], 8, B, "#E3DAC3")
    for sx in (-1, 1):
        for off in (-.045, .045):
            mb.ellipsoid((sx * .21, off, .05), (.055, .055, .055), 8, 4, B, "#E3DAC3")
    mb.tube((-.12, .1, .02), (.12, .1, .02), [(0, .015, .015), (1, .015, .015)], 5, B, "leather")
    mb.ellipsoid((0, -.07, .07), (.06, .04, .06), 8, 4, B, "#7E4FC9")


def loot_bag(mb):
    mb.tube((0, 0, 0), (0, 0, .4), [(0, 0, 0), (.1, .17, .15), (.42, .27, .24), (.72, .17, .15),
                                    (.84, .075, .07), (.9, .12, .11), (1, 0, 0)], 14, B,
            [(.5, "#8A5A34"), (.84, "#7B4A2A"), (1, "#6A3F22")], 2)
    mb.tube((0, 0, .31), (0, 0, .34), [(0, .095, .09), (1, .095, .09)], 12, B, "#E3DAC3")
    mb.ellipsoid((.09, -.08, .3), (.04, .03, .04), 6, 3, B, "#E3DAC3")
    for dx, dy in ((.1, -.2), (.2, -.05)):
        _tube(mb, (dx, dy, 0), (dx, dy, .022), .06, 10, "#D9A441")


def gold_pile(mb):
    mb.ellipsoid((0, 0, 0), (.27, .24, .1), 14, 5, B, "#B8862F")
    _coin_stack(mb, 0, 0, 5, .09, ("#D9A441", "#F0C766"))
    _coin_stack(mb, -.13, -.06, 3, .085, ("#F0C766", "#D9A441"))
    _coin_stack(mb, .14, -.04, 4, .085, ("#D9A441", "#B8862F"))
    _coin_stack(mb, .04, .15, 2, .085, ("#F0C766", "#D9A441"))
    for k in range(6):
        a = k * math.pi / 3 + .3
        _tube(mb, (.3 * math.cos(a), .27 * math.sin(a), 0), (.3 * math.cos(a), .27 * math.sin(a), .02), .06, 8, "#F0C766")


BUILDERS = {
    "prop_loot_bag": loot_bag, "prop_gold_pile": gold_pile,
    "material_enhance_shard": enhance_shard, "material_arcane_dust": arcane_dust,
    "material_bone_dust": bone_dust, "material_wolf_pelt": wolf_pelt,
    "material_bandit_cloth": bandit_cloth, "quest_skeleton_charm": quest_skeleton_charm,
}


SCALE = {"prop_loot_bag": 1.3, "prop_gold_pile": 1.4, "quest_skeleton_charm": 1.5}


def build(name: str) -> None:
    c.reset_scene()
    mb = c.MeshBuilder()
    BUILDERS[name](mb)
    k = SCALE.get(name, 1.6)
    for v in mb.bm.verts:
        v.co *= k
    c.finish_static(mb, name, 512, wear="loot", pbr="lite")
