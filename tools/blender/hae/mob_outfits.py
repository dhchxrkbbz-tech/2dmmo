"""Humanoid mob outfits on the human rig (ART-010): registered into npc.OUTFITS, built through npc.build_npc."""
import math

from hae import armor as a
from hae import humanoid as h
from hae import npc


def _hand_c(s):
    w, t = h.hand_p(s)
    return tuple((p + q) / 2 for p, q in zip(w, t))


def _dagger(mb, side, s, blade="#B9BEC6"):
    gx, _, gz = _hand_c(s)
    b = [(0, f"{side}Hand")]
    mb.tube((gx, 0, gz - .07), (gx, 0, gz + .07), [(0, .02, .02), (1, .022, .022)], 8, b, "#3A2A1C")
    mb.box((gx, 0, gz + .085), (.015, .09, .02), "#6B6F76")
    mb.tube((gx, 0, gz + .095), (gx, 0, gz + .36), [(0, .012, .04), (.6, .008, .032), (1, 0, 0)], 6, b, blade)


def _hood(mb, col, t0=.2):
    a._dome(mb, .03, t0, col)
    mb.tube((0, 0, 1.49), (0, 0, 1.62), [(0, .2, .17), (.5, .16, .14), (1, .11, .1)], 16,
            [(0, "UpperChest"), (1, "Neck")], col)


def _cutthroat(mb, cfg):
    lea, dk = "#4A3A2A", "#2E2118"
    a.torso(mb, .97, 1.57, .016, [(1.06, lea), (1.6, "#5A4630")])
    a.torso(mb, .99, 1.07, .03, [(1.07, dk)], n=22)
    for side, s in a.SIDES:
        a.shoulder_cap(mb, side, s, lea)
    a.tassets(mb, .66, .026, lea, dk, .02)
    _hood(mb, "#2F2A25")
    mb.ellipsoid((0, -.048, 1.648), (.108, .092, .058), 12, 5, [(0, "Head")], "#2C2A30")
    a.gloves(mb, "leather")
    _dagger(mb, "Right", -1)
    _dagger(mb, "Left", 1)


def _chieftain(mb, cfg):
    lea, dk, fur, fur2 = "#4F3622", "#2E2118", "#7A6A55", "#A39880"
    a.torso(mb, .97, 1.57, .02, [(1.06, lea), (1.6, "#5E4228")])
    a.torso(mb, .98, 1.1, .036, [(1.1, dk)], n=22)
    mb.box((0, -.2, 1.04), (.1, .03, .08), "#D9A441")
    for side, s in a.SIDES:
        a.sleeve(mb, side, s, .68, 1.0, .018, [(1, "#6B6F76")])
        a.pauldron(mb, side, s, (.22, .2, .19), 0, -.02, "#6B4A2A", dk)
        mb.ellipsoid((s * .25, 0, 1.56), (.21, .19, .1), 14, 6, [(0, f"{side}UpperArm")], fur)
        for k in (-1, 1):
            mb.tube((s * .3, k * .16, 1.62), (s * .34, k * .2, 1.8), [(0, .05, .05), (1, 0, 0)], 6,
                    [(0, f"{side}UpperArm")], "#B9B09A")
    mb.tube((0, 0, 1.5), (0, 0, 1.62), [(0, .24, .21), (.5, .2, .17), (1, .13, .12)], 18,
            [(0, "UpperChest"), (1, "Neck")], [(.6, fur2), (1, fur)])
    a.tassets(mb, .56, .03, "#5E4228", dk, .03)
    a.gloves(mb, "leather")
    a._dome(mb, .028, .3, "#6B6F76")
    for s in (1, -1):
        mb.tube((s * .14, 0, 1.8), (s * .3, 0, 2.0), [(0, .04, .04), (1, 0, 0)], 8, [(0, "Head")], "#D8CDB0")
    gx = _hand_c(-1)[0]
    rh = [(0, "RightHand")]
    mb.tube((gx, 0, .72), (gx, 0, 1.78), [(0, .024, .024), (1, .022, .022)], 8, rh, "#6B4A2A")
    mb.box((gx, -.13, 1.6), (.026, .26, .24), "#8A8F99")
    mb.box((gx, .09, 1.62), (.03, .1, .07), "#6B6F76")
    mb.tube((gx, 0, 1.78), (gx, 0, 1.86), [(0, .02, .02), (1, 0, 0)], 6, rh, "#6B6F76")


def _cultist(mb, cfg):
    npc._robe(mb, cfg)
    v = "glow_violet"
    ch = [(0, "Chest")]
    mb.tube((0, -.176, 1.28), (0, -.19, 1.28), [(0, .125, .125), (1, .125, .125)], 18, ch, v)
    mb.tube((0, -.186, 1.28), (0, -.2, 1.28), [(0, .095, .095), (1, .095, .095)], 18, ch, "#15101C")
    mb.ellipsoid((0, -.2, 1.28), (.062, .012, .062), 10, 5, ch, v)
    for s in (1, -1):
        mb.ellipsoid((s * .045, -.116, 1.722), (.03, .02, .02), 8, 4, [(0, "Head")], v)
    gx, _, gz = _hand_c(-1)
    mb.ellipsoid((gx, -.02, gz + .02), (.075, .075, .075), 10, 5, [(0, "RightHand")], v)


def _gsword(mb, gx):
    rh = [(0, "RightHand")]
    mb.ellipsoid((gx, 0, .86), (.035, .035, .03), 8, 4, rh, "#5A3A22")
    mb.tube((gx, 0, .87), (gx, 0, 1.08), [(0, .022, .022), (1, .022, .022)], 8, rh, "#2E2118")
    mb.box((gx, 0, 1.1), (.04, .34, .04), "#4B4F5C")
    mb.tube((gx, 0, 1.12), (gx, 0, 2.05), [(0, .05, .012), (.12, .075, .014), (.8, .07, .012), (1, 0, 0)], 4, rh,
            [(.06, "#4B4F5C"), (1, "#9AA0A6")])


def _knight(mb, cfg):
    plate, dk, rust, tab = "#5E5A52", "#3C3A38", "#7A4A2A", "#2A2430"
    a.torso(mb, .92, 1.57, .026, [(1.6, plate)], flare=lambda z: .035 * max(0.0, (1.1 - z) / .18))
    t_top = (.97 - .42) / .89
    for side, s in a.SIDES:
        a.sleeve(mb, side, s, 0.0, .66, .028, [(1, plate)])
        a.sleeve(mb, side, s, .62, 1.0, .026, [(.9, dk), (1, plate)])
        a.pauldron(mb, side, s, (.26, .22, .2), 0, -.02, dk, rust)
        for k in (-1, 0, 1):
            mb.tube((s * (.25 + k * .06), k * .08, 1.66), (s * (.27 + k * .08), k * .1, 1.84),
                    [(0, .03, .03), (1, 0, 0)], 6, [(0, f"{side}UpperArm")], plate)
        a.shell(mb, h.hand_p(s), h.HAND_ROWS, 0.0, 1.0, .024, [(0, f"{side}Hand")], plate, 12)
        a.shell(mb, h.leg_p(s), h.LEG_ROWS, t_top, 1.0, .024, h.leg_bones(side), plate, 14)
        a.shell(mb, h.leg_p(s), h.LEG_ROWS, t_top, t_top + .07, .036, h.leg_bones(side), rust, 14)
        a.shell(mb, h.foot_p(s), h.FOOT_ROWS, 0.0, 1.0, .028, h.foot_bones(side), dk, 12)
    a.torso(mb, .99, 1.07, .045, [(1.07, "#3A2A1A")], n=22)
    for y in (-.19, .19):
        mb.tube((0, y, 1.0), (0, y, .45), [(0, .13, .016), (.5, .15, .016), (1, .12, .016)], 12,
                [(0, "Hips"), (1, "Hips")], tab)
    a.tassets(mb, .6, .034, plate, dk, .03)
    hd = [(0, "Head")]
    mb.tube(*a.FULL_HELM_P, a.FULL_HELM_ROWS, 20, hd, [(.3, plate), (1.0, dk)], 1)
    mb.tube((0, .02, 1.72), (0, .02, 1.75), [(0, .224, .245), (1, .224, .245)], 20, hd, rust)
    mb.box((0, -.232, 1.705), (.2, .03, .035), "darkest")
    for s in (1, -1):
        mb.ellipsoid((s * .055, -.246, 1.705), (.045, .014, .022), 8, 4, hd, "glow_cyan")
        mb.tube((s * .15, 0, 1.9), (s * .28, 0, 2.12), [(0, .035, .035), (1, 0, 0)], 6, hd, "#C9BFA5")
    _gsword(mb, _hand_c(-1)[0])


def _cinder(mb, cfg):
    a.torso(mb, .97, 1.55, .014, [(1.06, "#2B2420"), (1.6, "#3A2F2B")])
    a.torso(mb, .99, 1.07, .026, [(1.07, "#1E1A22")], n=20)
    a.tassets(mb, .7, .024, "#2B2420", "#1E1A22", .03)
    for side, s in a.SIDES:
        a.shoulder_cap(mb, side, s, "#3A2F2B")
    rows = [(1.0, .05), (1.1, -.07), (1.2, .08), (1.3, -.05), (1.4, .06), (1.15, .13), (1.35, -.12), (1.25, .14),
            (1.05, -.13), (1.45, .02)]
    for i, (z, x) in enumerate(rows):
        px, py, pz = a.torso_front(z, x, .006)
        mb.ellipsoid((px, py - .004, pz), (.02, .016, .045 + .012 * (i % 3)), 8, 4,
                     [(0, "Chest" if z > 1.1 else "Spine")], "glow_red" if i % 3 else "glow_amber")
    for side, s in a.SIDES:
        sh, wr = h.arm_p(s)
        for k, t in enumerate((.28, .5, .75)):
            p = [x + (y - x) * t for x, y in zip(sh, wr)]
            mb.ellipsoid((p[0], -.058, p[2]), (.022, .02, .042), 8, 4,
                         [(0, f"{side}UpperArm" if t < .5 else f"{side}LowerArm")], "glow_amber" if k % 2 else "glow_red")
        for z in (.8, .45):
            mb.ellipsoid((s * h.leg_x(z), -.118 if z > .6 else -.098, z), (.022, .022, .042), 8, 4,
                         [(0, f"{side}UpperLeg" if z > .5 else f"{side}LowerLeg")], "glow_red")
    for s in (1, -1):
        mb.ellipsoid((s * .045, -.118, 1.725), (.03, .016, .018), 8, 4, [(0, "Head")], "glow_amber")
    for k in range(5):
        ang = math.radians(-70 + k * 35)
        mb.tube((.1 * math.sin(ang), -.09 * math.cos(ang), 1.83), (.15 * math.sin(ang), -.12 * math.cos(ang), 1.97),
                [(0, .025, .025), (.7, .014, .014), (1, 0, 0)], 6, [(0, "Head")], [(.55, "#3A2A24"), (1, "glow_amber")])


npc.OUTFITS["mob_bandit_cutthroat"] = dict(tunic="#4B4A40", pants="#3A3630", boot="#2E2118", sleeve_cut=.95, cuff=None,
                                           fn=_cutthroat, wear=("wild", {"moss": .1}))
npc.OUTFITS["mob_bandit_chieftain"] = dict(tunic="#5A4630", pants="#3A2E22", boot="#2E2118", sleeve_cut=.6, cuff=None,
                                           fn=_chieftain, wear=("wild", {"moss": .1}))
npc.OUTFITS["mob_cultist_acolyte"] = dict(tunic="#47355F", pants="#2E2342", boot="#1E1628", sleeve_cut=.0, cuff=None,
                                          fn=_cultist, robe="#47355F", robe2="#5E4580", trim="#9560C8",
                                          sash="#15101C", hem=.06, wear=("ruin", {"moss": 0.0}))
npc.OUTFITS["mob_grave_knight"] = dict(tunic="#5E5A52", pants="#3C3A38", boot="#3C3A38", sleeve_cut=.0, cuff=None,
                                       fn=_knight, wear=("ruin", {"moss": .2, "rust": .4}))
npc.OUTFITS["mob_ashen_cinder"] = dict(tunic="#2B2420", pants="#241E1C", boot="#1E1A22", sleeve_cut=.45, cuff=None,
                                       fn=_cinder, wear=("ruin", {"moss": 0.0, "stain": .6}))
