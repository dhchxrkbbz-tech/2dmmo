"""Rewrites the .import files of the generated 3D textures (props, armor, characters, mobs, npcs, weapons, projectiles)
to VRAM Compressed (BPTC, mipmaps). Godot otherwise keeps them lossless and the GPU upload converts RGB8 to RGBA8.
UI icons and terrain layers stay lossless. Run after new assets are generated, then reimport once:
    python tools/set_texture_compression.py [--check]
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent / "client" / "assets" / "generated"
DIRS = ["props", "armor", "characters", "mobs", "npcs", "weapons", "projectiles"]
WANT = {"compress/mode": "2", "compress/high_quality": "true", "mipmaps/generate": "true"}


def rewrite(text: str) -> str:
    for key, val in WANT.items():
        text = re.sub(r"^%s=.*$" % re.escape(key), "%s=%s" % (key, val), text, flags=re.M)
    return text


def main() -> int:
    check = "--check" in sys.argv
    changed = 0
    for d in DIRS:
        for f in sorted((ROOT / d).glob("*.import")):
            if not f.name.endswith((".webp.import", ".png.import")):
                continue
            raw = f.read_bytes().decode("utf-8")
            new = rewrite(raw.replace("\r\n", "\n"))
            if new != raw.replace("\r\n", "\n"):
                changed += 1
                if not check:
                    f.write_bytes(new.encode("utf-8"))
    print("%d .import files %s" % (changed, "need changes" if check else "rewritten"))
    return 1 if check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
