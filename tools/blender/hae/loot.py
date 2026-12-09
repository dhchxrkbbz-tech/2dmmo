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
    """Grey wolf pelt folded into a soft bundle: two furry layers with a rounded fold at the back, a dark saddle on
    top, the head lying over the front fold (ears, muzzle, nose), the bushy tail trailing off one side; a leather tie."""
    grey, grey_d, grey_l, pale, dark = "#77716A", "#4E4943", "#958E84", "#B9B1A2", "#2A2622"
    for z, w, col in ((.035, .2, grey_d), (.1, .19, grey)):
        pts = [(-.24, .0, z), (-.1, .01, z + .01), (.06, -.01, z + .008), (.2, .0, z)]
        wm.sweep(mb, pts, [(w * .9, .03), (w, .035), (w, .035), (w * .92, .03)], 12, col, side=(0, 1, 0))
    mb.tube((-.24, -.19, .068), (-.24, .19, .068), [(0, .05, .05), (1, .05, .05)], 12, B, grey)
    wm.sweep(mb, [(-.2, 0, .138), (0, .005, .142), (.17, 0, .136)], [(.08, .01)] * 3, 8, grey_d, side=(0, 1, 0))
    hd = Vector((.22, .02, .12))
    mb.ellipsoid(tuple(hd), (.08, .075, .045), 10, 5, B, grey)
    mb.ellipsoid(tuple(hd + Vector((.08, 0, -.012))), (.06, .035, .03), 8, 4, B, grey_l)
    mb.ellipsoid(tuple(hd + Vector((.138, 0, -.008))), (.016, .016, .013), 5, 3, B, dark)
    for sy in (-1, 1):
        mb.tube(tuple(hd + Vector((-.03, sy * .045, .02))), tuple(hd + Vector((-.06, sy * .07, .075))),
                [(0, .026, .012), (1, 0, 0)], 4, B, grey_d)
        mb.ellipsoid(tuple(hd + Vector((.05, sy * .032, .02))), (.011, .007, .005), 4, 3, B, dark)
    tail = [(-.2, .17, .09), (-.25, .26, .06), (-.2, .36, .035), (-.12, .42, .025)]
    wm.sweep(mb, tail, [(.04, .03), (.05, .035), (.045, .03), (0, 0)], 8, [grey, grey, grey_d, dark])
    for sy in (-1, 1):
        mb.tube((.12, sy * .2, .03), (.17, sy * .28, .02), [(0, .03, .012), (.7, .025, .01), (1, .02, .01)], 6, B, grey_d)
        mb.ellipsoid((.18, sy * .29, .022), (.025, .02, .012), 6, 3, B, dark)
    wm.sweep(mb, [(-.05, -.215, .02), (-.05, -.2, .135), (-.05, 0, .152), (-.05, .2, .135), (-.05, .215, .02)],
             [(.014, .005)] * 5, 5, "#4A2E1A", side=(1, 0, 0))


def raw_hide(mb):
    """Raw boar hide, flesh side down, half rolled at the rump and tied: bristly brown fur with a dark spine stripe,
    four ragged leg flaps, pale flesh side showing on the roll and the curled edges."""
    fur, fur_d, fur_l, flesh = "#6A4A30", "#4A3222", "#86603E", "#C9A07A"
    body = [(-.3, 0, .02), (-.18, .01, .03), (-.04, 0, .036), (.1, -.01, .03), (.22, 0, .024), (.3, 0, .02)]
    wid = [(.07, .012), (.18, .014), (.2, .016), (.2, .016), (.15, .013), (.06, .01)]
    wm.sweep(mb, body, wid, 12, [fur, fur, fur_l, fur, fur, fur_d], side=(0, 1, 0))
    wm.sweep(mb, [(-.26, 0, .036), (0, 0, .05), (.26, 0, .036)], [(.035, .006)] * 3, 6, fur_d, side=(0, 1, 0))
    for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        x0 = .14 * sx
        pts = [(x0, sy * .15, .026), (x0 + .04 * sx, sy * .26, .02), (x0 + .07 * sx, sy * .33, .014)]
        wm.sweep(mb, pts, [(.07, .01), (.045, .009), (.0, .0)], 6, [fur, fur, fur_d], side=(1, 0, 0))
        mb.ellipsoid((x0 + .07 * sx, sy * .33, .018), (.02, .012, .008), 5, 3, B, flesh)
    for k in range(6):
        a = k * 1.047 + .3
        mb.ellipsoid((.3 * math.cos(a), .2 * math.sin(a), .024), (.03, .02, .008), 5, 3, B, flesh)
    for k in range(9):
        a = k * .7
        x, y = -.3 + .06 * k, (.19 - .02 * abs(k - 4)) * (1 if k % 2 else -1)
        mb.tube((x, y, .03), (x + .015, y * 1.12, .05), [(0, .012, .008), (1, 0, 0)], 4, B, fur_d)
    for t in range(3):
        mb.tube((-.33 + .03 * t, -.17, .065), (-.33 + .03 * t, .17, .065), [(0, .065 - .015 * t, .065 - .015 * t),
                (1, .065 - .015 * t, .065 - .015 * t)], 12, B, flesh if t == 2 else fur)
    for y in (-.1, .1):
        mb.tube((-.31, y, .065), (-.31, y + .016, .065), [(0, .072, .072), (1, .072, .072)], 12, B, "#3A2A1C")
    wm.sweep(mb, [(-.31, .108, .137), (-.2, .14, .05), (-.12, .17, .02)], [(.006, .006)] * 3, 5, "#3A2A1C")


def boar_tusk(mb):
    """Pair of curved boar tusks (triangular-ish section, ivory fading to a dark root) bound with a leather thong."""
    for y, ln, col, tip in ((.07, 1.0, "#E9DFC6", "#F6EFDD"), (-.07, .86, "#DDD1B4", "#EEE5CF")):
        n = 9
        pts, rad, cols = [], [], []
        for i in range(n + 1):
            a = i / n * 1.75
            pts.append((-.22 * ln + .3 * ln * math.sin(a), y + .02 * math.sin(a * 2), .045 + .22 * ln * (1 - math.cos(a))))
            r = .05 * (1 - (i / n) ** 1.3) + .004
            rad.append((r, r * .78))
            cols.append("#7A6448" if i == 0 else "#B9A57E" if i == 1 else col if i < n - 2 else tip)
        wm.sweep(mb, pts, rad, 7, cols)
        mb.ellipsoid((-.22 * ln, y, .045), (.055, .05, .05), 8, 4, B, "#6E5A40")
    for x in (-.2, -.17):
        mb.tube((x, -.12, .06), (x, .12, .06), [(0, .008, .008), (1, .008, .008)], 6, B, "#4A2E1A")
    wm.sweep(mb, [(-.19, .14, .07), (-.15, .2, .03), (-.08, .24, .01)], [(.006, .006)] * 3, 5, "#5A3C24")
    mb.ellipsoid((-.08, .24, .015), (.018, .018, .018), 6, 4, B, "#2F5D8A")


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
    """Heap of gold coins spilling out over the ground: a low coin mound (dark gold under, bright coins on top),
    ~70 tilted coins, two short stacks, a goblet and two cut gems."""
    mb.ellipsoid((0, 0, -.02), (.25, .22, .12), 14, 5, B, [(0.5, "#8A6420"), (1.0, "#B8862F")])
    cols = ("#D9A441", "#F0C766", "#B8862F", "#E3B552")
    for i in range(70):
        a = i * 2.39996
        f = ((i + .5) / 70) ** .5
        rr = .3 * f
        h = .1 * max(0.0, 1 - (rr / .26) ** 2) ** .6 + .012
        tilt = .25 + 1.6 * f
        _coin(mb, rr * math.cos(a), rr * .9 * math.sin(a), h, .034, math.cos(a + 1.1 * (i % 3)) * tilt * .6,
              math.sin(a + .7 * (i % 2)) * tilt * .6, cols[i % 4])
    for (x, y, n) in ((.17, -.12, 5), (-.15, .14, 4)):
        for k in range(n):
            _coin(mb, x + .004 * (k % 2), y, .012 + .02 * k, .033, .0, .0, cols[k % 4])
    mb.tube((-.05, .09, .07), (-.05, .09, .2), [(0, .035, .035), (.2, .012, .012), (.55, .016, .016), (.75, .04, .04),
                                                (1, .05, .05)], 10, B, "#E3B552")
    mb.ellipsoid((.06, -.03, .125), (.03, .03, .035), 6, 4, B, "#A82626")
    mb.ellipsoid((-.12, -.08, .1), (.026, .026, .03), 6, 4, B, "#3D78C8")


BUILDERS = {
    "prop_loot_bag": loot_bag, "prop_gold_pile": gold_pile,
    "material_enhance_shard": enhance_shard, "material_arcane_dust": arcane_dust,
    "material_bone_dust": bone_dust, "material_wolf_pelt": wolf_pelt,
    "material_bandit_cloth": bandit_cloth, "material_raw_hide": raw_hide,
    "material_boar_tusk": boar_tusk, "quest_skeleton_charm": quest_skeleton_charm,
}


WEAR = {"material_wolf_pelt": ("loot", {"nometal": 1})}
SCALE = {"prop_loot_bag": 1.3, "prop_gold_pile": 1.4, "quest_skeleton_charm": 1.5}


def build(name: str) -> None:
    c.reset_scene()
    mb = c.MeshBuilder()
    BUILDERS[name](mb)
    k = SCALE.get(name, 1.6)
    for v in mb.bm.verts:
        v.co *= k
    c.finish_static(mb, name, 512, wear=WEAR.get(name, "loot"), pbr="lite", emissive=True)
