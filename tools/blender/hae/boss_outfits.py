"""Boss outfits on the human rig (ART-011): registered into npc.OUTFITS, built through npc.build_npc.

Proportions are exaggerated through mesh volume only; the client applies the data `scale` (lich 1.4, warlord 1.5, colossus 2.5).
"""
import math

from hae import armor as a
from hae import humanoid as h
from hae import mob_outfits as mo
from hae import npc

BONE = "#D8CDB0"


def _spikes(mb, z, r, n, length, color, bones, tilt=.5, w=.03):
    for k in range(n):
        ang = 2 * math.pi * k / n
        mb.tube((r * math.cos(ang), r * math.sin(ang) + .01, z),
                (r * (1 + tilt) * math.cos(ang), r * (1 + tilt) * math.sin(ang) + .01, z + length),
                [(0, w, w), (1, 0, 0)], 5, bones, color)


def _lich(mb, cfg):
    npc._robe(mb, cfg)
    v, hd, ch = "glow_violet", [(0, "Head")], [(0, "Chest")]
    mb.tube((0, .01, 1.79), (0, .01, 1.83), [(0, .122, .13), (1, .122, .13)], 20, hd, "#2A2430")
    _spikes(mb, 1.82, .12, 7, .16, "#3A3048", hd, .25, .022)
    for k in range(7):
        ang = 2 * math.pi * k / 7
        mb.ellipsoid((.12 * math.cos(ang), .12 * math.sin(ang) + .01, 1.99), (.016, .016, .02), 6, 3, hd, v)
    for s in (1, -1):
        mb.ellipsoid((s * .04, -.116, 1.722), (.024, .016, .016), 8, 4, hd, v)
    mb.tube((0, -.176, 1.3), (0, -.19, 1.3), [(0, .11, .11), (1, .11, .11)], 18, ch, v)
    mb.tube((0, -.186, 1.3), (0, -.2, 1.3), [(0, .09, .09), (1, .09, .09)], 18, ch, "#15101C")
    mb.ellipsoid((0, -.2, 1.3), (.045, .012, .045), 10, 5, ch, v)
    for side, s in a.SIDES:
        for k in range(3):
            mb.tube((s * (.24 + k * .03), -.01 * k, 1.47 + k * .03), (s * (.3 + k * .06), -.02 * k, 1.66 + k * .1),
                    [(0, .03, .03), (1, 0, 0)], 6, [(0, f"{side}UpperArm")], BONE)
    npc._panel(mb, .25, 1.5, .28, .3, .2, "#1B1626", [(0, "Hips"), (.5, "Spine"), (1, "UpperChest")], .02)
    gx = mo._hand_c(-1)[0]
    rh = [(0, "RightHand")]
    mb.tube((gx, 0, .0), (gx, 0, 2.2), [(0, .022, .022), (.5, .018, .018), (1, .024, .024)], 8, rh, "#2E2430")
    mb.ellipsoid((gx, 0, 2.3), (.06, .07, .07), 10, 5, rh, BONE)
    mb.ellipsoid((gx, -.05, 2.3), (.014, .01, .018), 6, 3, rh, "#15101C")
    for k in range(4):
        ang = k * math.pi / 2 + .4
        mb.tube((gx + .03 * math.cos(ang), .03 * math.sin(ang), 2.34), (gx + .1 * math.cos(ang), .1 * math.sin(ang), 2.52),
                [(0, .014, .014), (1, 0, 0)], 5, rh, "#2E2430")
    mb.ellipsoid((gx, 0, 2.5), (.07, .07, .08), 10, 5, rh, v)


def _warlord(mb, cfg):
    plate, dk, rust, weed, barn = "#608290", "#1E2C34", "#5A5048", "#2F5A3A", "#B8B4A2"
    a.torso(mb, .92, 1.57, .035, [(1.6, plate)], flare=lambda z: .05 * max(0.0, (1.1 - z) / .18))
    t_top = (.97 - .42) / .89
    for side, s in a.SIDES:
        a.sleeve(mb, side, s, 0.0, .66, .04, [(1, plate)])
        a.sleeve(mb, side, s, .62, 1.0, .034, [(.9, dk), (1, plate)])
        a.pauldron(mb, side, s, (.32, .27, .24), 0, -.02, dk, rust)
        a.shell(mb, h.hand_p(s), h.HAND_ROWS, 0.0, 1.0, .03, [(0, f"{side}Hand")], plate, 12)
        a.shell(mb, h.leg_p(s), h.LEG_ROWS, t_top, 1.0, .034, h.leg_bones(side), plate, 14)
        a.shell(mb, h.foot_p(s), h.FOOT_ROWS, 0.0, 1.0, .036, h.foot_bones(side), dk, 12)
        for k in range(4):
            mb.ellipsoid((s * (.26 + k * .03), -.04 + k * .02, 1.72 + k * .02), (.04, .035, .03), 7, 3,
                         [(0, f"{side}UpperArm")], barn)
        for k in range(3):
            x0 = s * (.18 + k * .1)
            mb.tube((x0, .05, 1.52), (x0 + s * .03, .08 + k * .02, .5 - k * .06),
                    [(0, .03, .014), (.5, .045, .014), (1, .02, .01)], 6, [(0, "UpperChest"), (1, "Hips")], weed)
    a.torso(mb, .99, 1.07, .055, [(1.07, "#3A2A1A")], n=22)
    a.tassets(mb, .56, .04, plate, dk, .035)
    for x, z in ((-.1, 1.2), (.12, 1.35), (.05, 1.05), (-.16, 1.4), (.18, 1.15)):
        px, py, pz = a.torso_front(z, x, .03)
        mb.ellipsoid((px, py - .01, pz), (.05, .035, .035), 7, 3, [(0, "Chest")], barn)
    hd = [(0, "Head")]
    mb.tube(*a.FULL_HELM_P, a.FULL_HELM_ROWS, 20, hd, [(.3, plate), (1.0, dk)], 1)
    mb.tube((0, -.1, 1.9), (0, .12, 2.1), [(0, .012, .06), (.5, .012, .09), (1, 0, 0)], 4, hd, weed)
    mb.box((0, -.232, 1.705), (.2, .03, .035), "darkest")
    for s in (1, -1):
        mb.ellipsoid((s * .055, -.246, 1.705), (.045, .014, .022), 8, 4, hd, "glow_cyan")
        mb.tube((s * .18, 0, 1.78), (s * .34, 0, 1.98), [(0, .035, .035), (1, 0, 0)], 6, hd, barn)
    npc._panel(mb, .4, 1.5, .26, .28, .19, "#1E3A2A", [(0, "Hips"), (.5, "Spine"), (1, "UpperChest")], .02)
    gx = mo._hand_c(-1)[0]
    rh = [(0, "RightHand")]
    mb.tube((gx, 0, .0), (gx, 0, 2.35), [(0, .024, .024), (1, .022, .022)], 8, rh, "#4A3A2A")
    mb.box((gx, 0, 2.3), (.03, .3, .045), "#6B6F76")
    for y in (-.15, 0, .15):
        mb.tube((gx, y, 2.3), (gx, y, 2.68 if y == 0 else 2.55), [(0, .02, .016), (.8, .016, .012), (1, 0, 0)], 5, rh,
                [(.2, "#6B6F76"), (1, "#C5CAD3")])
    for k in range(5):
        mb.tube((gx, .03, 1.3 + k * .15), (gx + .05 * (k % 2 * 2 - 1), .12, 1.0 + k * .15),
                [(0, .02, .01), (1, .03, .01)], 5, rh, weed)


def _colossus(mb, cfg):
    ash, ash2, rock = "#2B2420", "#3A2F2B", "#443830"
    a.torso(mb, .92, 1.6, .14, [(1.0, ash), (1.6, ash2)], n=22, flare=lambda z: .08 * max(0.0, (1.15 - z) / .25))
    a.torso(mb, 1.0, 1.1, .17, [(1.1, "#1E1A22")], n=22)
    for side, s in a.SIDES:
        a.sleeve(mb, side, s, 0.0, 1.0, .1, [(.5, ash2), (1, ash)])
        a.shell(mb, h.hand_p(s), h.HAND_ROWS, 0.0, 1.0, .09, [(0, f"{side}Hand")], rock, 12)
        a.shell(mb, h.leg_p(s), h.LEG_ROWS, 0.0, 1.0, .09, h.leg_bones(side), [(.5, ash2), (1, ash)], 14)
        a.shell(mb, h.foot_p(s), h.FOOT_ROWS, 0.0, 1.0, .06, h.foot_bones(side), rock, 12)
        a.pauldron(mb, side, s, (.42, .36, .3), 0, -.02, rock, "glow_amber")
        for k in range(3):
            mb.tube((s * (.3 + k * .1), 0, 1.7 + k * .02), (s * (.36 + k * .14), 0, 2.05 + k * .08),
                    [(0, .06, .06), (1, 0, 0)], 6, [(0, f"{side}UpperArm")], rock)
        sh, wr = h.arm_p(s)
        for k, t in enumerate((.2, .45, .7)):
            p = [x + (y - x) * t for x, y in zip(sh, wr)]
            mb.ellipsoid((p[0], -.17, p[2]), (.018, .02, .05), 8, 4,
                         [(0, f"{side}UpperArm" if t < .5 else f"{side}LowerArm")], "glow_amber" if k % 2 else "glow_red")
        for z in (.82, .45):
            mb.ellipsoid((s * h.leg_x(z), -.2, z), (.02, .02, .06), 8, 4,
                         [(0, f"{side}UpperLeg" if z > .5 else f"{side}LowerLeg")], "glow_red")
    rows = [(1.0, .05), (1.15, -.08), (1.3, .1), (1.4, -.06), (1.2, .16), (1.45, .14), (1.1, -.15), (1.35, -.18)]
    for i, (z, x) in enumerate(rows):
        px, py, pz = a.torso_front(z, x, .14)
        mb.ellipsoid((px, py - .004, pz), (.016, .016, .06 + .01 * (i % 3)), 8, 4, [(0, "Chest" if z > 1.1 else "Spine")],
                     "glow_red" if i % 2 else "glow_amber")
    px, py, pz = a.torso_front(1.3, 0, .14)
    mb.ellipsoid((px, py - .01, pz), (.09, .03, .09), 10, 5, [(0, "Chest")], "glow_amber")
    mb.ellipsoid((px, py - .02, pz), (.05, .02, .05), 8, 4, [(0, "Chest")], "glow_red")
    hd = [(0, "Head")]
    mb.ellipsoid((0, .0, 1.74), (.19, .18, .17), 14, 6, hd, ash)
    mb.box((0, -.17, 1.7), (.28, .06, .05), "darkest")
    for s in (1, -1):
        mb.ellipsoid((s * .07, -.19, 1.71), (.04, .015, .02), 8, 4, hd, "glow_amber")
        mb.tube((s * .14, 0, 1.86), (s * .3, 0, 2.12), [(0, .06, .06), (.6, .045, .04), (1, 0, 0)], 6, hd, rock)
    for k in range(5):
        ang = math.radians(-70 + k * 35)
        mb.tube((.12 * math.sin(ang), .05 * math.cos(ang), 1.88), (.17 * math.sin(ang), .08 * math.cos(ang), 2.08),
                [(0, .03, .03), (.7, .018, .018), (1, 0, 0)], 6, hd, [(.5, "#3A2A24"), (1, "glow_amber")])
    a.tassets(mb, .5, .12, ash, "#1E1A22", .06)


npc.OUTFITS["boss_whisper_lich"] = dict(tunic="#2A2A38", pants="#1F1A2B", boot="#15101C", sleeve_cut=.0, cuff=None, fn=_lich,
                                        robe="#2A2A38", robe2="#3A3560", trim="#5A3F8F", sash="#15101C", hem=.05, hood=False,
                                        wear=("ruin", {"moss": 0.0, "stain": .5}))
npc.OUTFITS["boss_drowned_warlord"] = dict(tunic="#608290", pants="#1E2C34", boot="#1E2C34", sleeve_cut=.0, cuff=None,
                                           fn=_warlord, wear=("ruin", {"moss": .5, "rust": .5}))
npc.OUTFITS["boss_ashen_colossus"] = dict(tunic="#2B2420", pants="#241E1C", boot="#1E1A22", sleeve_cut=.0, cuff=None,
                                          fn=_colossus, wear=("ruin", {"moss": 0.0, "stain": .6}))
