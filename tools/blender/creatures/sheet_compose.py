"""python sheet_compose.py <tiles_dir> <out.jpg> <id> [<id> ...]: one row per id (front, 3/4, run, attack)."""
import os
import sys

from PIL import Image

d, out, ids = sys.argv[1], sys.argv[2], sys.argv[3:]
rows = []
for i in ids:
    tiles = [Image.open(os.path.join(d, f"{i}_{v}.png")).convert("RGB") for v in ("front", "tq", "run", "attack", "head")]
    w, h = tiles[0].size
    row = Image.new("RGB", (w * 4 + 450, h))
    for k, t in enumerate(tiles):
        row.paste(t, (k * w, 0 if k < 4 else 125))
    rows.append(row)
cols = 2 if len(rows) > 2 else 1
w, h = rows[0].size
sheet = Image.new("RGB", (w * cols, h * ((len(rows) + cols - 1) // cols)))
for k, r in enumerate(rows):
    sheet.paste(r, ((k % cols) * w, (k // cols) * h))
sheet.thumbnail((2400, 2400))
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
sheet.save(out, quality=88)
