"""Small sequencer + instruments for seamless looping music.

Everything is rendered into circular buffers (notes wrap around the loop end and the
reverb is a circular convolution), so the loop seam is continuous by construction.
"""
import numpy as np
from dsp import (SR, noise, exp_env, fft_filter, convolve, reverb_ir, kick, snare, hat,
                 tom, clap)

MAJOR = [0, 2, 4, 5, 7, 9, 11]
LYDIAN = [0, 2, 4, 6, 7, 9, 11]
MINOR = [0, 2, 3, 5, 7, 8, 10]
DORIAN = [0, 2, 3, 5, 7, 9, 10]
HARM_MINOR = [0, 2, 3, 5, 7, 8, 11]
PHRYGIAN = [0, 1, 3, 5, 7, 8, 10]
PHRYG_DOM = [0, 1, 4, 5, 7, 8, 10]


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


# ---------------- instruments (mono) ----------------
def pluck(f, dur, tau=.5, bright=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for k in range(1, 11):
        if f * k > 9000:
            break
        x += np.sin(2 * np.pi * f * k * t) * k ** -1.3 * np.exp(-t * k ** .8 * bright / tau)
    return x * np.minimum(1, t / .003) * np.minimum(1, (dur - t) / .03)


def bell(f, dur, tau=1.2, ratio=3.5, idx=1.5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    e = np.exp(-t / tau) * np.minimum(1, t / .002) * np.minimum(1, (dur - t) / .05)
    return np.sin(2 * np.pi * f * t + idx * e * np.sin(2 * np.pi * f * ratio * t)) * e


def pad(f, dur, att=.8, rel=.8, harm=5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    env = np.minimum(1, t / att) * np.minimum(1, (dur - t) / rel)
    env = np.sin(np.clip(env, 0, 1) * np.pi / 2) ** 2
    x = np.zeros(n)
    for cents, ph in ((-7, 0.0), (0, 1.3), (7, 2.1)):
        ff = f * 2 ** (cents / 1200)
        for k in range(1, harm + 1):
            x += np.sin(2 * np.pi * ff * k * t + ph * k) * k ** -1.2
    return x * env / 3


def brass(f, dur, att=.07):
    n = int(dur * SR)
    t = np.arange(n) / SR
    env = np.minimum(1, t / att) * np.minimum(1, (dur - t) / .12)
    ph = 2 * np.pi * np.cumsum(f * (1 + .003 * np.sin(2 * np.pi * 5.2 * t))) / SR
    x = np.zeros(n)
    for k in range(1, 14):
        if f * k > 7000:
            break
        x += np.sin(k * ph) / k * np.clip(env, 0, 1) ** (.35 * k)
    return x * env


def flute(f, dur, rng):
    n = int(dur * SR)
    t = np.arange(n) / SR
    env = np.minimum(1, t / .08) * np.minimum(1, (dur - t) / .12)
    ph = 2 * np.pi * np.cumsum(f * (1 + .006 * np.sin(2 * np.pi * 5 * t) * np.minimum(1, t / .3))) / SR
    x = np.sin(ph) + .25 * np.sin(2 * ph) + .08 * np.sin(3 * ph)
    breath = fft_filter(noise(rng, n), f * .8, f * 3) * .12
    return (x + breath) * env


def bass(f, dur, tau=None):
    n = int(dur * SR)
    t = np.arange(n) / SR
    env = np.minimum(1, t / .01) * np.minimum(1, (dur - t) / .05)
    if tau:
        env *= np.exp(-t / tau)
    return (np.sin(2 * np.pi * f * t) + .4 * np.sin(4 * np.pi * f * t)
            + .15 * np.sin(6 * np.pi * f * t)) * env


# ---------------- sequencer ----------------
class Song:
    def __init__(self, cfg, seed):
        self.c = cfg
        self.rng = np.random.default_rng(seed)
        self.beat = 60.0 / cfg["bpm"]
        self.bars = cfg["bars"]
        self.n = int(round(self.bars * 4 * self.beat * SR))
        self.bus = {k: [np.zeros(self.n), np.zeros(self.n)] for k in ("tone", "drum")}

    # scale helpers
    def deg(self, d):
        s = self.c["scale"]
        return self.c["root"] + s[d % 7] + 12 * (d // 7)

    def chord(self, bar):
        d = self.c["prog"][bar % len(self.c["prog"])]
        return [self.deg(d), self.deg(d + 2), self.deg(d + 4)]

    def put(self, sig, t_beats, pan=0.0, bus="tone", gain=1.0):
        i = int(round(t_beats * self.beat * SR)) % self.n
        a = (pan + 1) * np.pi / 4
        for ch, g in ((0, np.cos(a)), (1, np.sin(a))):
            buf = self.bus[bus][ch]
            k = min(len(sig), self.n)
            first = min(k, self.n - i)
            buf[i:i + first] += sig[:first] * g * gain
            if first < k:
                buf[:k - first] += sig[first:k] * g * gain

    def active(self, layer, bar):
        b = self.c.get(layer, {}).get("bars")
        return b is None or bar in b

    # layers
    def pad(self):
        p = self.c.get("pad")
        if not p:
            return
        for bar in range(self.bars):
            ch = self.chord(bar)
            for j, m in enumerate(ch):
                x = pad(hz(m + p.get("oct", 0)), 4 * self.beat * 1.15, p.get("att", .8), p.get("rel", 1.0))
                self.put(x, bar * 4 - .15, (-.6, 0, .6)[j], gain=p["vol"])

    def bassline(self):
        b = self.c.get("bass")
        if not b:
            return
        for bar in range(self.bars):
            r = self.chord(bar)[0] + b.get("oct", -12)
            st = b["style"]
            if st == "whole":
                self.put(bass(hz(r), 4 * self.beat * .98), bar * 4, 0, gain=b["vol"])
            elif st == "pulse8":
                for s in range(8):
                    acc = 1.0 if s % 4 == 0 else .6
                    self.put(bass(hz(r), self.beat * .45, .25), bar * 4 + s / 2, 0, gain=b["vol"] * acc)
            elif st == "walk":
                ch = self.chord(bar)
                o = b.get("oct", -12)
                seq = [r, ch[1] + o, ch[2] + o, ch[1] + o]
                for s, m in enumerate(seq):
                    self.put(bass(hz(m), self.beat * .9, .6), bar * 4 + s, 0, gain=b["vol"])

    def arp(self):
        a = self.c.get("arp")
        if not a:
            return
        steps_per_bar = int(round(4 / a["step"]))
        for bar in range(self.bars):
            if not self.active("arp", bar):
                continue
            ch = self.chord(bar)
            tones = ch + [ch[0] + 12]
            for s in range(steps_per_bar):
                m = tones[a["pattern"][s % len(a["pattern"])]] + a.get("oct", 12)
                d = a["step"] * self.beat * 2.2
                x = pluck(hz(m), d, a.get("tau", .6)) if a["inst"] == "pluck" else bell(hz(m), d, .9)
                self.put(x, bar * 4 + s * a["step"], ((s % 4) - 1.5) * .35, gain=a["vol"])

    def melody(self):
        m = self.c.get("mel")
        if not m:
            return
        motifs = []
        for _ in range(2):
            cur, notes = 4 + m.get("start", 0), []
            s = 0
            while s < 16:  # 16 eighth-note slots over 2 bars
                if self.rng.random() < m["dens"] or s % 8 == 0:
                    cur = int(np.clip(cur + self.rng.choice([-2, -1, -1, 0, 1, 1, 2]), 1, 9))
                    ln = int(self.rng.choice([1, 2, 2, 3, 4]))
                    notes.append((s, cur, min(ln, 16 - s)))
                    s += ln
                else:
                    s += 1
            motifs.append(notes)
        for bar in range(self.bars):
            if not self.active("mel", bar):
                continue
            for s, d, ln in motifs[(bar // 2) % 2]:
                if s // 8 != bar % 2:
                    continue
                mid = self.deg(d) + m.get("oct", 12)
                dur = ln * self.beat * .5
                inst = m["inst"]
                t0 = bar * 4 + (s % 8) / 2
                if inst == "flute":
                    x = flute(hz(mid), dur * 1.1, self.rng)
                elif inst == "brass":
                    x = brass(hz(mid), dur * 1.05)
                elif inst == "bell":
                    x = bell(hz(mid), dur + .8, 1.0)
                else:
                    x = pluck(hz(mid), dur + .5, .7)
                self.put(x, t0, self.rng.uniform(-.3, .3), gain=m["vol"])

    def stabs(self):
        s = self.c.get("stab")
        if not s:
            return
        for bar in range(self.bars):
            if not self.active("stab", bar):
                continue
            ch = self.chord(bar)
            for st in s["steps"]:
                for j, mm in enumerate(ch):
                    self.put(brass(hz(mm + s.get("oct", 0)), self.beat * 1.2, .03), bar * 4 + st / 2,
                             (-.4, 0, .4)[j], gain=s["vol"])

    def sparkle(self):
        s = self.c.get("spark")
        if not s:
            return
        for bar in range(self.bars):
            if self.rng.random() < s["prob"]:
                d = int(self.rng.integers(4, 12))
                x = bell(hz(self.deg(d) + s.get("oct", 12)), 3.0, 1.5, ratio=s.get("ratio", 3.5))
                self.put(x, bar * 4 + self.rng.uniform(0, 3.5), self.rng.uniform(-.8, .8), gain=s["vol"])

    def drums(self):
        d = self.c.get("drums")
        if not d:
            return
        pat = DRUMS[d["style"]]
        for bar in range(self.bars):
            if not self.active("drums", bar):
                continue
            for inst, steps, g in pat:
                for st in steps:
                    self.put(self._drum(inst), bar * 4 + st / 4, self.rng.uniform(-.2, .2), "drum",
                             d["vol"] * g * self.rng.uniform(.85, 1.0))
            if d.get("fill") and bar % 4 == 3:
                for st in (12, 13, 14, 15):
                    self.put(self._drum("tom_hi" if st < 14 else "tom"), bar * 4 + st / 4, .3 * (st - 13), "drum",
                             d["vol"] * .6)

    def _drum(self, name):
        r = self.rng
        return {"kick": lambda: kick(r), "snare": lambda: snare(r), "hat": lambda: hat(r) * .5,
                "tom": lambda: tom(r, 80, .8), "tom_hi": lambda: tom(r, 130, .5),
                "tom_lo": lambda: tom(r, 55, 1.0), "clap": lambda: clap(r) * .6,
                "shaker": lambda: hat(r, .1, .035) * .4}[name]()

    def beds(self):
        b = self.c.get("bed")
        if not b:
            return
        T = self.n / SR
        t = np.arange(self.n) / SR
        for kind, vol in b.items():
            if kind in ("wind", "waves"):
                lo, hi = (150, 900) if kind == "wind" else (60, 500)
                for ch in range(2):
                    nz = fft_filter(noise(self.rng, self.n), lo, hi, circular=True)
                    lfo = 0.55 + .45 * np.sin(2 * np.pi * (int(self.rng.integers(3, 8)) / T) * t
                                              + self.rng.uniform(0, 6))
                    self.bus["tone"][ch] += nz * lfo * vol * 4
            elif kind == "whisper":
                for _ in range(self.bars * 2):
                    n = int(self.rng.uniform(.5, 1.2) * SR)
                    x = fft_filter(noise(self.rng, n), 1800, 5500) * np.hanning(n) ** 2
                    x *= 1 + .6 * np.sin(2 * np.pi * self.rng.uniform(5, 9) * np.arange(n) / SR)
                    self.put(x, self.rng.uniform(0, self.bars * 4), self.rng.uniform(-1, 1), gain=vol)
            elif kind == "bubbles":
                for _ in range(self.bars * 3):
                    d = .09
                    f0 = self.rng.uniform(300, 700)
                    ph = np.cumsum(2 * np.pi * np.linspace(f0, f0 * 2.6, int(d * SR)) / SR)
                    self.put(np.sin(ph) * exp_env(len(ph), .03, .004), self.rng.uniform(0, self.bars * 4),
                             self.rng.uniform(-.9, .9), gain=vol)
            elif kind == "crackle":
                for _ in range(self.bars * 14):
                    n = int(.02 * SR)
                    x = fft_filter(noise(self.rng, n), 1500, 8000) * exp_env(n, .005, .0003)
                    self.put(x, self.rng.uniform(0, self.bars * 4), self.rng.uniform(-1, 1),
                             gain=vol * self.rng.uniform(.3, 1))
            elif kind == "chirps":
                for _ in range(self.bars):
                    if self.rng.random() < .5:
                        continue
                    t0 = self.rng.uniform(0, self.bars * 4)
                    pan = self.rng.uniform(-.8, .8)
                    f0 = self.rng.uniform(2200, 3600)
                    for k in range(int(self.rng.integers(2, 4))):
                        d = .07
                        f = np.linspace(f0, f0 * self.rng.uniform(.8, 1.3), int(d * SR))
                        self.put(np.sin(np.cumsum(2 * np.pi * f / SR)) * np.hanning(len(f)),
                                 t0 + k * .17, pan, gain=vol)
            elif kind == "drone":
                f = hz(self.c["root"] - 12)
                tt = np.arange(self.n) / SR
                k = round(f * T) / T  # integer cycles over the loop -> seamless
                x = np.sin(2 * np.pi * k * tt) + .5 * np.sin(2 * np.pi * 2 * k * tt) * (.6 + .4 * np.sin(2 * np.pi * 3 / T * tt))
                for ch in range(2):
                    self.bus["tone"][ch] += x * vol

    def render(self):
        for fn in (self.pad, self.bassline, self.arp, self.melody, self.stabs, self.sparkle,
                   self.drums, self.beds):
            fn()
        c = self.c
        out = []
        for ch in range(2):
            rir = reverb_ir(np.random.default_rng(1000 + ch), c["rev_decay"], dark=c.get("rev_dark", 4500))
            tone = self.bus["tone"][ch]
            wet = convolve(tone, rir, circular=True)
            drum = self.bus["drum"][ch]
            drum_wet = convolve(drum, rir, circular=True)
            out.append(tone * (1 - c["rev_mix"] * .5) + wet * c["rev_mix"]
                       + drum + drum_wet * c["rev_mix"] * .4)
        return np.stack(out, axis=1)


# (instrument, 16th steps, gain)
DRUMS = {
    "folk": [("kick", (0, 8), .8), ("shaker", (2, 6, 10, 14), .6), ("clap", (4, 12), .35)],
    "heartbeat": [("tom_lo", (0, 3), .9)],
    "tension": [("tom_lo", (0,), .9), ("tom_hi", (10,), .3)],
    "taiko": [("tom_lo", (0, 8), 1.0), ("tom", (6, 12), .6), ("kick", (0, 8), .5), ("snare", (4, 12), .25)],
    "arena": [("tom_lo", (0, 3, 6, 8, 11), 1.0), ("tom", (4, 12), .8), ("snare", (4, 12), .5),
              ("hat", (2, 6, 10, 14), .4), ("kick", (0, 8), .7)],
    "wastes": [("tom_lo", (0,), 1.0), ("tom", (10,), .35)],
}

SONGS = {
    "haelion_city": dict(root=62, scale=MAJOR, bpm=84, bars=16, prog=[0, 4, 5, 3, 0, 4, 3, 4],
                         pad=dict(vol=.3, att=.7), bass=dict(style="walk", vol=.45),
                         arp=dict(inst="pluck", step=.5, pattern=[0, 1, 2, 1, 3, 2, 1, 2], vol=.4, oct=12),
                         mel=dict(inst="flute", vol=.5, dens=.6, oct=12, bars={4, 5, 6, 7, 12, 13, 14}),
                         drums=dict(style="folk", vol=.4), rev_decay=1.4, rev_mix=.25),
    "greenvale": dict(root=67, scale=LYDIAN, bpm=70, bars=16, prog=[0, 3, 4, 0, 5, 3, 0, 4],
                      pad=dict(vol=.35, att=1.2), bass=dict(style="whole", vol=.3),
                      arp=dict(inst="pluck", step=.5, pattern=[0, 1, 2, 3, 2, 1], vol=.35, oct=12, tau=.9),
                      mel=dict(inst="flute", vol=.45, dens=.45, oct=12, bars={2, 3, 6, 7, 10, 11, 14}),
                      bed=dict(wind=.05, chirps=.12), rev_decay=1.8, rev_mix=.3),
    "crypt_of_whispers": dict(root=49, scale=PHRYGIAN, bpm=60, bars=16, prog=[0, 0, 1, 0, 5, 4, 1, 0],
                              pad=dict(vol=.45, att=2.0, rel=2.0, oct=12), bass=dict(style="whole", vol=.4),
                              spark=dict(prob=.6, vol=.3, oct=24),
                              drums=dict(style="heartbeat", vol=.5),
                              bed=dict(whisper=.25, drone=.12, wind=.04), rev_decay=3.2, rev_mix=.5, rev_dark=3500),
    "sunken_bastion": dict(root=53, scale=MINOR, bpm=76, bars=16, prog=[0, 5, 3, 4, 0, 5, 6, 4],
                           pad=dict(vol=.3, att=1.5, oct=12), bass=dict(style="pulse8", vol=.4),
                           arp=dict(inst="bell", step=.5, pattern=[0, 2, 1, 3, 2, 1], vol=.3, oct=12),
                           drums=dict(style="tension", vol=.5),
                           bed=dict(waves=.12, bubbles=.2), rev_decay=2.4, rev_mix=.4, rev_dark=4000),
    "ashen_sanctum": dict(root=50, scale=HARM_MINOR, bpm=104, bars=24, prog=[0, 5, 3, 4, 0, 5, 6, 4],
                          pad=dict(vol=.25, att=.5, oct=0), bass=dict(style="pulse8", vol=.5),
                          arp=dict(inst="pluck", step=.25, pattern=[0, 1, 2, 3, 2, 1, 2, 3], vol=.25, oct=24),
                          mel=dict(inst="brass", vol=.35, dens=.55, oct=12, bars=set(range(4, 11)) | set(range(14, 21))),
                          stab=dict(steps=(0,), vol=.14, oct=0),
                          drums=dict(style="taiko", vol=.6, fill=True),
                          bed=dict(crackle=.15), rev_decay=2.2, rev_mix=.3),
    "arena_ring": dict(root=52, scale=PHRYG_DOM, bpm=108, bars=24, prog=[0, 0, 1, 0, 0, 5, 1, 0],
                       pad=dict(vol=.18, att=.3, oct=0), bass=dict(style="pulse8", vol=.45),
                       mel=dict(inst="brass", vol=.3, dens=.4, oct=12, bars=set(range(8, 16))),
                       stab=dict(steps=(0, 3, 5), vol=.14, oct=12),
                       drums=dict(style="arena", vol=.8, fill=True), rev_decay=1.2, rev_mix=.2),
    "ember_wastes": dict(root=45, scale=PHRYGIAN, bpm=56, bars=16, prog=[0, 0, 1, 0, 0, 5, 1, 0],
                         pad=dict(vol=.4, att=3.0, rel=3.0, oct=12), bass=dict(style="whole", vol=.4),
                         mel=dict(inst="pluck", vol=.35, dens=.3, oct=12, bars={4, 5, 10, 11}),
                         spark=dict(prob=.35, vol=.18, oct=24, ratio=5.4),
                         drums=dict(style="wastes", vol=.5),
                         bed=dict(wind=.12, drone=.12), rev_decay=3.0, rev_mix=.4, rev_dark=3500),
    "forest_isle": dict(root=50, scale=DORIAN, bpm=54, bars=16, prog=[0, 5, 3, 4, 0, 5, 1, 4],
                        pad=dict(vol=.4, att=2.0, rel=2.0, oct=0), bass=dict(style="whole", vol=.3),
                        mel=dict(inst="bell", vol=.3, dens=.3, oct=12, bars={2, 3, 6, 7, 10, 11, 14}),
                        spark=dict(prob=.4, vol=.15, oct=24), bed=dict(drone=.08),
                        rev_decay=3.0, rev_mix=.45, rev_dark=3800),
    "forest_isle_action": dict(root=50, scale=DORIAN, bpm=54, bars=16, prog=[0, 5, 3, 4, 0, 5, 1, 4],
                               seed_name="forest_isle", action_of="forest_isle",
                               pad=dict(vol=.3, att=1.0, rel=1.5, oct=0), bass=dict(style="pulse8", vol=.4),
                               arp=dict(inst="pluck", step=.5, pattern=[0, 1, 2, 3, 2, 1, 2, 3], vol=.25, oct=12, tau=.5),
                               mel=dict(inst="bell", vol=.3, dens=.3, oct=12, bars={2, 3, 6, 7, 10, 11, 14}),
                               drums=dict(style="tension", vol=.55), bed=dict(drone=.08),
                               rev_decay=2.4, rev_mix=.35, rev_dark=3800),
    "menu": dict(root=60, scale=MAJOR, bpm=72, bars=16, prog=[0, 5, 3, 4, 0, 3, 4, 0],
                 pad=dict(vol=.35, att=1.0), bass=dict(style="whole", vol=.3),
                 arp=dict(inst="pluck", step=1.0, pattern=[0, 2, 1, 3], vol=.4, oct=12, tau=1.2),
                 mel=dict(inst="bell", vol=.4, dens=.5, oct=12, bars={4, 5, 6, 7, 12, 13, 14}),
                 rev_decay=2.0, rev_mix=.3),
}
