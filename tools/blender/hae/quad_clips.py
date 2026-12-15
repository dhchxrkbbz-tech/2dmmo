"""Clip definitions per species for hae/quadruped.py: locomotion gaits, idle loops and keyed actions.

Keyed actions are lists of (frame, pose dict); see quadruped.KEYS and the leg keys fl/fr/hl/hr + _s/_z/_p/_t (IK target
offset, paw/toe curl), `follow_f` / `follow_h` (legs move with the body shift hs) and `<leg>_fk` (direct joint angles).
"""
import math

from hae import quadruped as q

W2 = 2 * math.pi


def _bump(f, a, b):
    """0..1..0 hump between frames a and b."""
    return math.sin(math.pi * min(max((f - a) / (b - a), 0.0), 1.0)) if a < f < b else 0.0


def _gait(sp_name, kind):
    """Gait tables: lateral-sequence walk, gallop for wolf / deer / boar run, hop for the rabbit."""
    base = dict(T=24, phase=dict(HL=0, FL=.25, HR=.5, FR=.75), duty=(.66, .66), stride=(.5, .52), lift=(.07, .09),
                hz0=-.004, bounce=.006, bn=2, bphase=0, pitch=1.5, pphase=0, spine=2, sphase=0, yaw=4, roll=2, tail=-8,
                tail_yaw=14, jaw=3, ears=-4)
    gallop = dict(T=14, phase=dict(HR=0, HL=.1, FL=.5, FR=.6), duty=(.3, .3), stride=(.6, .68), lift=(.17, .2), hz0=-.05,
                  bounce=.05, bn=2, bphase=.45, pitch=8, pphase=.7, spine=8, sphase=.95, hs_amp=.03, yaw=2, roll=2,
                  tail=-20, tail_yaw=6, jaw=8, ears=-20, curl=35)
    table = {
        ("wolf", "walk"): base,
        ("wolf", "run"): gallop,
        ("deer", "walk"): dict(base, T=28, stride=(.5, .54), lift=(.12, .11), pitch=1.5, spine=1.5, head_up=-4, tail=4, ears=4),
        ("deer", "run"): dict(gallop, T=15, stride=(.66, .74), lift=(.24, .26), hz0=-.06, bounce=.085, pitch=9, spine=7,
                              neck=.5, head_up=-6, tail=24, tail_yaw=3, jaw=0, ears=6, curl=45),
        ("boar", "walk"): dict(base, T=26, stride=(.38, .4), lift=(.06, .07), bounce=.008, pitch=2, spine=2.5, head_dn=8,
                               tail=10, ears=0),
        ("boar", "run"): dict(gallop, T=14, stride=(.42, .46), lift=(.12, .14), hz0=-.04, bounce=.035, pitch=6, spine=6,
                              hs_amp=.02, head_dn=10, tail=30, jaw=4, ears=-8),
        ("rabbit", "walk"): dict(base, T=20, phase=dict(HL=0, FL=.5, HR=.1, FR=.6), duty=(.5, .5), stride=(.16, .16),
                                 lift=(.05, .06), bounce=.012, pitch=4, spine=7, sphase=.25, tail=0, tail_yaw=3, ears=2),
        ("rabbit", "run"): dict(T=15, phase=dict(HL=0, HR=0, FL=.55, FR=.58), duty=(.25, .3), stride=(.18, .3),
                                lift=(.13, .16), hz0=-.01, bounce=0, bn=1, bphase=0, pitch=12, pphase=.3, spine=10,
                                sphase=.45, tail=0, tail_yaw=2, jaw=0, ears=-32, curl=40),
    }
    return table[(sp_name, kind)]


def _run(sp_name, f):
    p = q.cycle(_gait(sp_name, "run"), f)
    if sp_name == "rabbit":
        t = f / 15
        p["hz"] = -.02 + .13 * _bump(t, .3, .6) - .02 * math.cos(W2 * t)
        p["hs"] = .05 * math.cos(W2 * (t - .55))
    return p


def idle(sp_name, f, n=90):
    w = W2 * f / n
    br = math.sin(2 * w)
    p = dict(chest=1.4 * br, spine=.7 * br, hz=.004 * br - .002, neck=2 * math.sin(w + 1), head=2.5 * math.sin(w + 2),
             neck_yaw=5 * math.sin(w), head_yaw=4 * math.sin(w + .7), tail=-8 + 3 * br, tail_yaw=12 * math.sin(w + .5),
             jaw=2 + 1.5 * br)
    flick = _bump(f, 38, 46)
    p["ear_l"] = -16 * flick + 2 * math.sin(w + 1)
    p["ear_r"] = -10 * _bump(f, 58, 64) + 2 * math.sin(w)
    p["ear_tilt"] = 6 * flick
    if sp_name == "deer":
        p.update(neck=-5 + 2 * math.sin(w + 1), head=-4 + 2.5 * math.sin(w + 2), tail=14 * _bump(f, 60, 70), tail_yaw=6 * math.sin(w),
                 jaw=1 + 3 * _bump(f, 20, 40) * math.sin(W2 * f / 5), neck_yaw=8 * math.sin(w), hz=.003 * br)
    elif sp_name == "rabbit":
        tw = _bump(f, 10, 50)
        p.update(jaw=1 + 3.5 * tw * (math.sin(W2 * f / 4) > 0), head=-3 * tw + 2 * math.sin(w + 2), neck=-2 * tw,
                 tail=0, tail_yaw=0, neck_yaw=6 * math.sin(w), ear_l=-6 * flick + 3 * math.sin(w), ear_r=3 * math.sin(w + 1.5),
                 chest=2.2 * br, spine=1.2 * br, hz=.003 * br)
    elif sp_name == "boar":
        p.update(neck=6 + 2 * math.sin(w + 1), head=10 + 3 * math.sin(w + 2), tail=14 + 8 * math.sin(2 * w), tail_yaw=10 * math.sin(2 * w),
                 jaw=2 + 3 * _bump(f, 50, 75) * math.sin(W2 * f / 6), ear_l=-8 * flick, ear_r=-8 * _bump(f, 62, 70))
    return p


def _keyed(keys):
    return lambda f: q.sample_keys(keys, f)


def _wolf(name):
    f_ = dict(follow_f=1)
    return {
        "attack": (18, _keyed([
            (0, {}), (3, dict(hs=-.05, hz=-.05, pitch=-5, neck=-12, head=-8, jaw=14, tail=-14, hl_p=0)),
            (6, dict(f_, hs=.3, hz=-.04, pitch=7, spine=6, neck=18, head=20, jaw=44, fl_s=.22, fl_z=.14, fr_s=.17, fr_z=.1,
                     tail=-22, ear_l=-30, ear_r=-30)),
            (8, dict(f_, hs=.32, hz=-.05, pitch=8, spine=6, neck=22, head=24, jaw=2, fl_s=.18, fl_z=.08, fr_s=.14, fr_z=.05,
                     tail=-22, ear_l=-30, ear_r=-30)),
            (12, dict(f_, hs=.2, hz=-.03, neck=16, head=14, head_yaw=16, neck_yaw=10, jaw=10, tail=-16, ear_l=-20, ear_r=-20)),
            (18, {})])),
        "attack_2": (14, _keyed([
            (0, {}), (3, dict(hs=.05, pitch=-3, neck=-8, head=-6, jaw=20, ear_l=-26, ear_r=-26)),
            (5, dict(f_, hs=.2, hz=-.02, pitch=4, neck=14, head=14, jaw=2, fl_z=.05, tail=-18, ear_l=-26, ear_r=-26)),
            (8, dict(f_, hs=.06, neck=-4, head=-4, jaw=34, ear_l=-26, ear_r=-26)),
            (10, dict(f_, hs=.22, hz=-.02, pitch=5, neck=16, head=16, jaw=0, fr_z=.05, tail=-18, ear_l=-26, ear_r=-26)),
            (14, {})])),
        "pounce": (30, _keyed([
            (0, {}), (6, dict(hs=-.06, hz=-.15, pitch=-4, neck=14, head=10, jaw=8, tail=-8, ear_l=-30, ear_r=-30)),
            (9, dict(follow_f=1, hs=.3, hz=.16, pitch=-14, neck=-8, head=-6, jaw=24, fl_s=.28, fl_z=.2, fr_s=.24, fr_z=.18,
                     hl_s=-.2, hl_z=.05, hr_s=-.22, hr_z=.05, tail=-12, ear_l=-30, ear_r=-30)),
            (14, dict(follow_f=1, follow_h=1, hs=.9, hz=.34, pitch=2, neck=10, head=14, jaw=44, fl_s=.34, fl_z=.14, fr_s=.3,
                      fr_z=.12, hl_s=-.1, hl_z=.1, hr_s=-.12, hr_z=.1, hl_p=40, hr_p=40, tail=-24, ear_l=-30, ear_r=-30)),
            (19, dict(follow_f=1, follow_h=1, hs=1.2, hz=.0, pitch=10, neck=18, head=18, jaw=4, fl_s=.34, fl_z=.02, fr_s=.3,
                      fr_z=.0, hl_s=-.2, hl_z=.12, hr_s=-.2, hr_z=.12, tail=-20)),
            (23, dict(follow_f=1, follow_h=1, hs=1.2, hz=-.1, pitch=4, neck=8, head=6, jaw=8)),
            (30, dict(follow_f=1, follow_h=1, hs=1.2))])),
        "howl": (60, _keyed([
            (0, {}), (12, dict(spine=-6, chest=-10, neck=-34, head=-26, jaw=30, hz=.02, tail=12, ear_l=10, ear_r=10)),
            (20, dict(spine=-8, chest=-12, neck=-40, head=-30, jaw=36, hz=.03, tail=14, ear_l=10, ear_r=10)),
            (42, dict(spine=-8, chest=-12, neck=-40, head=-30, jaw=32, hz=.03, tail=14, ear_l=10, ear_r=10)),
            (54, dict(neck=-10, head=-8, jaw=10)), (60, {})])),
        "windup": (12, lambda f: dict(hs=-.04, hz=-.13 + .006 * math.sin(W2 * f / 4), pitch=-3, neck=12, head=8,
                                      jaw=8 + 3 * math.sin(W2 * f / 6), tail=10, ear_l=-30, ear_r=-30, spine=3,
                                      fl_z=.02 * math.sin(W2 * f / 12))),
        "hit": (9, _keyed([(0, {}), (2, dict(hs=-.08, pitch=-6, neck=-14, head=-12, jaw=22, tail=14, ear_l=-30, ear_r=-30)),
                           (5, dict(hs=-.03, neck=-5, head=-4, jaw=8)), (9, {})])),
    }[name]


def _boar(name):
    return {
        "attack": (20, _keyed([
            (0, {}), (4, dict(hs=-.05, hz=-.03, pitch=-4, neck=6, head=24, fl_z=.1, tail=24, ear_l=-10, ear_r=-10)),
            (7, dict(follow_f=1, hs=.22, hz=-.05, pitch=8, neck=24, head=36, jaw=6, fl_s=.1, fl_z=.04, fr_s=.08, tail=30)),
            (10, dict(follow_f=1, hs=.2, hz=-.02, pitch=-4, neck=-10, head=-34, jaw=18, fl_z=.06, tail=30)),
            (14, dict(follow_f=1, hs=.1, neck=0, head=-10, jaw=8)), (20, {})])),
        "attack_2": (18, _keyed([
            (0, {}), (4, dict(hs=-.04, neck=12, head=24, neck_yaw=-18, head_yaw=-22, tail=24)),
            (8, dict(follow_f=1, hs=.18, hz=-.02, pitch=4, neck=14, head=24, neck_yaw=22, head_yaw=26, jaw=8, tail=30)),
            (12, dict(follow_f=1, hs=.12, neck=8, head=14, neck_yaw=-6, head_yaw=-8)), (18, {})])),
        "attack_3": (24, _keyed([
            (0, {}), (5, dict(hs=-.08, hz=-.08, pitch=-6, neck=10, head=26, fl_z=.14, fl_s=-.04, tail=30)),
            (9, dict(follow_f=1, follow_h=1, hs=.5, hz=-.02, pitch=6, neck=20, head=30, fl_s=.2, fl_z=.1, fr_s=.2, fr_z=.1,
                     hl_s=-.12, hr_s=-.12, tail=34)),
            (14, dict(follow_f=1, follow_h=1, hs=.6, hz=-.02, pitch=2, neck=-6, head=-26, jaw=18, tail=34)),
            (24, {})])),
        "windup": (12, lambda f: dict(hs=-.03, hz=-.04, pitch=-2, neck=16, head=22, tail=30, ear_l=-12, ear_r=-12,
                                      fl_z=.1 * max(0, math.sin(W2 * f / 12)), fl_s=-.1 * max(0, math.sin(W2 * f / 12)))),
        "hit": (9, _keyed([(0, {}), (2, dict(hs=-.08, pitch=-6, neck=-12, head=-14, jaw=14, tail=20, ear_l=-14, ear_r=-14)),
                           (5, dict(hs=-.03, neck=-4, head=-4)), (9, {})])),
    }[name]


def _deer(name):
    return {
        "attack": (16, _keyed([
            (0, {}), (4, dict(hs=-.04, hz=-.03, pitch=-5, neck=-6, head=-4, fl_z=.2, fl_s=.02, ear_l=-20, ear_r=-20)),
            (7, dict(follow_f=1, hs=.14, hz=-.02, pitch=6, neck=22, head=28, fl_z=.12, fl_s=.28, fr_z=.06, ear_l=-26, ear_r=-26)),
            (11, dict(follow_f=1, hs=.08, neck=10, head=12, fl_z=.02, fl_s=.1)), (16, {})])),
        "windup": (12, lambda f: dict(hz=-.02, neck=-10, head=-6, ear_l=6, ear_r=6, tail=18, fl_z=.14 * max(0, math.sin(W2 * f / 12)))),
        "hit": (9, _keyed([(0, {}), (2, dict(hs=-.06, pitch=-5, neck=-12, head=-10, tail=20, ear_l=-26, ear_r=-26)),
                           (5, dict(hs=-.02, neck=-4)), (9, {})])),
    }[name]


def _rabbit(name):
    return {
        "attack": (12, _keyed([
            (0, {}), (3, dict(hz=-.04, pitch=-8, neck=-4, hl_z=-.0, ear_l=-30, ear_r=-30)),
            (6, dict(follow_f=1, hs=.1, hz=.07, pitch=8, neck=12, head=10, jaw=18, fl_z=.08, fl_s=.1, hl_z=.1, ear_l=-30, ear_r=-30)),
            (9, dict(follow_f=1, hs=.04, hz=-.01, neck=4, head=4)), (12, {})])),
        "windup": (12, lambda f: dict(hz=-.06, pitch=-8, neck=-6, ear_l=6, ear_r=6, jaw=1.5 * (math.sin(W2 * f / 3) > 0))),
        "hit": (9, _keyed([(0, {}), (2, dict(hs=-.04, hz=.03, pitch=-8, neck=-10, head=-8, ear_l=-30, ear_r=-30)),
                           (5, dict(hs=-.02, neck=-3)), (9, {})])),
    }[name]


LIE = dict(wolf=.14, deer=.17, rabbit=.12, boar=.2)


def _death(sp_name):
    lie = dict(roll=90, hz=-(.7 if sp_name == "wolf" else {"deer": .86, "rabbit": .17, "boar": .4}[sp_name]) + LIE[sp_name],
               hs=0, spine=-3, chest=-4, neck=-8, head=-6, jaw=18, tail=-6, tail_yaw=10, ear_l=-30, ear_r=-30,
               fl_fk=1, fr_fk=1, hl_fk=1, hr_fk=1, fl_a=30, fl_b=40, fl_p=20, fl_t=10, fr_a=-12, fr_b=26, fr_p=8, fr_t=0,
               hl_a=-26, hl_b=-34, hl_p=-20, hl_t=0, hr_a=14, hr_b=-24, hr_p=0, hr_t=0)
    mid = dict(lie, roll=38, hz=lie["hz"] * .35, hs=-.08, neck=-14, head=-12, jaw=26, fl_a=14, fl_b=20, fr_a=-8, fr_b=18,
               hl_a=-10, hl_b=-20, hr_a=6, hr_b=-12)
    start = dict(hs=-.1, pitch=-6, neck=-16, head=-12, jaw=26, tail=12, ear_l=-30, ear_r=-30)
    return (40, _keyed([(0, {}), (4, start), (13, mid), (24, dict(lie, roll=96, hz=lie["hz"] - .01)),
                        (30, lie), (40, dict(lie, jaw=8, tail_yaw=4))]))


def clips(sp_name):
    """[(name, frames, fn, interpolation)] for animate()."""
    out = [("idle", 90, lambda f: idle(sp_name, f), "LINEAR"),
           ("walk", _gait(sp_name, "walk")["T"], lambda f: q.cycle(_gait(sp_name, "walk"), f), "LINEAR"),
           ("run", _gait(sp_name, "run")["T"], lambda f, s=sp_name: _run(s, f), "LINEAR")]
    table = {"wolf": _wolf, "boar": _boar, "deer": _deer, "rabbit": _rabbit}[sp_name]
    names = {"wolf": ("attack", "attack_2", "pounce", "howl", "windup", "hit"),
             "boar": ("attack", "attack_2", "attack_3", "windup", "hit"),
             "deer": ("attack", "windup", "hit"), "rabbit": ("attack", "windup", "hit")}[sp_name]
    for nm in names:
        n, fn = table(nm)
        out.append((nm, n, fn, "LINEAR"))
    if sp_name == "wolf":
        n, fn = table("attack")
        out.append(("bite", n, fn, "LINEAR"))
    n, fn = _death(sp_name)
    out.append(("death", n, fn, "LINEAR"))
    return out
