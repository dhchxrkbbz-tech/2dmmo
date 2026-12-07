"""Build every asset: python tools/blender/build.py [name_filter ...]

Runs tools/blender/<category>/<name>.py headless and writes
client/assets/generated/<category>/<name>.glb.
Set BLENDER to override the Blender executable path.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parents[1] / "client" / "assets" / "generated"
CATEGORIES = ["characters", "npcs", "armor", "weapons", "mobs", "props", "terrain", "projectiles"]
DEFAULT_BLENDER = r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"


def main() -> int:
    blender = os.environ.get("BLENDER", DEFAULT_BLENDER)
    if not Path(blender).exists():
        print(f"Blender not found: {blender} (set BLENDER)")
        return 1
    filters = sys.argv[1:]
    failed = []
    built = 0
    for cat in CATEGORIES:
        for script in sorted((ROOT / cat).glob("*.py")):
            name = script.stem
            if filters and not any(f in name for f in filters):
                continue
            out = OUT / cat / f"{name}.glb"
            cmd = [blender, "-b", "--factory-startup", "-noaudio", "-t", os.environ.get("BLENDER_THREADS", "0"),
                   "--python-exit-code", "1",
                   "--python-expr", f"import sys; sys.path.insert(0, {str(ROOT)!r})",
                   "-P", str(script), "--", "--out", str(out)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode != 0 or not out.exists():
                failed.append(name)
                print(f"FAIL {name}\n" + "\n".join(r.stderr.splitlines()[-15:]))
            else:
                built += 1
                info = [l for l in r.stdout.splitlines() if l.startswith("[hae]")]
                print(f"ok   {name}  {' '.join(info)}")
    print(f"{built} built, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
