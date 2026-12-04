"""V-002 extended humanoid clip set (30 fps, no root motion). Loops: walk, strafe_left/right, backpedal, block,
sit, idle_2, emote_wave, emote_cheer. One-shots end at the rest pose. Existing names stay in humanoid.animate."""
import math


def _cycle(n, step, fn):
    """n+1 keys over one period; first and last are identical so the loop is seamless."""
    return [(i * step, fn(2 * math.pi * i / n)) for i in range(n + 1)]


def animate_extra(hold, REST):
    # --- locomotion -----------------------------------------------------------------------------
    def walk(p, k=1.0, lean=6):
        sn, cs = math.sin(p), math.cos(p)
        return dict(ll=28 * sn * k, lr=-28 * sn * k, kl=38 * max(0, cs), kr=38 * max(0, -cs),
                    al=(-22 * sn * k + 4, 10), ar=(22 * sn * k + 4, 10), el=22, er=22, lean=lean,
                    twist=7 * sn * k, hz=-0.02 + 0.02 * math.cos(2 * p), head=-3)

    hold("walk", _cycle(16, 2, walk), "LINEAR")
    hold("backpedal", _cycle(16, 2, lambda p: walk(-p, 0.75, -4)), "LINEAR")

    def strafe(p, side):
        a, b = max(0, math.sin(p)), max(0, -math.sin(p))  # a: leading leg phase, b: trailing leg phase
        lead, trail = ("r", "l") if side > 0 else ("l", "r")
        return {"k" + lead: 40 * a, "k" + trail: 40 * b, "s" + lead: 18 * a, "s" + trail: -6 * b,
                "lean": 3, "head": -2, "hz": -0.03 + 0.025 * abs(math.sin(p)), "tilt": -4 * side,
                "al": (10, 14), "ar": (10, 14), "el": 26, "er": 26}

    hold("strafe_right", _cycle(16, 2, lambda p: strafe(p, 1)), "LINEAR")
    hold("strafe_left", _cycle(16, 2, lambda p: strafe(p, -1)), "LINEAR")

    for nm, s in (("turn_left", 1), ("turn_right", -1)):
        hold(nm, [
            (0, dict(REST)),
            (5, dict(REST, yaw=10 * s, twist=-6 * s, kl=42, ll=14, hz=-0.02, lean=3)),
            (10, dict(REST, yaw=18 * s, twist=-10 * s, kl=10, ll=-6, lean=3)),
            (15, dict(REST, yaw=8 * s, twist=-4 * s, kr=40, lr=14, hz=-0.02)),
            (20, dict(REST, yaw=-2 * s, kr=8)),
            (24, dict(REST)),
        ])

    def look(p):
        return dict(al=(2 * math.sin(p), 8), ar=(2 * math.sin(p + 1), 8), el=10, er=10, lean=3 + 2 * math.sin(2 * p),
                    twist=22 * math.sin(p), head=-4 * math.sin(2 * p), hz=0.012 * math.sin(2 * p) - 0.01)

    hold("idle_2", _cycle(12, 10, look), "LINEAR")

    # --- combat ---------------------------------------------------------------------------------
    hold("attack_2", [  # 0.7 s right-to-left horizontal backhand
        (0, dict(REST)),
        (6, dict(ar=(95, -38), er=60, al=(20, 20), el=30, lean=-6, twist=44, head=6, hz=-0.05, ll=10, lr=-14, kr=12)),
        (10, dict(ar=(92, 52), er=12, al=(-12, 24), el=38, lean=22, twist=-42, head=-8, hz=-0.12, hy=-0.08,
                  ll=34, kl=24, lr=-24, kr=10, roll=3)),
        (13, dict(ar=(88, 48), er=14, al=(-8, 22), el=36, lean=20, twist=-38, hz=-0.12, hy=-0.08, ll=32, kl=22, lr=-22)),
        (21, dict(REST)),
    ])
    hold("attack_3", [  # 0.9 s two-hand overhead slam (also mace)
        (0, dict(REST)),
        (8, dict(al=(168, -4), ar=(168, -4), el=70, er=70, lean=-18, head=10, hz=-0.04, ll=-10, lr=14, kr=10)),
        (12, dict(al=(40, 4), ar=(40, 4), el=12, er=12, lean=42, head=-18, hz=-0.2, hy=-0.14, lr=44, kr=40, ll=-30, kl=26)),
        (16, dict(al=(36, 6), ar=(36, 6), el=14, er=14, lean=38, head=-16, hz=-0.2, hy=-0.14, lr=42, kr=38, ll=-28, kl=24)),
        (27, dict(REST)),
    ])
    hold("shoot", [  # 1.0 s bow: raise, draw, hold, release
        (0, dict(REST)),
        (7, dict(al=(82, 0), ar=(62, 0), el=4, er=60, twist=-26, lean=2, ll=-6, lr=8, hz=-0.02)),
        (17, dict(al=(84, 0), ar=(88, -8), el=2, er=124, twist=-30, lean=4, head=-4, ll=-6, lr=8, hz=-0.03)),
        (22, dict(al=(84, 0), ar=(88, -8), el=2, er=126, twist=-30, lean=5, head=-4, ll=-6, lr=8, hz=-0.03)),
        (24, dict(al=(86, 0), ar=(86, 14), el=2, er=30, twist=-26, lean=2, head=-3, ll=-6, lr=8, hz=-0.02)),
        (30, dict(REST)),
    ])

    def block(p):
        return dict(al=(78, -26), ar=(24, 16), el=100, er=70, lean=-3 + math.sin(p), twist=10, head=-3,
                    hz=-0.05 + 0.006 * math.sin(p), ll=-6, lr=10, kr=12)

    hold("block", _cycle(10, 6, block), "LINEAR")
    hold("hit_2", [
        (0, dict(REST)),
        (2, dict(lean=-10, tilt=-14, twist=20, head=-14, al=(25, -14), ar=(40, -20), el=24, er=30, hz=-0.05, hx=0.05, lr=10)),
        (5, dict(lean=-4, tilt=-6, twist=8, head=-6, hz=-0.02, hx=0.02)),
        (9, dict(REST)),
    ])
    hold("hit_heavy", [
        (0, dict(REST)),
        (3, dict(lean=-34, head=-34, al=(55, -30), ar=(55, -30), el=36, er=36, hz=-0.1, hy=0.14, ll=-14, lr=18, kr=16, kl=12)),
        (9, dict(lean=-22, head=-22, al=(40, -20), ar=(40, -20), el=30, er=30, hz=-0.2, hy=0.1, ll=20, lr=24, kl=50, kr=50)),
        (16, dict(lean=-6, head=-6, al=(20, -8), ar=(20, -8), el=18, er=18, hz=-0.1, kl=24, kr=24, ll=10, lr=10)),
        (21, dict(REST)),
    ])

    # --- dodge: 0.5 s hops, hips-local displacement only ----------------------------------------------
    def hop(side, back=False):
        d = 0.0 if back else 1.0
        sgn = side
        crouch = dict(REST, hz=-0.2, kl=48, kr=48, ll=32, lr=32, lean=18 if not back else -12, al=(40, 8), ar=(40, 8),
                      el=50, er=50, tilt=-10 * sgn * d, hx=0.04 * sgn)
        air = dict(REST, hz=0.06, hx=0.14 * sgn * d, hy=0.2 if back else 0, kl=20, kr=20, ll=14, lr=14,
                   sl=22 * d, sr=22 * d, lean=10 if not back else -18, al=(30, 30), ar=(30, 30), el=40, er=40,
                   tilt=-12 * sgn * d)
        return [(0, dict(REST)), (3, crouch), (7, air), (11, dict(crouch, hx=0.1 * sgn * d, hy=0.08 if back else 0)),
                (15, dict(REST))]

    hold("dodge_left", hop(1))
    hold("dodge_right", hop(-1))
    hold("dodge_back", hop(0, True))

    # --- life -----------------------------------------------------------------------------------
    lying_back = dict(pitch=-92, hz=-0.80, al=(8, -26), ar=(8, -26), el=12, er=12, kl=8, kr=14, ll=-2, lr=2, head=-6)
    lying_front = dict(pitch=88, hz=-0.80, hy=-0.1, al=(40, -30), ar=(40, -30), el=20, er=20, kl=10, kr=6, ll=-4, lr=4, head=-30)
    hold("death_2", [
        (0, dict(REST)),
        (5, dict(lean=14, head=10, al=(10, 10), ar=(10, 10), el=30, er=30, hz=-0.06, hy=-0.05)),
        (12, dict(lean=30, head=14, al=(30, -10), ar=(30, -10), el=40, er=40, hz=-0.4, ll=50, lr=40, kl=100, kr=90)),
        (22, dict(lean=20, pitch=40, hz=-0.6, ll=30, lr=20, kl=60, kr=50, al=(40, -20), ar=(40, -20))),
        (30, dict(lying_front)),
        (38, dict(lying_front, hy=-0.09)),
    ])
    kneel = dict(ll=88, lr=40, kl=130, kr=100, hz=-0.46, lean=16, head=24, al=(10, 6), ar=(10, 6), el=30, er=30)
    hold("death_3", [
        (0, dict(REST)),
        (6, dict(lean=-8, head=-10, hz=-0.12, kl=30, kr=30, ll=14, lr=14, al=(20, -10), ar=(20, -10), el=30, er=30)),
        (14, dict(kneel)),
        (22, dict(kneel, lean=26, head=34, hz=-0.5)),
        (32, dict(roll=60, pitch=-20, hz=-0.65, lean=20, head=20, ll=60, kl=100, al=(30, -20), ar=(30, -20), el=40, er=40)),
        (40, dict(roll=90, hz=-0.80, lean=10, head=10, ll=30, lr=10, kl=50, kr=30, al=(20, -30), ar=(40, -20), el=30, er=30)),
        (48, dict(roll=90, hz=-0.80, lean=10, head=10, ll=30, lr=10, kl=50, kr=30, al=(20, -30), ar=(40, -20), el=30, er=30)),
    ])
    hold("revive", [  # 1.2 s: from lying on the back up to standing
        (0, dict(lying_back)),
        (6, dict(lying_back)),
        (14, dict(pitch=-45, hz=-0.5, lean=18, head=10, al=(40, -10), ar=(40, -10), el=40, er=40, ll=60, lr=50, kl=90, kr=100)),
        (24, dict(kneel, head=8, lean=20)),
        (32, dict(REST, hz=-0.16, lean=14, ll=30, lr=22, kl=60, kr=60)),
        (38, dict(REST)),
    ])

    def sit(p):
        return dict(hz=-0.5 + 0.006 * math.sin(p), ll=88, lr=88, kl=90, kr=90, lean=4 + 1.5 * math.sin(p), head=-3,
                    al=(32, 10), ar=(32, 10), el=40, er=40)

    hold("sit", _cycle(10, 6, sit), "LINEAR")

    def wave(p):
        return dict(ar=(158, -22), er=24 + 18 * math.sin(3 * p), al=(0, 8), el=10, lean=2, twist=-6 + 3 * math.sin(3 * p),
                    head=-4, hz=-0.01)

    hold("emote_wave", _cycle(20, 3, wave), "LINEAR")

    def cheer(p):
        return dict(al=(160 + 8 * math.sin(2 * p), -12), ar=(160 - 8 * math.sin(2 * p), -12), el=18, er=18,
                    lean=-6, head=-14, hz=0.05 * abs(math.sin(p)) - 0.05, kl=14 * abs(math.cos(p)), kr=14 * abs(math.cos(p)))

    hold("emote_cheer", _cycle(10, 6, cheer), "LINEAR")
