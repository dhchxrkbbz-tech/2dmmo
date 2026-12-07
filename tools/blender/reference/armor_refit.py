"""Refit all 22 armor pieces to the current hero, then run the fit check (and optionally the review sheets).

    python tools/blender/reference/armor_refit.py [--review] [piece_filter ...]

Hero GLB: env HERO_GLB, else tools/blender/out_tmp/humanoid_base.glb, else the committed
client/assets/generated/characters/humanoid_base.glb (see hae/armor_fit.py). Every build re-measures it.
Same as: python tools/blender/build.py helmet_ chest_ gloves_ boots_  +  reference/armor_fit_check.py.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    args = sys.argv[1:]
    review = "--review" in args
    filters = [a for a in args if a != "--review"] or ["helmet_", "chest_", "gloves_", "boots_"]
    py = sys.executable
    rc = subprocess.call([py, str(ROOT / "build.py"), *filters])
    rc |= subprocess.call([py, str(ROOT / "reference" / "armor_fit_check.py"), *filters])
    if review:
        rc |= subprocess.call([py, str(ROOT / "reference" / "armor_review.py")])
    return rc


if __name__ == "__main__":
    sys.exit(main())
