"""Generate all game audio deterministically.

Usage: python tools/audio/build.py [filter]   (filter = substring of an event/region name)
"""
import json
import sys
import zlib
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dsp  # noqa: E402
import ambience  # noqa: E402
import music  # noqa: E402
import sfx  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "client" / "assets" / "audio"
SFX_RMS, MUSIC_RMS, AMB_RMS = -16.0, -20.0, -20.0
MUSIC_VOLUME_DB = 0.0


def seed(name):
    return zlib.crc32(name.encode())


def write_ogg(path, data, quality=0.4):
    path.parent.mkdir(parents=True, exist_ok=True)
    with sf.SoundFile(str(path), "w", samplerate=dsp.SR, channels=data.ndim if data.ndim == 1 else data.shape[1],
                      format="OGG", subtype="VORBIS", compression_level=quality) as f:
        data = data.astype(np.float32)
        for i in range(0, len(data), 8192):  # one huge write overflows libsndfile's stack on Windows
            f.write(data[i:i + 8192])


def build_sfx(name):
    fn = sfx.EVENTS[name][0]
    x = fn(np.random.default_rng(seed(name)))
    x = dsp.finalize(x, SFX_RMS, fin=0.002, fout=0.012)
    write_ogg(OUT / "sfx" / f"{name}.ogg", x)


def build_music(name):
    cfg = music.SONGS[name]
    song = music.Song(cfg, seed(cfg.get("seed_name", name)))  # variants share the melody seed
    x = song.render()
    x = x - x.mean(axis=0)
    x = dsp.finalize(x, MUSIC_RMS, fin=0, fout=0)  # no fades: the loop must stay continuous
    write_ogg(OUT / "music" / f"{name}.ogg", x)


def build_ambience(name):
    x = ambience.AMBIENCE[name][0](np.random.default_rng(seed(name)))
    x = x - x.mean(axis=0)
    x = dsp.finalize(x, AMB_RMS, fin=0, fout=0)  # seamless loop: no fades
    write_ogg(OUT / "ambience" / f"{name}.ogg", x, 0.3)


def music_entry(n, cfg):
    e = {"file": f"music/{n}.ogg", "volume_db": MUSIC_VOLUME_DB}
    if "action_of" in cfg:
        e["variant_of"] = cfg["action_of"]
    return e


def manifest():
    return {
        "sfx": {n: {"file": f"sfx/{n}.ogg", "volume_db": v, "pitch_jitter": j}
                for n, (_, v, j) in sfx.EVENTS.items()},
        "music": {n: music_entry(n, c) for n, c in music.SONGS.items()},
        "ambience": {n: {"file": f"ambience/{n}.ogg", "volume_db": v, "loop": True, "category": "ambience",
                         "stereo": st} for n, (_, v, st) in ambience.AMBIENCE.items()},
    }


def main():
    flt = sys.argv[1] if len(sys.argv) > 1 else ""
    for n in sfx.EVENTS:
        if flt in n:
            build_sfx(n)
            print("sfx", n)
    for n in ambience.AMBIENCE:
        if flt in n:
            build_ambience(n)
            print("ambience", n)
    for n in music.SONGS:
        if flt in n:
            build_music(n)
            print("music", n)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "manifest.json").write_text(json.dumps(manifest(), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
