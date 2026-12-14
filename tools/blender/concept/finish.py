"""System-python post step: PNG -> JPG q90, histogram report, optional labels (birds-eye) and scale-sheet annotations."""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT = "C:/Windows/Fonts/segoeui.ttf"
FONTB = "C:/Windows/Fonts/segoeuib.ttf"


def f(sz, bold=False):
    try:
        return ImageFont.truetype(FONTB if bold else FONT, sz)
    except OSError:
        return ImageFont.load_default()


def stats(im):
    a = np.asarray(im.convert("L"), dtype=np.float32)
    return dict(mean=round(float(a.mean()), 1), p1=round(float(np.percentile(a, 1)), 1), p50=round(float(np.percentile(a, 50)), 1),
                p99=round(float(np.percentile(a, 99)), 1), crushed=round(float((a < 8).mean() * 100), 1), clipped=round(float((a > 250).mean() * 100), 1))


def tag(d, xy, text, font, fill=(255, 238, 205), bg=(14, 14, 20, 190), anchor="la"):
    x, y = xy
    l, t, r, b = d.textbbox((x, y), text, font=font, anchor=anchor)
    d.rectangle((l - 8, t - 4, r + 8, b + 4), fill=bg)
    d.text((x, y), text, font=font, fill=fill, anchor=anchor)


def labels_birdseye(im, path):
    j = json.load(open(path))
    d = ImageDraw.Draw(im, "RGBA")
    names = {"capital": "Capital: main tree 110 m", "lake": "Lake", "fall": "Waterfall (about 55 m drop)",
             "Zone 1 (lv 1-4)": "Zone 1 outpost (lv 1-4)", "Zone 2 (lv 4-7)": "Zone 2 outpost (lv 4-7)", "Zone 3 (lv 7-10)": "Zone 3 outpost (lv 7-10)"}
    off = {"capital": (0, -95), "lake": (-150, 20), "fall": (150, -30), "Zone 1 (lv 1-4)": (60, 95),
           "Zone 2 (lv 4-7)": (150, 60), "Zone 3 (lv 7-10)": (-150, -55)}
    sc = im.width / 1280.0
    for k, (x, y) in j.items():
        if not (0 < x < im.width and 0 < y < im.height):
            continue
        dx, dy = off.get(k, (0, -60))
        tx, ty = x + dx * sc, y + dy * sc
        d.line((x, y, tx, ty), fill=(255, 220, 150, 230), width=2)
        d.ellipse((x - 5, y - 5, x + 5, y + 5), outline=(255, 220, 150, 255), width=2)
        tag(d, (tx, ty), names.get(k, k), f(int(22 * sc), True), anchor="mm")
    tag(d, (im.width // 2, im.height - 30 * sc), "The starting island: about 1.5 x 1.5 km, cliff rim about 70 m high, canopy 60-100 m", f(int(22 * sc)), anchor="mm")
    W, H = im.size
    bx, by, bl = 60, H - 60, 500 * (W / 1920) * 1.0
    return d


def main():
    mode = sys.argv[1]
    if mode == "jpg":
        src, dst = sys.argv[2], sys.argv[3]
        im = Image.open(src).convert("RGB")
        if len(sys.argv) > 4:
            labels_birdseye(im, sys.argv[4])
        im.save(dst, "JPEG", quality=90, subsampling=0)
        print(os.path.basename(dst), im.size, stats(im))
    elif mode == "sheet":
        main_png, zoom_png, dst = sys.argv[2:5]
        im = Image.open(main_png).convert("RGB")
        zm = Image.open(zoom_png).convert("RGB").resize((760, 428), Image.LANCZOS)
        W, H = im.size
        ppm = W / 282.0
        gy = H / 2 + 62 * ppm
        cx = lambda x: W / 2 + (x - 12) * ppm
        cy = lambda z: gy - z * ppm
        d = ImageDraw.Draw(im, "RGBA")
        for z in range(10, 121, 10):
            d.line((0, cy(z), W, cy(z)), fill=(255, 255, 255, 40 if z % 50 else 90), width=1)
            d.text((W - 10, cy(z) - 2), f"{z} m", font=f(20), fill=(255, 255, 255, 230), anchor="rb")
        marks = [(-25, 60, "tree 60 m", 6.5), (15, 100, "tree 100 m", 13.0), (100, 110, "main tree 110 m", 13.0)]
        for x, h, lab, dia in marks:
            xx = cx(x - 14 if x < 90 else x - 46)
            d.line((xx, cy(0), xx, cy(h)), fill=(255, 220, 120, 255), width=3)
            d.line((xx - 8, cy(h), xx + 8, cy(h)), fill=(255, 220, 120, 255), width=3)
            tag(d, (xx + 12 if x == 15 else xx - 10, cy(h) + 6), lab, f(24, True), anchor="la" if x == 15 else "ra")
            tag(d, (xx - 10, cy(0) - 52), f"trunk {dia:g} m", f(20), anchor="ra")
        for z, name in ((9, "L1 9 m"), (21, "L2 21 m: hall 25x12 m"), (36, "L3 36 m: plaza 25 m"), (52, "L4 52 m"), (68, "L5 68 m")):
            d.line((cx(100) + 38, cy(z), cx(100) + 100, cy(z)), fill=(120, 255, 200, 255), width=2)
            tag(d, (cx(100) + 104, cy(z)), name, f(20), anchor="lm", fill=(190, 255, 225))
        im.paste(zm, (24, 24))
        d = ImageDraw.Draw(im, "RGBA")
        d.rectangle((24, 24, 24 + 760, 24 + 428), outline=(255, 255, 255, 255), width=3)
        tag(d, (36, 34), "Detail 0-29 m: hero, hut, great hall", f(22, True))
        zppm = 760 / 52.0
        zx = lambda x: 24 + 380 + (x + 82) * zppm
        zy = lambda z: 24 + 214 + (12 - z) * zppm
        d.line((zx(-60), zy(0), zx(-60), zy(11.7)), fill=(255, 220, 120, 255), width=3)
        tag(d, (zx(-59.3), zy(6)), "11.7 m", f(20, True), anchor="lm")
        d.line((zx(-84.5), zy(-1.2), zx(-59.5), zy(-1.2)), fill=(255, 220, 120, 255), width=3)
        tag(d, (zx(-72), zy(-1.2) + 6), "25 m", f(20, True), anchor="ma")
        d.line((zx(-98), zy(0), zx(-98), zy(6.8)), fill=(255, 220, 120, 255), width=3)
        tag(d, (zx(-98.5), zy(3.4)), "6.8 m", f(20, True), anchor="rm")
        d.line((zx(-104), zy(0), zx(-104), zy(1.87)), fill=(120, 255, 200, 255), width=3)
        tag(d, (zx(-104.5), zy(0.9)), "1.87 m", f(20, True), anchor="rm")
        tag(d, (W // 2, H - 44), "Scale sheet (C-070): all objects in true metres, orthographic side view. Bridge deck 2.4 m wide, ramp 3.4 m wide at 1:6.", f(24), anchor="ms")
        im.save(dst, "JPEG", quality=90, subsampling=0)
        print(os.path.basename(dst), im.size, stats(im))


main()
