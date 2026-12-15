"""Weapon-type attack and player-ability clips for the 26-bone humanoid rig (30 fps, no root motion).

CLIPS maps clip name -> (frames, impact_frame). Impact fits shared/data/abilities.json cast_time_s and the class
basic_attack interval_s; client/entities/entity_anim.gd IMPACT_S mirrors these values. One-shots end at the rest pose.
Poses use hae.humanoid.pose(): arms (forward raise, adduction), el/er elbow flex, kl/kr knee flex, hy negative = forward.
Bow clips hold the bow in the left hand and draw with the right."""
FPS = 30

CLIPS = {
    "attack_sword": (20, 8),        # 0.67 s, interval 0.8 s
    "attack_mace": (28, 14),        # 0.93 s, interval 1.1 s
    "attack_bow": (26, 17),         # 0.87 s, release at 0.57 s, interval 0.9 s
    "cast_staff": (24, 12),         # 0.8 s
    "shield_bash": (15, 6),         # cast_time 0.2 s
    "cleave": (21, 9),              # cast_time 0.3 s
    "piercing_shot": (24, 12),      # cast_time 0.4 s
    "arrow_rain": (33, 18),         # cast_time 0.6 s
    "smite": (24, 12),              # cast_time 0.4 s
    "heal_circle": (33, 18),        # cast_time 0.6 s
    "fall": (24, 12),               # 0.8 s airborne loop (first and last pose match)
    "land_soft": (11, 3),           # 0.37 s knee absorb, touchdown at 0.1 s
    "land_hard": (24, 3),           # 0.8 s crouch, right hand on the ground, recover
}


def impact_seconds():
    return {n: round(f[1] / FPS, 3) for n, f in CLIPS.items()}


def animate_weapons(hold):
    """`hold(name, keys)` keys and pushes one clip (see humanoid.animate)."""
    R = dict(al=(0, 6), ar=(0, 6), el=8, er=8)

    def clip(name, keys):
        n, imp = CLIPS[name]
        assert keys[-1][0] == n and any(k[0] == imp for k in keys), name
        hold(name, keys)

    clip("attack_sword", [
        (0, dict(R)),
        (5, dict(ar=(150, -34), er=50, al=(62, -18), el=96, lean=-10, twist=-30, head=5, hz=-0.04, ll=-12, lr=14, kr=8)),
        (8, dict(ar=(48, 24), er=14, al=(66, -14), el=100, lean=28, twist=38, head=-10, hz=-0.13, hy=-0.1,
                 lr=46, kr=26, ll=-30, kl=22)),
        (12, dict(ar=(36, 30), er=16, al=(60, -12), el=96, lean=24, twist=34, head=-8, hz=-0.12, hy=-0.1,
                  lr=44, kr=24, ll=-28, kl=20)),
        (20, dict(R)),
    ])

    clip("attack_mace", [
        (0, dict(R)),
        (5, dict(ar=(120, -24), er=80, al=(24, 16), el=36, lean=-8, twist=-10, head=6, hz=-0.06, ll=-8, lr=8, kl=10, kr=10)),
        (9, dict(ar=(168, -40), er=38, al=(34, 18), el=44, lean=-20, twist=-16, head=12, hz=-0.1, ll=-12, lr=12, kl=18, kr=18)),
        (14, dict(ar=(80, -6), er=24, al=(-10, 26), el=44, lean=34, twist=20, head=-14, hz=-0.18, hy=-0.12,
                  lr=46, kr=40, ll=-28, kl=26)),
        (19, dict(ar=(74, -4), er=28, al=(-8, 24), el=42, lean=30, twist=18, head=-12, hz=-0.18, hy=-0.12,
                  lr=44, kr=38, ll=-26, kl=24)),
        (28, dict(R)),
    ])

    bow_raise = dict(al=(82, 0), ar=(62, 0), el=4, er=60, twist=-26, lean=2, ll=-6, lr=8, hz=-0.02)
    full_draw = dict(al=(84, 0), ar=(88, -8), el=2, er=126, twist=-30, lean=4, head=-4, ll=-6, lr=8, hz=-0.03)
    clip("attack_bow", [
        (0, dict(R)),
        (7, dict(bow_raise)),
        (13, dict(full_draw, er=122)),
        (17, dict(full_draw, er=126, head=-5)),
        (19, dict(al=(86, 0), ar=(86, 14), el=2, er=26, twist=-26, lean=2, head=-3, ll=-6, lr=8, hz=-0.02)),
        (26, dict(R)),
    ])

    clip("cast_staff", [
        (0, dict(R)),
        (6, dict(ar=(120, -14), er=60, al=(70, -28), el=70, lean=-6, head=-8, hz=-0.04, ll=-8, lr=8)),
        (9, dict(ar=(160, -36), er=30, al=(100, -34), el=44, lean=-16, head=-18, hz=-0.05, ll=-10, lr=10)),
        (12, dict(ar=(78, 4), er=12, al=(96, -10), el=24, lean=16, head=4, hz=-0.09, ll=-18, lr=20, kr=14)),
        (16, dict(ar=(74, 6), er=14, al=(90, -8), el=28, lean=14, head=2, hz=-0.08, ll=-16, lr=18, kr=12)),
        (24, dict(R)),
    ])

    clip("shield_bash", [
        (0, dict(R)),
        (3, dict(al=(40, 10), el=120, ar=(30, 8), er=40, lean=-10, twist=-16, hz=-0.1, kl=30, kr=34, ll=18, lr=26)),
        (6, dict(al=(96, 4), el=24, ar=(30, 8), er=40, lean=26, twist=18, head=-6, hz=-0.12, hy=-0.14,
                 ll=-34, kl=18, lr=40, kr=30)),
        (9, dict(al=(92, 6), el=28, ar=(28, 8), er=40, lean=22, twist=14, head=-4, hz=-0.11, hy=-0.12,
                 ll=-30, kl=16, lr=36, kr=28)),
        (15, dict(R)),
    ])

    clip("cleave", [
        (0, dict(R)),
        (6, dict(ar=(98, -42), er=64, al=(30, 18), el=40, lean=-6, twist=58, head=6, hz=-0.06, ll=12, lr=-16, kr=14)),
        (9, dict(ar=(92, 20), er=14, al=(-6, 24), el=40, lean=24, twist=-6, head=-6, hz=-0.12, hy=-0.08,
                 ll=30, kl=22, lr=-24, kr=12, roll=2)),
        (12, dict(ar=(88, 56), er=12, al=(-14, 26), el=38, lean=22, twist=-60, head=-10, hz=-0.12, hy=-0.08,
                  ll=34, kl=24, lr=-26, kr=12, roll=3)),
        (15, dict(ar=(86, 52), er=14, al=(-10, 24), el=36, lean=20, twist=-54, hz=-0.12, hy=-0.08, ll=32, kl=22, lr=-24)),
        (21, dict(R)),
    ])

    clip("piercing_shot", [
        (0, dict(R)),
        (4, dict(bow_raise, lean=0)),
        (9, dict(full_draw, er=120, lean=2)),
        (12, dict(full_draw, er=128, head=-6, lean=3)),
        (14, dict(al=(88, 0), ar=(84, 20), el=2, er=18, twist=-22, lean=-2, head=-4, ll=-8, lr=10, hz=-0.02, hy=0.03)),
        (18, dict(al=(86, 0), ar=(80, 20), el=2, er=24, twist=-22, lean=-1, head=-3, ll=-8, lr=10, hz=-0.02)),
        (24, dict(R)),
    ])

    up_raise = dict(al=(132, 0), ar=(100, 0), el=4, er=60, twist=-24, lean=-10, head=-14, ll=-6, lr=8, hz=-0.04)
    up_draw = dict(al=(138, 0), ar=(132, -8), el=2, er=128, twist=-28, lean=-14, head=-20, ll=-8, lr=10, hz=-0.06)
    clip("arrow_rain", [
        (0, dict(R)),
        (8, dict(up_raise)),
        (14, dict(up_draw, er=122)),
        (18, dict(up_draw, er=128, lean=-16)),
        (21, dict(al=(140, 0), ar=(132, 16), el=2, er=24, twist=-24, lean=-10, head=-18, hz=-0.04)),
        (26, dict(al=(120, 0), ar=(100, 14), el=6, er=30, twist=-12, lean=-4, head=-8, hz=-0.02)),
        (33, dict(R)),
    ])

    clip("smite", [
        (0, dict(R)),
        (6, dict(ar=(168, -38), er=60, al=(60, -30), el=70, lean=-14, head=-12, hz=-0.06, ll=-10, lr=10, kl=12, kr=12)),
        (9, dict(ar=(178, -40), er=36, al=(80, -34), el=60, lean=-22, head=-20, hz=-0.07, ll=-12, lr=12, kl=16, kr=16)),
        (12, dict(ar=(64, 2), er=10, al=(70, -20), el=40, lean=24, head=-2, hz=-0.12, hy=-0.08, ll=-24, lr=30, kr=20)),
        (17, dict(ar=(60, 4), er=12, al=(64, -18), el=42, lean=20, head=0, hz=-0.11, hy=-0.08, ll=-22, lr=28, kr=18)),
        (24, dict(R)),
    ])

    heal_open = dict(al=(50, -46), ar=(50, -46), el=70, er=70, lean=0, head=-6, hz=-0.06, kl=14, kr=14, ll=6, lr=6)
    heal_up = dict(al=(158, -34), ar=(158, -34), el=18, er=18, lean=-12, head=-22, hz=-0.02)
    clip("heal_circle", [
        (0, dict(R)),
        (8, dict(heal_open)),
        (14, dict(heal_up, hz=-0.04)),
        (18, dict(heal_up, hz=0.0, lean=-16, head=-26)),
        (22, dict(al=(96, -52), ar=(96, -52), el=20, er=20, lean=4, head=-4, hz=-0.07, kl=18, kr=18, ll=8, lr=8)),
        (33, dict(R)),
    ])

    fall_a = dict(al=(20, -56), ar=(8, -40), el=40, er=34, lean=-6, twist=6, head=-10, hz=0.0,
                  ll=58, kl=104, lr=-8, kr=72, tilt=3)
    fall_b = dict(al=(8, -40), ar=(20, -56), el=34, er=40, lean=-8, twist=-6, head=-12, hz=0.01,
                  ll=-8, kl=72, lr=58, kr=104, tilt=-3)
    clip("fall", [
        (0, dict(fall_a)),
        (12, dict(fall_b)),
        (24, dict(fall_a)),
    ])

    clip("land_soft", [
        (0, dict(al=(84, -34), ar=(80, -34), el=20, er=20, lean=-2, head=-6, hz=0.0, ll=-8, lr=10, kl=26, kr=34)),
        (3, dict(al=(46, -20), ar=(46, -20), el=34, er=34, lean=14, head=-6, hz=-0.2, ll=40, lr=42, kl=76, kr=80)),
        (6, dict(al=(36, -14), ar=(36, -14), el=34, er=34, lean=20, head=-8, hz=-0.26, ll=48, lr=50, kl=92, kr=96)),
        (11, dict(R)),
    ])

    crouch = dict(lean=72, pitch=34, head=-62, hz=-0.54, ll=94, lr=100, kl=138, kr=142, al=(8, -70), el=30,
                  ar=(104, -2), er=0, twist=-6)
    clip("land_hard", [
        (0, dict(al=(84, -34), ar=(80, -34), el=20, er=20, lean=-2, head=-6, hz=0.0, ll=-8, lr=10, kl=26, kr=34)),
        (3, dict(crouch, hz=-0.36, lean=40, ar=(30, -8), al=(40, -40))),
        (7, dict(crouch)),
        (14, dict(crouch, lean=74, pitch=36, hz=-0.56)),
        (19, dict(lean=22, head=-14, hz=-0.2, ll=40, lr=44, kl=70, kr=76, al=(30, -10), el=40, ar=(16, -8), er=24)),
        (24, dict(R)),
    ])
