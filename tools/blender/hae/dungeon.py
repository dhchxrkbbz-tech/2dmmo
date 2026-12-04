"""Dungeon / raid / arena / zone kit (ART-011): themed stone walls, pillars and set pieces.

Axes (Blender): X = Godot X, Y = Godot Z (depth), Z up. Footprints match the region collision at scale 1.
Walls are modular tiles (length x depth) the client repeats along the collision box.
"""
import math
import random

from hae import common as c

B = [(0, "x")]
COURSE = 0.4

THEMES = {
    "crypt": dict(stone=["#7C8478", "#6E776C", "#889084", "#5F685E"], cap="#6A7266", moss="#5E7A3A", dark="#3E463E",
                  accent="#D8CDB0", wear="ruin", wear_o={"moss": .75}),
    "bastion": dict(stone=["#6C7A8C", "#5E6C7E", "#7A8898", "#505E70"], cap="#62707F", moss="#3E6A5A", dark="#2E3E50",
                    accent="#B8B4A2", wear="ruin", wear_o={"moss": .55, "stain": .7}),
    "sanctum": dict(stone=["#4A4442", "#3C3836", "#58504C", "#2E2A2A"], cap="#48403C", moss="#6A5A50", dark="#1E1A1A",
                    accent="glow_red", wear="ruin", wear_o={"moss": 0.0, "stain": .6}),
    "arena": dict(stone=["#B8A47E", "#A8946E", "#C6B48E", "#9A8660"], cap="#A89468", moss="#8A9A50", dark="#6A583A",
                  accent="#A6402F", wear="city", wear_o={}),
    "ember": dict(stone=["#26232C", "#1E1B24", "#302C38", "#18161E"], cap="#2E2A38", moss="#4A3A34", dark="#100E14",
                  accent="glow_amber", wear="ruin", wear_o={"moss": 0.0}),
}


def start(seed):
    c.reset_scene()
    mb = c.MeshBuilder()
    mb.bevel_boxes = False
    return mb, random.Random(seed)


def finish(mb, name, th, size=1024, noise=10.0, pbr="full"):
    wear = (th["wear"], th["wear_o"]) if th["wear_o"] else th["wear"]
    c.finish_static(mb, name, size, noise, wear=wear, edge_wear=0.22, pbr=pbr)


def tube(mb, p0, p1, prof, n, color, subdiv=1):
    mb.tube(p0, p1, prof, n, B, color, subdiv)


def zsteps(a, b, s):
    v = []
    while a < b:
        v.append(a)
        a += s
    return v


def blocks_row(mb, rng, th, x0, x1, y, z, depth, h, jitter=.04):
    x = x0
    while x < x1 - .01:
        w = rng.uniform(.7, 1.25)
        if x1 - x - w < .5:
            w = x1 - x
        a = x if x > x0 + .01 else x - .015
        b = x + w if x + w < x1 - .01 else x + w + .015
        mb.box(((a + b) / 2 + .0, y + rng.uniform(-jitter, jitter) / 2, z + h / 2),
               (b - a - .03, depth - rng.uniform(0, jitter), h - .03), rng.choice(th["stone"]), taper=.025)
        x += w


def moss_tops(mb, rng, th, x0, x1, depth, z, n):
    for _ in range(n):
        w, d = rng.uniform(.3, .8), rng.uniform(.25, depth * .6)
        mb.box((rng.uniform(x0 + w / 2, x1 - w / 2), rng.uniform(-depth / 4, depth / 4), z + .02),
               (w, d, .05), th["moss"], taper=.015)


def glow_cracks(mb, rng, x0, x1, depth, h, n, color):
    for i in range(n):
        x = x0 + (x1 - x0) * (i + rng.uniform(.2, .8)) / n
        z = rng.uniform(.5, h - 1.3)
        for side in (-1, 1):
            if rng.random() < .75:
                for seg in range(3):
                    mb.box((x + rng.uniform(-.06, .06), side * (depth / 2 + .005), z + seg * .22), (.045, .02, .24), color,
                           yaw=rng.uniform(-18, 18))


def barnacles(mb, rng, th, x0, x1, depth, zmax, n):
    for _ in range(n):
        side = rng.choice((-1, 1))
        mb.ellipsoid((rng.uniform(x0 + .1, x1 - .1), side * (depth / 2 + .01), rng.uniform(.15, zmax)),
                     (rng.uniform(.05, .09), .045, .04), 8, 4, B, th["accent"])


def bones(mb, rng, x0, x1, depth, n, col):
    for _ in range(n):
        x = rng.uniform(x0 + .2, x1 - .2)
        y = rng.choice((-1, 1)) * (depth / 2 + .1)
        mb.tube((x - .14, y, .06), (x + .14, y + rng.uniform(-.05, .05), .08),
                [(0, .03, .03), (.5, .022, .022), (1, .03, .03)], 6, B, col)


def wall(theme, depth, length=4.0, height=3.2, crenel=False, seed=1):
    th = THEMES[theme]
    mb, rng = start(seed)
    h2 = length / 2
    n = int(height / COURSE)
    for i in range(n):
        blocks_row(mb, rng, th, -h2, h2, 0, i * COURSE, depth - .08, COURSE)
    top = n * COURSE
    mb.box((0, 0, top + .06), (length, depth, .12), th["cap"], taper=.02)
    if crenel:
        for i in range(int(length)):
            if i % 2 == 0:
                mb.box((-h2 + .5 + i, 0, top + .42), (.8, depth * .7, .6), rng.choice(th["stone"]), taper=.04)
    mb.box((0, 0, .06), (length, depth, .12), th["dark"])
    if theme == "crypt":
        moss_tops(mb, rng, th, -h2, h2, depth, top + .12, 5)
        bones(mb, rng, -h2, h2, depth, 3, th["accent"])
    elif theme == "bastion":
        for z in (.45, .85):
            for sx in (-1, 1):
                mb.box((0, sx * (depth / 2 - .02), z), (length - .05, .05, .4), "#3A5468")
        barnacles(mb, rng, th, -h2, h2, depth, 1.1, 14)
        moss_tops(mb, rng, th, -h2, h2, depth, top + .12, 3)
    elif theme == "sanctum":
        glow_cracks(mb, rng, -h2, h2, depth - .08, height, 4, "glow_red")
    elif theme == "arena":
        for sx in (-1, 1):
            mb.box((0, sx * (depth / 2 + .01), top - .55), (.9, .03, 1.1), th["accent"])
            mb.box((0, sx * (depth / 2 + .015), top - .05), (1.0, .04, .08), "#C9A24A")
    return mb, th


def pillar(theme, radius, height, seed=2, banner=False):
    th = THEMES[theme]
    mb, rng = start(seed)
    r = radius * .98
    tube(mb, (0, 0, 0), (0, 0, .35), [(0, r, r), (1, r * .93, r * .93)], 8, th["dark"])
    tube(mb, (0, 0, .35), (0, 0, height - .45), [(0, r * .78, r * .78), (.5, r * .74, r * .74), (1, r * .78, r * .78)], 10,
         [(.33, th["stone"][0]), (.66, th["stone"][1]), (1, th["stone"][2])], 2)
    for z in zsteps(.9, height - .6, .85):
        tube(mb, (0, 0, z), (0, 0, z + .08), [(0, r * .84, r * .84), (1, r * .84, r * .84)], 10, th["stone"][3])
    tube(mb, (0, 0, height - .45), (0, 0, height), [(0, r * .82, r * .82), (.4, r * .95, r * .95), (1, r, r)], 8, th["cap"])
    mb.box((0, 0, height + .05), (r * 1.9, r * 1.9, .1), th["stone"][3], taper=.05)
    if theme == "crypt":
        for a in (30, 140, 250):
            mb.ellipsoid((r * .72 * math.cos(math.radians(a)), r * .72 * math.sin(math.radians(a)), rng.uniform(.4, 1.2)),
                         (.22, .2, .3), 8, 4, B, th["moss"])
        mb.ellipsoid((0, -r * .78, 1.6), (.09, .05, .1), 8, 4, B, th["accent"])
    elif theme == "bastion":
        tube(mb, (0, 0, .35), (0, 0, 1.4), [(0, r * .8, r * .8), (1, r * .78, r * .78)], 10, "#3A5468")
        for _ in range(16):
            a = rng.uniform(0, 6.28)
            mb.ellipsoid((r * .78 * math.cos(a), r * .78 * math.sin(a), rng.uniform(.2, 1.6)), (.07, .06, .05), 8, 4, B,
                         th["accent"])
    elif theme == "sanctum":
        for z in (1.1, 2.2):
            tube(mb, (0, 0, z), (0, 0, z + .06), [(0, r * .8, r * .8), (1, r * .8, r * .8)], 12, "glow_red")
        for k in range(4):
            a = k * 1.57 + .4
            mb.box((r * .78 * math.cos(a), r * .78 * math.sin(a), 1.8 + k * .3), (.05, .05, .5), "glow_amber",
                   yaw=math.degrees(a))
    elif theme == "arena":
        tube(mb, (0, 0, height - .75), (0, 0, height - .6), [(0, r * .84, r * .84), (1, r * .84, r * .84)], 10, "#C9A24A")
    if banner:
        mb.box((0, -r * .8, height - 1.5), (.7, .04, 1.9), th["accent"])
        mb.box((0, -r * .82, height - .5), (.8, .06, .08), "#C9A24A")
    return mb, th


def flame(mb, x, y, z, s=1.0, hot=True):
    mb.ellipsoid((x, y, z + .2 * s), (.13 * s, .13 * s, .28 * s), 8, 4, B, "glow_amber")
    mb.ellipsoid((x, y, z + .12 * s), (.07 * s, .07 * s, .17 * s), 8, 4, B, "glow_red" if hot else "glow_amber")
    mb.ellipsoid((x + .06 * s, y, z + .42 * s), (.05 * s, .05 * s, .12 * s), 6, 3, B, "glow_amber")


def brazier(theme, radius, seed=3, tall=1.1):
    th = THEMES[theme]
    mb, rng = start(seed)
    r = radius
    tube(mb, (0, 0, 0), (0, 0, .12), [(0, r * .95, r * .95), (1, r * .6, r * .6)], 8, th["dark"])
    tube(mb, (0, 0, .12), (0, 0, tall - .3), [(0, r * .3, r * .3), (1, r * .22, r * .22)], 8, th["stone"][1])
    tube(mb, (0, 0, tall - .3), (0, 0, tall), [(0, r * .3, r * .3), (.5, r * .85, r * .85), (1, r, r)], 12,
         [(.5, th["stone"][3]), (1, "#4B4F5C")], 2)
    tube(mb, (0, 0, tall - .02), (0, 0, tall + .02), [(0, r * .85, r * .85), (1, r * .85, r * .85)], 12, "#2A1A12")
    for k in range(6):
        a = k * 1.047 + rng.uniform(-.2, .2)
        mb.ellipsoid((r * .4 * math.cos(a), r * .4 * math.sin(a), tall + .03), (.07, .07, .05), 6, 3, B,
                     "glow_red" if k % 2 else "glow_amber")
    flame(mb, 0, 0, tall, 1.2)
    flame(mb, r * .35, r * .1, tall, .7)
    return mb, th


def sarcophagus(theme, seed=4):
    th = THEMES[theme]
    mb, rng = start(seed)
    mb.box((0, 0, .08), (1.9, 3.9, .16), th["dark"])
    mb.box((0, 0, .45), (1.7, 3.6, .55), th["stone"][1], taper=.03)
    for z in (-1.2, 0, 1.2):
        mb.box((0, z, .5), (1.76, .1, .5), th["stone"][3])
    mb.box((.04, 0, .95), (1.6, 3.4, .35), th["stone"][2], taper=.1, yaw=3)
    mb.box((0, .1, 1.2), (.9, 1.6, .1), th["cap"], taper=.05)
    mb.ellipsoid((0, -1.15, 1.25), (.3, .26, .3), 10, 5, B, th["accent"])
    for s in (1, -1):
        mb.ellipsoid((s * .1, -1.35, 1.3), (.06, .04, .05), 6, 3, B, th["dark"])
    mb.box((0, -.2, 1.27), (.55, .3, .08), th["accent"], taper=.02)
    mb.box((.5, 1.25, 1.2), (.4, .6, .06), th["moss"], taper=.02)
    mb.ellipsoid((.95, .2, 1.1), (.2, .3, .12), 8, 3, B, th["moss"])
    bones(mb, rng, -.9, .9, 3.9, 2, th["accent"])
    return mb, th


def water():
    th = THEMES["bastion"]
    mb, rng = start(5)
    mb.box((0, 0, .03), (2.0, 4.0, .06), "#2F6F8A")
    for i in range(7):
        mb.box((rng.uniform(-.5, .5), -1.7 + i * .55, .07), (rng.uniform(.5, 1.2), .05, .02), "#6FB0C4")
    for i in range(3):
        mb.ellipsoid((rng.uniform(-.7, .7), rng.uniform(-1.6, 1.6), .06), (.12, .1, .02), 8, 3, B, "#3E8A78")
    return mb, th


def portcullis_post(seed=6):
    th = THEMES["bastion"]
    mb, rng = start(seed)
    mb.box((0, 0, .15), (.58, .5, .3), th["stone"][0], taper=.03)
    for x in (-.24, .24):
        mb.box((x, 0, 1.4), (.1, .12, 2.3), th["stone"][1], taper=.01)
    mb.box((0, 0, 2.6), (.6, .22, .2), th["stone"][2], taper=.03)
    for i in range(5):
        mb.box((-.2 + i * .1, 0, 1.15), (.035, .035, 2.1 - (i % 2) * .5), "#4B4F5C", taper=.012)
    for z in (.5, 1.2, 1.9):
        mb.box((0, 0, z), (.5, .035, .04), "#3E4250")
    barnacles(mb, rng, th, -.25, .25, .3, 1.0, 6)
    mb.tube((.3, -.1, 2.2), (.3, -.1, 1.6), [(0, .02, .02), (1, .02, .02)], 6, B, "#6B6F76")
    return mb, th


def obelisk(radius=.8, height=4.6, seed=7):
    th = THEMES["ember"]
    mb, rng = start(seed)
    s = radius * 1.7
    mb.box((0, 0, .15), (s * 1.0, s * 1.0, .3), th["stone"][2], taper=.08)
    mb.box((0, 0, .5), (s * .88, s * .88, .4), th["stone"][0], taper=.04)
    tube(mb, (0, 0, .7), (0, 0, height), [(0, radius * .78, radius * .78), (.3, radius * .66, radius * .66),
                                           (.9, radius * .36, radius * .36), (1, 0, 0)], 4, th["stone"][1], 3)
    for z in (1.3, 2.1, 2.9):
        for k in range(4):
            a = math.radians(45 + 90 * k)
            rr = radius * (.7 - (z - .7) * .08)
            mb.box((rr * .85 * math.cos(a), rr * .85 * math.sin(a), z), (.05, .05, .5), "glow_amber", yaw=math.degrees(a))
    mb.ellipsoid((0, 0, height + .12), (.1, .1, .16), 8, 4, B, "glow_red")
    for _ in range(5):
        a = rng.uniform(0, 6.28)
        mb.box((1.0 * math.cos(a) * radius, 1.0 * math.sin(a) * radius, .06), (.2, .16, .12), th["stone"][3], yaw=math.degrees(a))
    return mb, th


def ember_gate(seed=8):
    th = THEMES["ember"]
    mb, rng = start(seed)
    for sx in (-1, 1):
        x = sx * 2.7
        mb.box((x, 0, .2), (1.3, 1.3, .4), th["stone"][2], taper=.06)
        tube(mb, (x, 0, .4), (x, 0, 4.6), [(0, .5, .5), (.7, .42, .42), (1, .3, .3)], 4, th["stone"][1], 2)
        for z in (1.2, 2.3, 3.4):
            mb.box((x - sx * .05, -.34, z), (.4, .05, .06), "glow_amber")
        mb.box((x, 0, 4.7), (.8, .8, .2), th["cap"], taper=.06)
        flame(mb, x, 0, 4.8, 1.2)
    mb.box((0, 0, 4.35), (6.0, .8, .6), th["stone"][0], taper=.04)
    mb.box((0, 0, 4.8), (4.2, .7, .35), th["stone"][3], taper=.05)
    mb.box((0, -.4, 4.35), (3.4, .05, .1), "glow_amber")
    for i in range(5):
        mb.box((-1.6 + i * .8, -.41, 4.78), (.12, .03, .22), "glow_red", yaw=rng.uniform(-10, 10))
    for _ in range(7):
        a = rng.uniform(0, 6.28)
        mb.box((2.7 * rng.choice((-1, 1)) + math.cos(a) * 1.1, math.sin(a) * 1.1, .08), (.25, .2, .15), th["stone"][3],
               yaw=math.degrees(a))
    return mb, th
