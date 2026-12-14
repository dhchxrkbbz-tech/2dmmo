"""Seamless environment loops (mono unless noted). Each builder: fn(rng) -> array.

All noise is filtered circularly and every event wraps around the buffer end,
so the loop seam is continuous by construction (no fades).
"""
import numpy as np
from dsp import SR, noise, exp_env, fft_filter


def _put(buf, sig, i):
    """Add sig at sample i, wrapping around the loop end."""
    i %= len(buf)
    k = min(len(sig), len(buf))
    first = min(k, len(buf) - i)
    buf[i:i + first] += sig[:first]
    if first < k:
        buf[:k - first] += sig[first:k]


def _bed(rng, n, lo, hi, order=2):
    return fft_filter(noise(rng, n), lo, hi, order=order, circular=True)


def _lfo(rng, n, cycles, depth):
    t = np.arange(n) / n
    return 1 - depth + depth * (0.5 + 0.5 * np.sin(2 * np.pi * cycles * t + rng.uniform(0, 6.28)))


def torch(rng):
    T = 6.0
    n = int(T * SR)
    x = _bed(rng, n, 80, 450) * 0.35 * _lfo(rng, n, 3, 0.4)
    x += _bed(rng, n, 1200, 5000) * 0.05
    for _ in range(int(T * 9)):
        m = int(rng.uniform(.004, .02) * SR)
        c = fft_filter(noise(rng, m), rng.uniform(1500, 3500), rng.uniform(5000, 9000)) * exp_env(m, .004, .0002)
        _put(x, c * rng.uniform(.15, 1.0), int(rng.integers(0, n)))
    for _ in range(int(T * 1.2)):  # occasional pop
        m = int(.03 * SR)
        c = fft_filter(noise(rng, m), 400, 2500) * exp_env(m, .008, .0003)
        _put(x, c * rng.uniform(.8, 1.4), int(rng.integers(0, n)))
    return x


def stream(rng):
    n = int(8.0 * SR)
    x = _bed(rng, n, 500, 3500) * 0.5 * _lfo(rng, n, 11, .3)
    x += _bed(rng, n, 150, 600) * 0.4 * _lfo(rng, n, 5, .3)
    for _ in range(56):  # bubbling
        m = int(.07 * SR)
        f0 = rng.uniform(500, 1400)
        ph = np.cumsum(2 * np.pi * np.linspace(f0, f0 * rng.uniform(1.4, 2.2), m) / SR)
        _put(x, np.sin(ph) * exp_env(m, .02, .003) * rng.uniform(.05, .22), int(rng.integers(0, n)))
    return x


def waterfall(rng):
    n = int(10.0 * SR)
    x = _bed(rng, n, 250, 6500, 1) * 0.5
    x += _bed(rng, n, 60, 240) * 0.9 * _lfo(rng, n, 4, .25)
    x += _bed(rng, n, 4000, 11000) * 0.12 * _lfo(rng, n, 13, .4)
    return x


def lake_shore(rng):
    T = 12.0
    n = int(T * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for _ in range(int(T / 2.2)):  # one lap: swell then trickle back
        d = rng.uniform(1.3, 2.2)
        m = int(d * SR)
        env = np.sin(np.pi * np.linspace(0, 1, m)) ** 2.5
        lap = fft_filter(noise(rng, m), 180, rng.uniform(1200, 2400)) * env
        tail = fft_filter(noise(rng, m), 1500, 5000) * env ** 3 * .12
        _put(x, (lap + tail) * rng.uniform(.5, 1), int(rng.integers(0, n)))
    for _ in range(14):  # tiny splashes
        m = int(.05 * SR)
        f0 = rng.uniform(700, 1800)
        ph = np.cumsum(2 * np.pi * np.linspace(f0, f0 * 1.8, m) / SR)
        _put(x, np.sin(ph) * exp_env(m, .015, .003) * rng.uniform(.03, .1), int(rng.integers(0, n)))
    return x + _bed(rng, n, 100, 700) * .08


def forest_dusk(rng):
    """Stereo: crickets, insect hum, soft leaf rustle, distant owl. No wind."""
    T = 24.0
    n = int(T * SR)
    L, R = np.zeros(n), np.zeros(n)
    t = np.arange(n) / SR

    def put2(sig, i, pan):
        a = (pan + 1) * np.pi / 4
        _put(L, sig * np.cos(a), i)
        _put(R, sig * np.sin(a), i)

    for _ in range(7):  # cricket voices: pulsed carriers at distinct pitches
        f = rng.uniform(3800, 5600)
        rate = rng.uniform(.9, 1.2) * 3  # trills per second, integer cycles over T below
        rate = round(rate * T) / T
        phase = rng.uniform(0, 6.28)
        gate = np.clip(np.sin(2 * np.pi * rate * t + phase) * 3, 0, 1) ** 2
        slow = np.clip(np.sin(2 * np.pi * (round(rng.uniform(.08, .2) * T) / T) * t + rng.uniform(0, 6.28)) * 2 + .5, 0, 1)
        fc = round(f * T) / T
        x = np.sin(2 * np.pi * fc * t) * gate * slow * .05
        pan = rng.uniform(-.9, .9)
        a = (pan + 1) * np.pi / 4
        L += x * np.cos(a)
        R += x * np.sin(a)
    for ch in (L, R):  # low insect hum
        ch += _bed(rng, n, 2200, 3200) * .12 * _lfo(rng, n, 7, .6)
        ch += _bed(rng, n, 300, 1800) * .05 * _lfo(rng, n, 3, .7)  # leaf rustle
    for _ in range(26):  # leaf ticks
        m = int(.03 * SR)
        c = fft_filter(noise(rng, m), 2500, 7000) * exp_env(m, .008, .001)
        put2(c * rng.uniform(.05, .2), int(rng.integers(0, n)), rng.uniform(-1, 1))
    for at in (6.5, 17.0):  # distant owl: hoo-hooo
        pan = rng.uniform(-.7, .7)
        for k, (d, f) in enumerate(((.35, 380), (.7, 350))):
            m = int(d * SR)
            tt = np.arange(m) / SR
            env = np.sin(np.pi * np.linspace(0, 1, m)) ** 1.5
            ph = 2 * np.pi * np.cumsum(f * (1 - .06 * tt / d)) / SR
            o = (np.sin(ph) + .25 * np.sin(2 * ph)) * env * .13
            put2(fft_filter(o, 200, 900), int((at + k * .55) * SR), pan)
    return np.stack([L, R], axis=1)


AMBIENCE = {
    # id: (builder, volume_db, stereo)
    "torch": (torch, -6, False),
    "stream": (stream, -6, False),
    "waterfall": (waterfall, -8, False),
    "lake_shore": (lake_shore, -10, False),
    "forest_dusk": (forest_dusk, -8, True),
}
