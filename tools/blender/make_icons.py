"""Render item icons: python tools/blender/make_icons.py [item_base_filter ...]

Writes client/assets/generated/icons/<item base id>.png (128x128, transparent) from the built GLBs
(run build.py first) and painted shapes for rings and materials. Set BLENDER to override the executable.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_BLENDER = r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"


def main() -> int:
    blender = os.environ.get("BLENDER", DEFAULT_BLENDER)
    if not Path(blender).exists():
        print(f"Blender not found: {blender} (set BLENDER)")
        return 1
    cmd = [blender, "-b", "--factory-startup", "-noaudio", "--python-exit-code", "1",
           "--python-expr", f"import sys; sys.path.insert(0, {str(ROOT)!r})",
           "-P", str(ROOT / "icons" / "render_icons.py"), "--", *sys.argv[1:]]
    r = subprocess.run(cmd, capture_output=True, text=True)
    print("\n".join(l for l in r.stdout.splitlines() if l.startswith("[hae]")))
    if r.returncode != 0:
        print("\n".join(r.stderr.splitlines()[-15:]))
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
