"""Hero review sheets: before/after, contact sheet, stage progression, silhouettes.

python tools/blender/reference/hero_sheets.py [--base docs/art_review/hero_human] [--out <dir>] [--final 07_materials]

Reads <base>/<stage>/<view>.png or .webp (stage folders: baseline, 01_body ... 07_materials).
Writes before_after / contact_sheet / progression / silhouettes to --out (default <base>/final) as WebP.
"""
import argparse
import os

from PIL import Image, ImageDraw, ImageFont

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
BASE = os.path.join(REPO, "docs", "art_review", "hero_human")
OUT = os.path.join(BASE, "final")
MAX_SIDE = 2400
GREY = (128, 128, 128)
LABEL_BG = (45, 45, 45)
LABEL_FG = (255, 255, 255)
TEXT_DARK = (25, 25, 25)
MISSING_FG = (255, 230, 120)
GAP = 16
LH = 56
HEADER_H = 64

STAGES = [
    ("baseline", "baseline"), ("body", "01_body"), ("head", "02_head"),
    ("hair", "03_hair"), ("eyes", "03b_eyes"), ("hands", "04_hands"),
    ("clothing", "05_clothing"), ("boots", "06_boots"), ("materials", "07_materials"),
]
FINAL = "07_materials"
CONTACT_VIEWS = ["front", "threequarter", "face", "face34", "eyes", "hands_l", "hands_r",
                 "cloth", "cloth_legs", "feet34", "nose_side", "iso12", "iso20"]
VIEW_ORDER = ["front", "threequarter", "face", "face34", "iso12", "iso20", "hands_l", "hands_r",
              "cloth", "cloth_legs", "back", "left", "right", "iso30", "sil_front", "sil_side", "sil64"]
SIL_VIEWS = ["sil_front", "sil_side", "sil64"]
SIL_LATER = "05_clothing"


def font(size):
    return ImageFont.load_default(size=size)


F_HEAD = font(34)
F_LABEL = font(28)


EXTS = (".webp", ".png")


def views_in(folder):
    d = os.path.join(BASE, folder)
    return {os.path.splitext(f)[0] for f in os.listdir(d) if f.lower().endswith(EXTS)}


def load(folder, view):
    p = next((q for q in (os.path.join(BASE, folder, view + e) for e in EXTS) if os.path.isfile(q)), None)
    if p is None:
        return None
    im = Image.open(p).convert("RGBA")
    bg = Image.new("RGBA", im.size, GREY + (255,))
    bg.alpha_composite(im)
    return bg.convert("RGB")


def fit(im, w, h):
    s = min(w / im.width, h / im.height)
    return im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)


def panel(canvas, draw, x, y, w, h, img, label):
    draw.rectangle([x, y, x + w, y + LH], fill=LABEL_BG)
    draw.text((x + 12, y + 12), label, font=F_LABEL, fill=LABEL_FG)
    if img is None:
        draw.text((x + 12, y + LH + h // 2 - 20), "not rendered in this stage", font=F_LABEL, fill=MISSING_FG)
        return
    fi = fit(img, w, h)
    canvas.paste(fi, (x + (w - fi.width) // 2, y + LH + (h - fi.height) // 2))


def header(draw, text, width):
    draw.text((GAP, GAP + 6), text, font=F_HEAD, fill=TEXT_DARK)


def finalize(canvas, name):
    if max(canvas.size) > MAX_SIDE:
        s = MAX_SIDE / max(canvas.size)
        canvas = canvas.resize((round(canvas.width * s), round(canvas.height * s)), Image.LANCZOS)
    path = os.path.join(OUT, name)
    canvas.save(path, quality=88, method=6)
    print("wrote", path, canvas.size)


def main():
    os.makedirs(OUT, exist_ok=True)
    base_views = views_in("baseline")
    final_views = views_in(FINAL)

    # 1. before_after
    ba_views = [v for v in VIEW_ORDER if v in base_views and v in final_views]
    print("before_after views:", ba_views)
    print("baseline-only (skipped):", sorted(base_views - final_views))
    BW = BH = 420
    W = GAP + BW + GAP + BW + GAP
    H = HEADER_H + len(ba_views) * (LH + BH + GAP) + GAP
    canvas = Image.new("RGB", (W, H), GREY)
    draw = ImageDraw.Draw(canvas)
    header(draw, "Hero human: baseline (BEFORE) vs 07_materials (AFTER)", W)
    y = HEADER_H
    for v in ba_views:
        panel(canvas, draw, GAP, y, BW, BH, load("baseline", v), f"BEFORE  baseline / {v}")
        panel(canvas, draw, GAP + BW + GAP, y, BW, BH, load(FINAL, v), f"AFTER  {FINAL} / {v}")
        y += LH + BH + GAP
    finalize(canvas, "before_after.webp")

    # 2. contact_sheet
    cols, CW, CH = 4, 900, 900
    rows = -(-len(CONTACT_VIEWS) // cols)
    W = GAP + cols * (CW + GAP)
    H = HEADER_H + rows * (LH + CH + GAP) + GAP
    canvas = Image.new("RGB", (W, H), GREY)
    draw = ImageDraw.Draw(canvas)
    header(draw, f"Hero human final renders ({FINAL})", W)
    missing = [v for v in CONTACT_VIEWS if v not in final_views]
    print("contact_sheet missing from", FINAL, ":", missing)
    for i, v in enumerate(CONTACT_VIEWS):
        r, c = divmod(i, cols)
        x = GAP + c * (CW + GAP)
        yy = HEADER_H + r * (LH + CH + GAP)
        panel(canvas, draw, x, yy, CW, CH, load(FINAL, v), v)
    finalize(canvas, "contact_sheet.webp")

    # 3. progression
    PW, PH = 400, 640
    cols = len(STAGES)
    W = GAP + cols * (PW + GAP)
    H = HEADER_H + LH + PH + 2 * GAP
    canvas = Image.new("RGB", (W, H), GREY)
    draw = ImageDraw.Draw(canvas)
    header(draw, "Progression by stage (threequarter; front where threequarter is absent)", W)
    for i, (label, folder) in enumerate(STAGES):
        present = views_in(folder)
        view = "threequarter" if "threequarter" in present else "front"
        if view != "threequarter":
            print("progression: stage", folder, "uses", view, "(no threequarter)")
        if view not in present:
            print("progression: stage", folder, "has neither threequarter nor front")
        x = GAP + i * (PW + GAP)
        panel(canvas, draw, x, HEADER_H, PW, PH, load(folder, view), f"{label} [{view}]")
    finalize(canvas, "progression.webp")

    # 4. silhouettes
    sil_base = [v for v in SIL_VIEWS if v in base_views]
    sil_later = [v for v in SIL_VIEWS if v in views_in(SIL_LATER)]
    rows_sil = [v for v in SIL_VIEWS if v in sil_base and v in sil_later]
    print("silhouette rows:", rows_sil, "| missing in", SIL_LATER, ":", sorted(set(SIL_VIEWS) - set(sil_later)))
    if rows_sil:
        SW, SH = 560, 700
        W = GAP + SW + GAP + SW + GAP
        H = HEADER_H + len(rows_sil) * (LH + SH + GAP) + GAP
        canvas = Image.new("RGB", (W, H), GREY)
        draw = ImageDraw.Draw(canvas)
        header(draw, f"Silhouettes: baseline (BEFORE) vs {SIL_LATER} (AFTER)", W)
        y = HEADER_H
        for v in rows_sil:
            panel(canvas, draw, GAP, y, SW, SH, load("baseline", v), f"BEFORE  baseline / {v}")
            panel(canvas, draw, GAP + SW + GAP, y, SW, SH, load(SIL_LATER, v), f"AFTER  {SIL_LATER} / {v}")
            y += LH + SH + GAP
        finalize(canvas, "silhouettes.webp")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--out", default="")
    ap.add_argument("--final", default=FINAL)
    ap.add_argument("--max-side", type=int, default=MAX_SIDE)
    a = ap.parse_args()
    BASE, FINAL, MAX_SIDE = a.base, a.final, a.max_side
    OUT = a.out or os.path.join(BASE, "final")
    main()
