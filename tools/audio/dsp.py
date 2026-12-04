"""Small DSP toolbox: oscillators, envelopes, FFT filters, reverb, drums."""
import numpy as np

SR = 44100


def tarr(dur):
    return np.arange(int(round(dur * SR))) / SR


def noise(rng, n):
    return rng.uniform(-1.0, 1.0, n)


def phase(freq, n=None):
    """Integrate a constant or per-sample frequency array into radians."""
    if np.isscalar(freq):
        return 2 * np.pi * freq * np.arange(n) / SR
    return 2 * np.pi * np.cumsum(freq) / SR


def sine(freq, n=None):
    return np.sin(phase(freq, n))


def sweep(f0, f1, dur, curve=1.0):
    t = tarr(dur)
    x = (t / dur) ** curve
    return phase(f0 + (f1 - f0) * x)


def exp_env(n, tau, attack=0.002):
    t = np.arange(n) / SR
    e = np.exp(-t / tau)
    a = max(1, int(attack * SR))
    e[:a] *= np.linspace(0, 1, min(a, n))
    return e


def adsr(n, a, d, s, r):
    t = np.arange(n) / SR
    dur = n / SR
    e = np.ones(n)
    e = np.where(t < a, t / max(a, 1e-6), e)
    e = np.where((t >= a) & (t < a + d), 1 - (1 - s) * (t - a) / max(d, 1e-6), e)
    e = np.where(t >= a + d, s, e)
    rel = np.clip((dur - t) / max(r, 1e-6), 0, 1)
    return e * rel


def fft_filter(x, lo=None, hi=None, order=2, circular=False):
    """Zero-phase Butterworth-shaped band filter. Pads unless circular."""
    n = len(x)
    pad = 0 if circular else SR // 4
    X = np.fft.rfft(x, n + pad)
    f = np.fft.rfftfreq(n + pad, 1 / SR)
    g = np.ones_like(f)
    if lo:
        g *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** (2 * order))
    if hi:
        g *= 1 / np.sqrt(1 + (f / hi) ** (2 * order))
    return np.fft.irfft(X * g, n + pad)[:n]


def fade(x, fin=0.002, fout=0.008):
    x = x.copy()
    a, b = int(fin * SR), int(fout * SR)
    if a:
        x[:a] *= np.linspace(0, 1, a)
    if b:
        x[-b:] *= np.linspace(1, 0, b)
    return x


def reverb_ir(rng, decay, predelay=0.012, dark=5000, n=None):
    length = int((decay + predelay) * SR)
    t = np.arange(length) / SR
    ir = noise(rng, length) * np.exp(-(t - predelay).clip(0) * 6.9 / decay)
    ir[: int(predelay * SR)] = 0
    ir = fft_filter(ir, 120, dark)
    return ir / np.sqrt(np.sum(ir ** 2) + 1e-12)


def convolve(x, ir, circular=False):
    n = len(x)
    if circular:
        w = np.zeros(n)
        for i in range(0, len(ir), n):
            seg = ir[i:i + n]
            w[: len(seg)] += seg
        return np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(w), n)
    m = n + len(ir)
    return np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(ir, m), m)


def reverb(x, rng, decay=0.8, mix=0.25, dark=5000):
    """Linear reverb that extends the signal by the tail."""
    ir = reverb_ir(rng, decay, dark=dark)
    x = np.concatenate([x, np.zeros(len(ir))])
    return x * (1 - mix * 0.5) + convolve(x, ir)[: len(x)] * mix


def soft_limit(x, ceiling=0.85):
    return ceiling * np.tanh(x / ceiling)


def rms_db(x, active=True):
    if active:
        m = np.abs(x) > 10 ** (-50 / 20) * np.max(np.abs(x) + 1e-12)
        x = x[m] if m.any() else x
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)


def finalize(x, rms_target, ceiling=0.85, fin=0.002, fout=0.01, trim=False):
    x = x - np.mean(x)
    for _ in range(3):  # gain to RMS target, soft-limit, re-aim
        x = x * 10 ** ((rms_target - rms_db(x)) / 20)
        x = soft_limit(x, ceiling)
    if fin or fout:
        x = fade(x, fin, fout)
    return x


# ---- drums (mono, deterministic given rng) ----
def kick(rng, dur=0.35, f0=150, f1=45):
    n = int(dur * SR)
    return np.sin(sweep(f0, f1, dur, 0.3)[:n]) * exp_env(n, dur / 4, 0.001)


def snare(rng, dur=0.25):
    n = int(dur * SR)
    nz = fft_filter(noise(rng, n), 1500, 9000) * exp_env(n, 0.06)
    tone = np.sin(sweep(260, 170, dur)[:n]) * exp_env(n, 0.04)
    return 0.8 * nz + 0.5 * tone


def hat(rng, dur=0.08, tau=0.02):
    n = int(dur * SR)
    return fft_filter(noise(rng, n), 6500, None) * exp_env(n, tau, 0.0005)


def tom(rng, f=100, dur=0.6):
    n = int(dur * SR)
    body = np.sin(sweep(f * 1.6, f, dur, 0.25)[:n]) * exp_env(n, dur / 4, 0.001)
    skin = fft_filter(noise(rng, n), 200, 1800) * exp_env(n, 0.05, 0.0005)
    return body + 0.35 * skin


def clap(rng):
    n = int(0.2 * SR)
    nz = fft_filter(noise(rng, n), 900, 5000)
    e = exp_env(n, 0.05, 0.0005)
    for k in (0.012, 0.024):
        e[int(k * SR):] += 0.6 * exp_env(n - int(k * SR), 0.05, 0.0005)
    return nz * e
