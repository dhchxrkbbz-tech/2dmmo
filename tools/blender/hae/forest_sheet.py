"""Compose the review sheet of the four giant trees (renders from client/tests/forest_shots.gd -- sheet).
Run with the system python:  python tools/blender/hae/forest_sheet.py [dir with the sheet_*.jpg renders]"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

D = Path(__file__).resolve().parents[3] / "docs" / "art_review" / "forest"
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else D
NAMES = ["giant_tree_01  92 m, mid trunk 11 m", "giant_tree_02  78 m, 8 m, forked", "giant_tree_03  88 m, 12.5 m, hollows", "giant_tree_04  62 m, 6.5 m"]


def main():
    wide = Image.open(SRC / "sheet_wide.jpg").crop((0, 40, 1920, 850))
    out = Image.new("RGB", (1920, 1080))
    out.paste(wide, (0, 0))
    d = ImageDraw.Draw(out)
    for i in range(4):
        b = Image.open(SRC / f"sheet_base{i + 1}.jpg").resize((480, 270), Image.LANCZOS)
        out.paste(b, (i * 480, 810))
        d.rectangle((i * 480, 810, i * 480 + 330, 828), fill=(12, 12, 16))
        d.text((i * 480 + 6, 812), NAMES[i], fill=(220, 220, 210))
    out.save(D / "forest_trees_sheet.jpg", quality=90)
    print("wrote", D / "forest_trees_sheet.jpg")


if __name__ == "__main__":
    main()
