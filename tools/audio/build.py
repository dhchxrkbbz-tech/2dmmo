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
import music  # noqa: E402
import sfx  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "client" / "assets" / "audio"
SFX_RMS, MUSIC_RMS = -16.0, -20.0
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
    song = music.Song(music.SONGS[name], seed(name))
    x = song.render()
    x = x - x.mean(axis=0)
    x = dsp.finalize(x, MUSIC_RMS, fin=0, fout=0)  # no fades: the loop must stay continuous
    write_ogg(OUT / "music" / f"{name}.ogg", x)


def manifest():
    return {
        "sfx": {n: {"file": f"sfx/{n}.ogg", "volume_db": v, "pitch_jitter": j}
                for n, (_, v, j) in sfx.EVENTS.items()},
        "music": {n: {"file": f"music/{n}.ogg", "volume_db": MUSIC_VOLUME_DB} for n in music.SONGS},
    }


def main():
    flt = sys.argv[1] if len(sys.argv) > 1 else ""
    for n in sfx.EVENTS:
        if flt in n:
            build_sfx(n)
            print("sfx", n)
    for n in music.SONGS:
        if flt in n:
            build_music(n)
            print("music", n)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "manifest.json").write_text(json.dumps(manifest(), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
