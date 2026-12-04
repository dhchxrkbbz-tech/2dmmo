"""One-shot sound effects. Each builder: fn(rng) -> mono float array."""
import numpy as np
from dsp import (SR, noise, sine, sweep, exp_env, adsr, fft_filter, reverb, kick)


def note(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def mix(*parts):
    n = max(off * SR + len(p) for off, p in parts)
    out = np.zeros(int(n) + 1)
    for off, p in parts:
        i = int(off * SR)
        out[i:i + len(p)] += p
    return out


def tone(f, dur, tau, harm=(1.0, 0.3, 0.1), att=0.003):
    n = int(dur * SR)
    x = sum(a * sine(f * (k + 1), n) for k, a in enumerate(harm))
    return x * exp_env(n, tau, att)


def bell(f, dur, tau=0.4, ratio=2.76, idx=2.0):
    n = int(dur * SR)
    e = exp_env(n, tau, 0.002)
    t = np.arange(n) / SR
    mod = np.sin(2 * np.pi * f * ratio * t) * idx * e
    return np.sin(2 * np.pi * f * t + mod) * e


def metal(f, dur, tau=0.15):
    n = int(dur * SR)
    parts = ((1, 1), (2.32, .6), (3.87, .45), (5.43, .3), (7.1, .2))
    return sum(a * sine(f * r, n) for r, a in parts) * exp_env(n, tau, 0.0008)


def whoosh(rng, dur, f0, f1, peak=0.4):
    n = int(dur * SR)
    nz = noise(rng, n)
    lo, hi = fft_filter(nz, f0 * .5, f0 * 1.6), fft_filter(nz, f1 * .5, f1 * 1.6)
    x = np.linspace(0, 1, n)
    env = np.where(x < peak, np.sin(np.pi / 2 * x / peak) ** 2,
                   np.cos(np.pi / 2 * (x - peak) / (1 - peak)) ** 2)
    return (lo * (1 - x) + hi * x) * env


def hit(rng):
    n = int(.18 * SR)
    nz = fft_filter(noise(rng, n), 200, 3200) * exp_env(n, .035, .0005)
    return mix((0, nz * .9), (0, kick(rng, .2, 170, 55) * .9))


def crit(rng):
    n = int(.3 * SR)
    nz = fft_filter(noise(rng, n), 300, 7000) * exp_env(n, .05, .0005)
    ring = (tone(1760, .4, .12, (1, .5)) + tone(2637, .4, .09, (1, .3))) * .35
    return mix((0, nz), (0, kick(rng, .3, 200, 45) * 1.1), (0.01, ring))


def swing(rng):
    return whoosh(rng, .28, 500, 3500, .45)


def bow_shot(rng):
    n = int(.5 * SR)
    t = np.arange(n) / SR
    f = 190 * (1 + .35 * np.exp(-t / .06))
    ph = np.cumsum(2 * np.pi * f / SR)
    twang = (np.sin(ph) * np.exp(-t / .12)
             + .4 * np.sin(2 * ph) * np.exp(-t / .08))
    click = fft_filter(noise(rng, n), 1500, 6000) * exp_env(n, .01, .0003)
    return mix((0, twang * .8), (0, click * .8),
               (0.02, whoosh(rng, .22, 2500, 1200, .3) * .4))


def cast(rng):
    dur = .7
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 300 + 700 * (t / dur) ** 1.6
    ph = np.cumsum(2 * np.pi * f / SR)
    x = np.sin(ph + 1.5 * np.sin(ph * 1.5)) * (1 + .4 * np.sin(2 * np.pi * 14 * t))
    x *= adsr(n, .08, .1, .7, .25)
    spark = fft_filter(noise(rng, n), 5000, None) * np.sin(np.pi * t / dur) ** 2 * .25
    return reverb(x * .6 + spark, rng, .5, .3)


def arp(notes, step, tau, dur, harm=(1, .25, .08)):
    return mix(*[(i * step, tone(note(m), dur, tau, harm)) for i, m in enumerate(notes)])


def heal(rng):
    return reverb(arp([72, 76, 79, 84], .09, .22, .5, harm=(1, .2)) * .6, rng, .9, .35)


def dodge(rng):
    return whoosh(rng, .2, 3000, 800, .3) * .8


def death(rng):
    dur = 1.3
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 330 * np.exp(-t * 1.6) + 40
    ph = np.cumsum(2 * np.pi * f / SR)
    x = (np.sin(ph) + .4 * np.sin(2 * ph + .5)) * adsr(n, .01, .3, .6, .6)
    nz = fft_filter(noise(rng, n), 80, 700) * exp_env(n, .3, .001) * .6
    return reverb(x * .7 + nz, rng, .8, .3, 3000)


def level_up(rng):
    seq = [(0, 67), (.12, 72), (.24, 76), (.36, 79), (.52, 84)]
    parts = [(o, bell(note(m), .9, .45, 2.0, 1.2)) for o, m in seq]
    parts.append((.52, tone(note(72), 1.0, .5, (1, .3, .1)) * .5))
    return reverb(mix(*parts) * .5, rng, 1.2, .35)


def loot_pickup(rng):
    return mix((0, tone(note(79), .12, .05, (1, .3))),
               (.07, tone(note(86), .2, .08, (1, .3)))) * .7


def gold(rng):
    return mix((0, metal(note(88), .35, .13)), (.06, metal(note(95), .4, .15))) * .35


def quest_accept(rng):
    return reverb(mix((0, tone(note(67), .4, .18, (1, .4, .15))),
                      (.13, tone(note(74), .6, .28, (1, .4, .15)))) * .7, rng, .6, .25)


def quest_complete(rng):
    parts = [(o, bell(note(m), .9, .4, 2.0, 1.0)) for o, m in
             ((0, 60), (.1, 64), (.2, 67), (.3, 72))]
    parts += [(.3, tone(note(m), .9, .45, (1, .3, .1)) * .35) for m in (64, 67, 76)]
    return reverb(mix(*parts) * .5, rng, 1.0, .3)


def craft(rng):
    def clink(f, d):
        return metal(f, d, .08)

    def thud():
        return kick(rng, .12, 200, 90) * .5
    return reverb(mix((0, thud()), (0, clink(1250, .3)), (.2, thud()), (.2, clink(1700, .35)),
                      (.42, clink(2300, .4))) * .6, rng, .4, .2)


def enhance_ok(rng):
    n = int(.5 * SR)
    t = np.arange(n) / SR
    shimmer = fft_filter(noise(rng, n), 4000, None) * np.sin(np.pi * t / .5) ** 2 * .2
    rise = np.sin(sweep(400, 1600, .5, 2)[:n]) * adsr(n, .02, .1, .6, .2) * .4
    return reverb(mix((0, shimmer + rise),
                      (.4, bell(note(84), .7, .4, 2.0, 1.0) * .6),
                      (.4, bell(note(91), .7, .3, 2.0, 1.0) * .4)), rng, .8, .3)


def enhance_fail(rng):
    n = int(.7 * SR)
    t = np.arange(n) / SR
    f = 220 * np.exp(-t * 1.5)
    ph = np.cumsum(2 * np.pi * f / SR)
    x = (np.sign(np.sin(ph)) * .3 + np.sin(ph * 1.06) * .4) * adsr(n, .005, .1, .6, .3)
    crack = fft_filter(noise(rng, n), 800, 6000) * exp_env(n, .03, .0003)
    return fft_filter(x, None, 2500) + crack * .7


def ui_click(rng):
    n = int(.05 * SR)
    nz = fft_filter(noise(rng, n), 2000, 8000) * exp_env(n, .004, .0003) * .4
    return tone(1800, .05, .008, (1, .3))[:n] + nz


def ui_open(rng):
    n = int(.18 * SR)
    sw = np.sin(sweep(500, 1100, .18)[:n]) * adsr(n, .01, .04, .5, .08) * .5
    return sw + fft_filter(noise(rng, n), 3000, 9000) * exp_env(n, .05) * .15


def ui_error(rng):
    n = int(.11 * SR)
    b = np.sign(np.sin(2 * np.pi * 150 * np.arange(n) / SR)) * adsr(n, .005, .02, .8, .03)
    return fft_filter(mix((0, b), (.13, b)), 100, 1800) * .6


def footstep_grass(rng):
    n = int(.14 * SR)
    return fft_filter(noise(rng, n), 800, 4500) * exp_env(n, .035, .006) * .8


def footstep_stone(rng):
    n = int(.12 * SR)
    click = fft_filter(noise(rng, n), 1500, 7000) * exp_env(n, .008, .0005)
    thump = np.sin(sweep(180, 90, .12)[:n]) * exp_env(n, .03, .001)
    return click * .7 + thump * .6 + tone(950, .12, .02, (1,))[:n] * .1


def telegraph_warn(rng):
    def pulse(f):
        n = int(.16 * SR)
        s = np.sin(2 * np.pi * f * np.arange(n) / SR)
        return (s + .3 * np.sign(s)) * adsr(n, .01, .02, .85, .04)
    return mix((0, pulse(520)), (.2, pulse(700)), (.4, pulse(520)), (.6, pulse(700))) * .6


def boss_phase(rng):
    dur = 1.8
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = sum(a * np.sin(2 * np.pi * f * t + p) for f, a, p in
            ((55, 1, 0), (82.4, .6, 1), (110.7, .5, 2), (165, .3, 3)))
    x *= adsr(n, .6, .2, .8, .6)
    rumble = fft_filter(noise(rng, n), 30, 220) * adsr(n, .5, .2, .8, .6) * 1.5
    brass = fft_filter(np.sign(np.sin(2 * np.pi * 110 * t)), 100, 1200) * adsr(n, .7, .1, .7, .5) * .4
    body = x * .5 + rumble + brass
    return reverb(mix((0, body), (.55, kick(rng, .5, 120, 35) * 1.2)), rng, 1.0, .3, 2500)


def arena_countdown(rng):
    return tone(880, .3, .12, (1, .15)) * .8


# name -> (builder, volume_db, pitch_jitter)
EVENTS = {
    "hit": (hit, -2, .06), "crit": (crit, 0, .04), "swing": (swing, -4, .08),
    "bow_shot": (bow_shot, -3, .05), "cast": (cast, -3, .03), "heal": (heal, -4, .02),
    "dodge": (dodge, -5, .06), "death": (death, -1, .02), "level_up": (level_up, 0, 0.0),
    "loot_pickup": (loot_pickup, -4, .04), "gold": (gold, -5, .05),
    "quest_accept": (quest_accept, -2, 0.0), "quest_complete": (quest_complete, -1, 0.0),
    "craft": (craft, -3, .04), "enhance_ok": (enhance_ok, -2, 0.0),
    "enhance_fail": (enhance_fail, -2, 0.0), "ui_click": (ui_click, -8, .03),
    "ui_open": (ui_open, -8, .02), "ui_error": (ui_error, -6, 0.0),
    "footstep_grass": (footstep_grass, -12, .1), "footstep_stone": (footstep_stone, -11, .1),
    "telegraph_warn": (telegraph_warn, -3, 0.0), "boss_phase": (boss_phase, 0, 0.0),
    "arena_countdown": (arena_countdown, -3, 0.0),
}
