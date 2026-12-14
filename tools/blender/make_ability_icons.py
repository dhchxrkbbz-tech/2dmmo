"""Paints the 128 px ability icons of the hotbar (C-077): python tools/blender/make_ability_icons.py

Every ability a class can put on its bar plus the auto-attack gets one icon in client/assets/generated/icons/abilities/<id>.png:
a class-tinted painted background (warrior red, ranger green, mage blue), one bold symbol with a soft glow and a gold frame with
a thin blue inner line, like the item icons. Drawn at 4x and downsampled. Needs Pillow and numpy; deterministic.
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parents[2] / "client" / "assets" / "generated" / "icons" / "abilities"
SIZE = 128
SS = 4
S = SIZE * SS
TINT = {"warrior": (170, 60, 46), "ranger": (64, 136, 66), "mage": (70, 90, 190), "any": (150, 130, 80)}
GOLD = (226, 188, 92)
GOLD_DARK = (120, 86, 30)
BLUE = (96, 150, 230)
STEEL = (214, 222, 232)
WOOD = (150, 98, 52)
FIRE = (255, 150, 40)
ICE = (190, 236, 255)
HOLY = (255, 244, 170)
ARCANE = (214, 150, 255)
HEAL = (120, 235, 140)


def P(x: float, y: float) -> tuple[float, float]:
    """A point in 0..100 symbol space."""
    return x * S / 100.0, y * S / 100.0


def pts(*xy: float) -> list[tuple[float, float]]:
    return [P(xy[i], xy[i + 1]) for i in range(0, len(xy), 2)]


def background(tint: tuple[int, int, int]) -> Image.Image:
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    d = np.sqrt((xx - S * 0.5) ** 2 + (yy - S * 0.42) ** 2) / (S * 0.7)
    k = np.clip(1.0 - d, 0.0, 1.0) ** 1.4
    base = np.array(tint, np.float32)
    dark = base * 0.22
    rng = np.random.default_rng(7)
    grain = rng.normal(0.0, 6.0, (S // 8, S // 8)).astype(np.float32)
    grain = np.array(Image.fromarray(grain).resize((S, S), Image.BICUBIC))
    img = dark[None, None, :] + (base * 0.85 - dark)[None, None, :] * k[..., None] + grain[..., None]
    shade = 0.82 + 0.18 * (1.0 - yy / S)
    img = img * shade[..., None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


def glow(layer: Image.Image, color: tuple[int, int, int], radius: float, strength: float = 0.9) -> Image.Image:
    alpha = layer.getchannel("A").filter(ImageFilter.GaussianBlur(radius * SS))
    alpha = alpha.point(lambda v: int(min(255, v * strength)))
    out = Image.new("RGBA", layer.size, color + (0,))
    out.putalpha(alpha)
    return out


def outline(draw_fn, color: tuple[int, int, int], edge: tuple[int, int, int] = (20, 14, 10), width: float = 2.2) -> Image.Image:
    """A symbol layer: the shape in `color` with a dark edge (drawn by dilating its alpha)."""
    fill = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(fill), color)
    mask = fill.getchannel("A").filter(ImageFilter.MaxFilter(int(width * SS) | 1))
    base = Image.new("RGBA", (S, S), edge + (0,))
    base.putalpha(mask)
    return Image.alpha_composite(base, fill)


def put(img: Image.Image, layer: Image.Image, glow_color: tuple[int, int, int] | None = None) -> Image.Image:
    if glow_color is not None:
        img = Image.alpha_composite(img, glow(layer, glow_color, 3.0))
    return Image.alpha_composite(img, layer)


def line(d: ImageDraw.ImageDraw, a: tuple[float, float], b: tuple[float, float], w: float, color: tuple[int, int, int]) -> None:
    d.line([P(*a), P(*b)], fill=color + (255,), width=int(w * S / 100.0))
    r = w * S / 200.0
    for x, y in (P(*a), P(*b)):
        d.ellipse([x - r, y - r, x + r, y + r], fill=color + (255,))


def ring(d: ImageDraw.ImageDraw, c: tuple[float, float], r: float, w: float, color: tuple[int, int, int], a0: float = 0, a1: float = 360) -> None:
    x, y = P(*c)
    rr = r * S / 100.0
    d.arc([x - rr, y - rr, x + rr, y + rr], a0, a1, fill=color + (255,), width=int(w * S / 100.0))


def disc(d: ImageDraw.ImageDraw, c: tuple[float, float], r: float, color: tuple[int, int, int]) -> None:
    x, y = P(*c)
    rr = r * S / 100.0
    d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=color + (255,))


def poly(d: ImageDraw.ImageDraw, points: list[tuple[float, float]], color: tuple[int, int, int]) -> None:
    d.polygon(points, fill=color + (255,))


def star(cx: float, cy: float, r_out: float, r_in: float, n: int, rot: float = -90.0) -> list[tuple[float, float]]:
    out = []
    for i in range(n * 2):
        a = math.radians(rot + i * 180.0 / n)
        r = r_out if i % 2 == 0 else r_in
        out.append(P(cx + r * math.cos(a), cy + r * math.sin(a)))
    return out


def arrow(d: ImageDraw.ImageDraw, tail: tuple[float, float], head: tuple[float, float], color: tuple[int, int, int], shaft_w: float = 4.0) -> None:
    ax, ay = head[0] - tail[0], head[1] - tail[1]
    n = math.hypot(ax, ay)
    ux, uy = ax / n, ay / n
    px, py = -uy, ux
    line(d, tail, (head[0] - ux * 9, head[1] - uy * 9), shaft_w, WOOD)
    poly(d, pts(head[0], head[1], head[0] - ux * 13 + px * 6.5, head[1] - uy * 13 + py * 6.5,
                head[0] - ux * 13 - px * 6.5, head[1] - uy * 13 - py * 6.5), STEEL)
    for k in (0.0, 0.1):
        fx, fy = tail[0] + ux * n * k, tail[1] + uy * n * k
        poly(d, pts(fx, fy, fx + ux * 9 + px * 6, fy + uy * 9 + py * 6, fx + ux * 12, fy + uy * 12, fx + ux * 3, fy + uy * 3), color)
        poly(d, pts(fx, fy, fx + ux * 9 - px * 6, fy + uy * 9 - py * 6, fx + ux * 12, fy + uy * 12, fx + ux * 3, fy + uy * 3), color)


def sword(d: ImageDraw.ImageDraw, base: tuple[float, float], tip: tuple[float, float], color: tuple[int, int, int] = STEEL) -> None:
    ax, ay = tip[0] - base[0], tip[1] - base[1]
    n = math.hypot(ax, ay)
    ux, uy = ax / n, ay / n
    px, py = -uy, ux
    g = (base[0] + ux * n * 0.22, base[1] + uy * n * 0.22)
    poly(d, pts(g[0] + px * 5, g[1] + py * 5, tip[0], tip[1], g[0] - px * 5, g[1] - py * 5), color)
    line(d, (g[0] - px * 12, g[1] - py * 12), (g[0] + px * 12, g[1] + py * 12), 5.0, GOLD)
    line(d, base, (g[0] - ux * 2, g[1] - uy * 2), 5.0, WOOD)
    disc(d, base, 4.5, GOLD)


def spark_lines(d: ImageDraw.ImageDraw, c: tuple[float, float], r0: float, r1: float, n: int, w: float, color: tuple[int, int, int], rot: float = 0.0) -> None:
    for i in range(n):
        a = math.radians(rot + i * 360.0 / n)
        line(d, (c[0] + r0 * math.cos(a), c[1] + r0 * math.sin(a)), (c[0] + r1 * math.cos(a), c[1] + r1 * math.sin(a)), w, color)


def crescent(d: ImageDraw.ImageDraw, c: tuple[float, float], r: float, a0: float, a1: float, thick: float, color: tuple[int, int, int]) -> None:
    n = 28
    outer, inner = [], []
    for i in range(n + 1):
        u = i / n
        a = math.radians(a0 + (a1 - a0) * u)
        t = math.sin(math.pi * u) * thick
        outer.append(P(c[0] + r * math.cos(a), c[1] + r * math.sin(a)))
        inner.append(P(c[0] + (r - t) * math.cos(a), c[1] + (r - t) * math.sin(a)))
    d.polygon(outer + inner[::-1], fill=color + (255,))


# --- the symbols (each returns the layers to stack, with an optional glow colour) ---------------------------------------------------

def sym_auto(img: Image.Image) -> Image.Image:
    img = put(img, outline(lambda d, c: sword(d, (24, 80), (80, 22)), STEEL), (255, 235, 180))
    return put(img, outline(lambda d, c: sword(d, (76, 80), (20, 22)), STEEL))


def sym_shield_bash(img: Image.Image) -> Image.Image:
    def shield(d: ImageDraw.ImageDraw, c: tuple[int, int, int]) -> None:
        poly(d, pts(24, 22, 76, 22, 78, 50, 66, 74, 50, 88, 34, 74, 22, 50), (170, 176, 188))
        poly(d, pts(30, 28, 70, 28, 71, 49, 62, 69, 50, 80, 38, 69, 29, 49), (196, 52, 44))
        poly(d, pts(50, 28, 70, 28, 71, 49, 62, 69, 50, 80), (150, 34, 32))
        line(d, (50, 30), (50, 78), 4.0, GOLD)
        line(d, (30, 48), (70, 48), 4.0, GOLD)
    img = put(img, outline(shield, STEEL))
    return put(img, outline(lambda d, c: d.polygon(star(78, 24, 15, 7, 7), fill=HOLY + (255,)), HOLY), (255, 220, 120))


def sym_cleave(img: Image.Image) -> Image.Image:
    def slashes(d: ImageDraw.ImageDraw, c: tuple[int, int, int]) -> None:
        crescent(d, (30, 74), 62, -90, -10, 17, STEEL)
        crescent(d, (26, 84), 56, -85, -8, 11, (236, 242, 250))
        crescent(d, (36, 62), 50, -95, -20, 9, (200, 210, 222))
    img = put(img, outline(slashes, STEEL), (255, 240, 200))
    return put(img, outline(lambda d, c: sword(d, (20, 86), (46, 54), STEEL), STEEL))


def sym_whirlwind(img: Image.Image) -> Image.Image:
    def blades(d: ImageDraw.ImageDraw, c: tuple[int, int, int]) -> None:
        for k in range(3):
            crescent(d, (50, 50), 40, k * 120 - 40, k * 120 + 50, 16, STEEL)
            crescent(d, (50, 50), 24, k * 120 + 20, k * 120 + 100, 9, (236, 242, 250))
    img = put(img, outline(blades, STEEL), (210, 230, 255))
    return put(img, outline(lambda d, c: disc(d, (50, 50), 6, GOLD), GOLD))


def sym_earthshatter(img: Image.Image) -> Image.Image:
    def crack(d: ImageDraw.ImageDraw, c: tuple[int, int, int]) -> None:
        for end in ((14, 40), (84, 36), (22, 80), (80, 82), (50, 92), (50, 24)):
            line(d, (50, 58), end, 5.0, (252, 190, 90))
        for rock in ((24, 30, 7), (74, 26, 6), (86, 62, 6), (14, 66, 5), (60, 86, 5)):
            poly(d, pts(rock[0] - rock[2], rock[1] + rock[2], rock[0], rock[1] - rock[2], rock[0] + rock[2], rock[1] + rock[2]), (120, 100, 86))
    img = put(img, outline(crack, FIRE), FIRE)

    def slab(d: ImageDraw.ImageDraw, c: tuple[int, int, int]) -> None:
        poly(d, pts(30, 40, 38, 18, 56, 12, 72, 22, 76, 42, 62, 56, 40, 56), (150, 128, 108))
        poly(d, pts(56, 12, 72, 22, 76, 42, 62, 56, 54, 36), (112, 92, 76))
        line(d, (36, 28), (52, 22), 3.0, (200, 180, 156))
    return put(img, outline(slab, STEEL))


def sym_heavy_strike(img: Image.Image) -> Image.Image:
    def hammer(d: ImageDraw.ImageDraw, c: tuple[int, int, int]) -> None:
        line(d, (30, 84), (62, 38), 7.0, WOOD)
        poly(d, pts(46, 22, 82, 40, 74, 58, 38, 40), STEEL)
        poly(d, pts(60, 30, 82, 40, 74, 58, 58, 48), (170, 180, 196))
        line(d, (48, 26), (40, 40), 3.0, (240, 244, 250))
    img = put(img, outline(hammer, STEEL))
    return put(img, outline(lambda d, c: spark_lines(d, (76, 74), 8, 20, 8, 4.0, (255, 200, 90), 10), FIRE), FIRE)


def sym_piercing_shot(img: Image.Image) -> Image.Image:
    img = put(img, outline(lambda d, c: spark_lines(d, (66, 50), 14, 26, 8, 3.0, (255, 255, 255), 22), STEEL))
    img = put(img, outline(lambda d, c: arrow(d, (8, 80), (92, 22), (230, 230, 230)), STEEL), (200, 255, 200))
    return put(img, outline(lambda d, c: ring(d, (66, 50), 15, 4.0, (255, 255, 255)), STEEL))


def sym_arrow_rain(img: Image.Image) -> Image.Image:
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    for tail, head in (((20, 4), (34, 46)), ((46, 0), (56, 52)), ((70, 6), (76, 46)), ((34, 34), (46, 80)), ((62, 30), (70, 78))):
        layer = Image.alpha_composite(layer, outline(lambda d, c, t=tail, h=head: arrow(d, t, h, (225, 225, 225), 3.5), STEEL, width=1.8))
    img = put(img, layer, (200, 255, 200))
    return put(img, outline(lambda d, c: ring(d, (50, 88), 36, 4.5, (250, 235, 160), 205, 335), GOLD))


def sym_concussive_shot(img: Image.Image) -> Image.Image:
    img = put(img, outline(lambda d, c: d.polygon(star(66, 38, 28, 13, 9), fill=(255, 224, 120, 255)), GOLD), (255, 210, 90))
    return put(img, outline(lambda d, c: arrow(d, (8, 86), (70, 40), (230, 230, 230), 4.0), STEEL))


def sym_caltrop_burst(img: Image.Image) -> Image.Image:
    def jack(d: ImageDraw.ImageDraw, cx: float, cy: float, k: float, c: tuple[int, int, int]) -> None:
        for ang in (90, 210, 330):
            a = math.radians(ang)
            tip = (cx + 18 * k * math.cos(a), cy - 18 * k * math.sin(a))
            poly(d, pts(cx + 4 * k * math.cos(a + 1.57), cy - 4 * k * math.sin(a + 1.57), tip[0], tip[1],
                        cx + 4 * k * math.cos(a - 1.57), cy - 4 * k * math.sin(a - 1.57)), c)
        disc(d, (cx, cy), 5.0 * k, c)

    def all_jacks(d: ImageDraw.ImageDraw, c: tuple[int, int, int]) -> None:
        for x, y, k in ((50, 50, 1.1), (22, 28, 0.8), (78, 30, 0.8), (24, 76, 0.8), (78, 74, 0.85)):
            jack(d, x, y, k, (196, 202, 212))
    img = put(img, outline(lambda d, c: spark_lines(d, (50, 50), 28, 44, 12, 3.0, (250, 230, 150), 8), GOLD))
    return put(img, outline(all_jacks, STEEL))


def sym_quick_shot(img: Image.Image) -> Image.Image:
    def speed(d: ImageDraw.ImageDraw, c: tuple[int, int, int]) -> None:
        for y, x0 in ((30, 4), (44, 0), (58, 6), (72, 12)):
            line(d, (x0, y), (x0 + 30, y), 3.0, (255, 255, 255))
    img = put(img, outline(speed, STEEL, width=1.2))
    return put(img, outline(lambda d, c: arrow(d, (22, 80), (90, 28), (230, 230, 230)), STEEL), (200, 255, 200))


def sym_smite(img: Image.Image) -> Image.Image:
    def bolt(d: ImageDraw.ImageDraw, c: tuple[int, int, int]) -> None:
        poly(d, pts(58, 6, 30, 52, 48, 52, 38, 94, 72, 40, 54, 40, 70, 6), HOLY)
    img = put(img, outline(lambda d, c: spark_lines(d, (50, 50), 20, 46, 12, 3.0, (255, 250, 210), 5), GOLD), (255, 240, 160))
    return put(img, outline(bolt, HOLY), (255, 240, 160))


def sym_heal_circle(img: Image.Image) -> Image.Image:
    img = put(img, outline(lambda d, c: ring(d, (50, 50), 40, 5.0, HEAL), HEAL), HEAL)
    img = put(img, outline(lambda d, c: ring(d, (50, 50), 30, 2.5, (210, 255, 215)), HEAL))

    def plus(d: ImageDraw.ImageDraw, c: tuple[int, int, int]) -> None:
        poly(d, pts(42, 22, 58, 22, 58, 42, 78, 42, 78, 58, 58, 58, 58, 78, 42, 78, 42, 58, 22, 58, 22, 42, 42, 42), (240, 255, 244))
    return put(img, outline(plus, HEAL), HEAL)


def sym_frost_nova(img: Image.Image) -> Image.Image:
    def flake(d: ImageDraw.ImageDraw, c: tuple[int, int, int]) -> None:
        for i in range(6):
            a = math.radians(i * 60)
            tip = (50 + 40 * math.cos(a), 50 + 40 * math.sin(a))
            line(d, (50, 50), tip, 5.0, ICE)
            for k in (0.55, 0.8):
                mid = (50 + 40 * k * math.cos(a), 50 + 40 * k * math.sin(a))
                for s in (-1, 1):
                    b = a + s * math.radians(55)
                    line(d, mid, (mid[0] + 12 * math.cos(b), mid[1] + 12 * math.sin(b)), 3.5, ICE)
        disc(d, (50, 50), 7.0, (255, 255, 255))
    return put(img, outline(flake, ICE), (170, 225, 255))


def sym_fireball(img: Image.Image) -> Image.Image:
    def flame(d: ImageDraw.ImageDraw, c: tuple[int, int, int]) -> None:
        poly(d, pts(78, 16, 56, 34, 70, 38, 48, 48, 62, 52, 44, 66), (255, 120, 30))
        poly(d, pts(86, 30, 62, 46, 72, 50, 54, 58), (255, 80, 24))
        disc(d, (40, 62), 24, (255, 140, 40))
        disc(d, (38, 64), 17, (255, 196, 70))
        disc(d, (36, 66), 9, (255, 246, 190))
    return put(img, outline(flame, FIRE), (255, 150, 50))


def sym_arcane_blast(img: Image.Image) -> Image.Image:
    img = put(img, outline(lambda d, c: d.polygon(star(50, 50, 44, 16, 8), fill=ARCANE + (255,)), ARCANE), (210, 140, 255))
    img = put(img, outline(lambda d, c: d.polygon(star(50, 50, 26, 12, 8, -67.5), fill=(236, 200, 255, 255)), ARCANE))
    return put(img, outline(lambda d, c: disc(d, (50, 50), 9, (255, 255, 255)), ARCANE))


SYMBOLS = {
    "auto_attack": ("any", sym_auto),
    "shield_bash": ("warrior", sym_shield_bash), "cleave": ("warrior", sym_cleave), "whirlwind": ("warrior", sym_whirlwind),
    "earthshatter": ("warrior", sym_earthshatter), "heavy_strike": ("warrior", sym_heavy_strike),
    "piercing_shot": ("ranger", sym_piercing_shot), "arrow_rain": ("ranger", sym_arrow_rain),
    "concussive_shot": ("ranger", sym_concussive_shot), "caltrop_burst": ("ranger", sym_caltrop_burst),
    "quick_shot": ("ranger", sym_quick_shot),
    "smite": ("mage", sym_smite), "heal_circle": ("mage", sym_heal_circle), "frost_nova": ("mage", sym_frost_nova),
    "fireball": ("mage", sym_fireball), "arcane_blast": ("mage", sym_arcane_blast),
}


def frame(img: Image.Image) -> Image.Image:
    """Rounded gold frame with a dark gap and a thin blue inner line; the corners outside it are transparent."""
    mask = Image.new("L", (S, S), 0)
    r = int(S * 0.13)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=r, fill=255)
    deco = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(deco)
    d.rounded_rectangle([0, 0, S - 1, S - 1], radius=r, outline=GOLD + (255,), width=int(S * 0.045))
    d.rounded_rectangle([int(S * 0.03), int(S * 0.03), S - 1 - int(S * 0.03), S - 1 - int(S * 0.03)], radius=r - int(S * 0.03), outline=GOLD_DARK + (255,), width=int(S * 0.012))
    d.rounded_rectangle([int(S * 0.058), int(S * 0.058), S - 1 - int(S * 0.058), S - 1 - int(S * 0.058)], radius=r - int(S * 0.05), outline=BLUE + (200,), width=int(S * 0.012))
    gloss = Image.new("RGBA", (S, S), (255, 255, 255, 0))
    ImageDraw.Draw(gloss).ellipse([-int(S * 0.2), -int(S * 0.62), int(S * 1.2), int(S * 0.34)], fill=(255, 255, 255, 34))
    img = Image.alpha_composite(img, gloss)
    img = Image.alpha_composite(img, deco)
    img.putalpha(ImageChops.multiply(img.getchannel("A"), mask))
    return img


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (cls, fn) in SYMBOLS.items():
        img = fn(background(TINT[cls]))
        img = frame(img).resize((SIZE, SIZE), Image.LANCZOS)
        img.save(OUT / f"{name}.png", optimize=True)
        print("wrote", name)


if __name__ == "__main__":
    sys.exit(main())
