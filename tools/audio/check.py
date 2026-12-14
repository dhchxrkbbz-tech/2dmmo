"""Validate client/assets/audio: manifest <-> files, peak, duration, DC, edges, loop seam.

Usage: python tools/audio/check.py   (exit code 1 on any failure)
"""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2] / "client" / "assets" / "audio"
REQUIRED_SFX = """hit crit swing bow_shot cast heal death level_up loot_pickup gold quest_accept
quest_complete craft enhance_ok enhance_fail ui_click ui_open ui_error footstep_grass footstep_stone
boss_phase arena_countdown""".split()
REQUIRED_MUSIC = """haelion_city greenvale crypt_of_whispers sunken_bastion ashen_sanctum arena_ring
ember_wastes menu forest_isle forest_isle_action""".split()
REQUIRED_AMBIENCE = "torch stream waterfall lake_shore forest_dusk".split()
PEAK_MAX_DB = -1.0
SR = 44100
errors = []


def db(v):
    return 20 * np.log10(max(v, 1e-9))


def fail(msg):
    errors.append(msg)
    print("  FAIL", msg)


def rms_active(x):
    m = np.abs(x) > 10 ** (-50 / 20) * np.abs(x).max()
    return db(np.sqrt(np.mean(x[m] ** 2)))


def load(rel, channels):
    p = ROOT / rel
    if not p.is_file():
        fail(f"{rel}: missing file")
        return None
    x, sr = sf.read(str(p), always_2d=True)
    if sr != SR:
        fail(f"{rel}: samplerate {sr}")
    if x.shape[1] != channels:
        fail(f"{rel}: {x.shape[1]} channels, expected {channels}")
    return x


def common(rel, x):
    peak = db(np.abs(x).max())
    dc = float(np.abs(x.mean(axis=0)).max())
    if peak > PEAK_MAX_DB:
        fail(f"{rel}: peak {peak:.2f} dBFS > {PEAK_MAX_DB}")
    if dc > 0.005:
        fail(f"{rel}: DC offset {dc:.4f}")
    return peak, dc


def main():
    man = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    for ev in REQUIRED_SFX:
        if ev not in man["sfx"]:
            fail(f"manifest: sfx '{ev}' missing")
    for r in REQUIRED_MUSIC:
        if r not in man["music"]:
            fail(f"manifest: music '{r}' missing")
    for a in REQUIRED_AMBIENCE:
        if a not in man.get("ambience", {}):
            fail(f"manifest: ambience '{a}' missing")
    listed = ({e["file"] for e in man["sfx"].values()} | {e["file"] for e in man["music"].values()}
              | {e["file"] for e in man.get("ambience", {}).values()})
    for f in sorted(ROOT.rglob("*.ogg")):
        if f.relative_to(ROOT).as_posix() not in listed:
            fail(f"{f.relative_to(ROOT).as_posix()}: file not in manifest")

    print("SFX (mono):")
    for name, e in man["sfx"].items():
        if not {"file", "volume_db", "pitch_jitter"} <= set(e):
            fail(f"sfx {name}: manifest keys")
        x = load(e["file"], 1)
        if x is None:
            continue
        x = x[:, 0]
        dur = len(x) / SR
        peak, dc = common(e["file"], x[:, None])
        edge = max(abs(x[0]), abs(x[-1]))
        if not 0.03 <= dur <= 3.0:
            fail(f"{name}: duration {dur:.2f}s")
        if edge > 0.01:
            fail(f"{name}: click risk, edge sample {edge:.4f}")
        print(f"  {name:16s} {dur:5.2f}s peak {peak:6.2f} dB  rms {rms_active(x):6.1f} dB  edge {edge:.4f}")

    print("Music (stereo loops):")
    w = SR  # 1 s windows: a single downbeat must not dominate
    for name, e in man["music"].items():
        if "volume_db" not in e:
            fail(f"music {name}: manifest keys")
        x = load(e["file"], 2)
        if x is None:
            continue
        dur = len(x) / SR
        peak, dc = common(e["file"], x)
        if not 40 <= dur <= 90:
            fail(f"{name}: duration {dur:.1f}s outside 40-90")
        m = x.mean(axis=1)
        step = np.abs(np.diff(m))
        jump = abs(m[0] - m[-1])  # wrap-around step vs. typical step
        lim = max(8 * np.percentile(step, 99.9), 0.01)
        ra, rb = db(np.sqrt(np.mean(m[:w] ** 2))), db(np.sqrt(np.mean(m[-w:] ** 2)))
        if jump > lim:
            fail(f"{name}: seam step {jump:.4f} > {lim:.4f}")
        if abs(ra - rb) > 3.0:
            fail(f"{name}: seam rms mismatch {ra:.1f} vs {rb:.1f} dB")
        print(f"  {name:18s} {dur:5.1f}s peak {peak:6.2f} dB  rms {db(np.sqrt(np.mean(m ** 2))):6.1f} dB  "
              f"seam step {jump:.4f} (lim {lim:.4f})  rms head/tail {ra:.1f}/{rb:.1f} dB")

    print("Ambience loops:")
    for name, e in man.get("ambience", {}).items():
        if not {"file", "volume_db", "loop", "category"} <= set(e) or e["loop"] is not True:
            fail(f"ambience {name}: manifest keys")
        x = load(e["file"], 2 if e.get("stereo") else 1)
        if x is None:
            continue
        dur = len(x) / SR
        peak, dc = common(e["file"], x)
        if not 4 <= dur <= 30:
            fail(f"{name}: duration {dur:.1f}s outside 4-30")
        m = x.mean(axis=1)
        step = np.abs(np.diff(m))
        jump = abs(m[0] - m[-1])
        lim = max(8 * np.percentile(step, 99.9), 0.01)
        if jump > lim:
            fail(f"{name}: seam step {jump:.4f} > {lim:.4f}")
        print(f"  {name:12s} {dur:5.1f}s peak {peak:6.2f} dB  rms {rms_active(m):6.1f} dB  seam step {jump:.4f} (lim {lim:.4f})")

    total = sum(f.stat().st_size for f in ROOT.rglob("*.ogg")) / 1e6
    print(f"Total ogg size: {total:.1f} MB")
    print("RESULT:", "FAIL (%d)" % len(errors) if errors else "OK")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
