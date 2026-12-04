"""Authoring script for shared/world/haelion/layout.json (W-007a). Run: python tools/worldgen/design_haelion.py

The layout is data (D-42); this script only generates the repetitive parts (wall lines, house rows, mob branch paths)
so the numbers stay in one readable place. The generated layout.json is what build.py consumes and what is committed.
World: 1536 x 1536 m, x east, z south. South-centre river valley + capital, wooded hill country (Greenvale) north of
it, mountains + lake in the north, Ember Wastes in the north-east corner.
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
OUT = Path(__file__).resolve().parents[2] / "shared" / "world" / "haelion" / "layout.json"
W = D = 1536

L = {"name": "haelion", "seed": 7120411, "size_m": [W, D], "resolution_m": 1.0, "splat_scale": 2,
     "biome_set": "world", "cliff_cap": 7000, "snow_height": 118.0, "default_biome": "meadow",
     "noise": {"base_level": 10.0, "amplitude": 4.2, "wavelength": 150, "detail_amp": 0.25},
     "erosion": {"droplets_per_cell": 0.25, "thermal_iters": 6, "talus_deg": 50}}


def poly(*pts):
    return [list(p) for p in pts]


# ------------------------------------------------------------------ terrain
L["hills"] = [
    # broad rise to the north + the lake plateau
    {"pos": [760, 180], "height": 58, "radius": 760},
    {"pos": [880, 270], "height": 34, "radius": 230},
    # rolling hill country (Greenvale)
    {"pos": [560, 930], "height": 30, "radius": 190},
    {"pos": [330, 820], "height": 28, "radius": 220},
    {"pos": [820, 700], "height": 22, "radius": 190},
    {"pos": [520, 640], "height": 36, "radius": 200},
    {"pos": [1140, 900], "height": 16, "radius": 200},
    {"pos": [150, 1020], "height": 14, "radius": 160},
    # the capital hill
    {"pos": [580, 1320], "height": 17, "radius": 105},
    # Ember Wastes: raised ash plain, cones
    {"pos": [1340, 300], "height": 34, "radius": 360},
    {"pos": [1410, 190], "height": 80, "radius": 180, "roughness": 3.0},
    {"pos": [1250, 330], "height": 36, "radius": 110, "roughness": 3.0},
    {"pos": [1470, 400], "height": 34, "radius": 105, "roughness": 3.0},
]
L["ridges"] = [
    {"points": poly((0, 110), (300, 80), (600, 60), (880, 50), (1130, 90)), "width": 230, "height": 105, "wavelength": 150},
    {"points": poly((0, 120), (50, 400), (130, 680)), "width": 160, "height": 65, "wavelength": 120},
    {"points": poly((190, 250), (420, 300), (640, 340)), "width": 150, "height": 66, "wavelength": 110},
    {"points": poly((1010, 170), (1070, 340)), "width": 120, "height": 60, "wavelength": 100},
    # border of the Wastes (visible rim); the gap at x 1290..1370 is the pass
    {"points": poly((1105, 120), (1125, 330), (1190, 470), (1292, 524)), "width": 34, "height": 30, "wavelength": 60},
    {"points": poly((1368, 526), (1470, 546), (1560, 552)), "width": 34, "height": 30, "wavelength": 60},
]
L["rivers"] = [
    {"id": "main", "depth": 2.2, "bank": 3.0, "valley": 20, "smooth_m": 40, "points": [
        [872, 326, 7], [905, 400, 7], [965, 470, 8], [945, 560, 9], [890, 650, 10], [905, 770, 11], [985, 870, 12],
        [1005, 970, 13], [940, 1070, 15], [870, 1150, 16], [850, 1235, 18], [852, 1335, 18], [880, 1420, 20],
        [1000, 1468, 22], [1200, 1488, 22], [1370, 1478, 24], [1560, 1470, 24]]},
    {"id": "west_brook", "depth": 0.8, "bank": 2.0, "valley": 8, "points": [
        [330, 720, 4], [400, 790, 4], [470, 800, 4], [520, 860, 5], [590, 880, 5], [640, 960, 5], [720, 1000, 6], [770, 1060, 6], [800, 1120, 6], [856, 1150, 7]]},
    {"id": "east_brook", "depth": 0.8, "bank": 2.0, "valley": 8, "points": [
        [1170, 600, 4], [1120, 700, 5], [1085, 820, 5], [1020, 930, 6], [1004, 968, 8]]},
    {"id": "south_creek", "depth": 1.5, "bank": 2.5, "valley": 10, "points": [
        [60, 1150, 5], [140, 1230, 6], [200, 1262, 6], [290, 1330, 7], [350, 1355, 7], [430, 1420, 8], [500, 1455, 8], [600, 1480, 9], [700, 1470, 9], [800, 1452, 10], [880, 1424, 12]]},
]
L["lakes"] = [{"id": "mirror_lake", "depth": 6.0, "bank": 14, "valley": 30, "shore_m": 8,
               "level": 100.0, "polygon": poly((800, 230), (830, 185), (890, 170), (950, 190), (985, 240), (960, 300), (900, 330),
                               (840, 310))}]


# ------------------------------------------------------------------ helpers
def rd(v):
    return round(v, 1)


def box(w, d, ox=0.0, oz=0.0):
    return {"shape": "box", "size": [w, d], "offset": [ox, oz], "solid": True}


def circ(r, solid=True):
    return {"shape": "circle", "r": r, "solid": solid}


S = []  # structures
PADS = []
ROADS = []
POIS = []
ZONES = []
BIOMES = []
FORDS = []
BRIDGES = []


def prop(pid, x, z, yaw=0.0, col=None, kind="building", scale=1.0, **kw):
    d = {"type": "prop", "id": pid, "pos": [rd(x), rd(z)], "yaw_deg": yaw, "kind": kind, "collision": col}
    if scale != 1.0:
        d["scale"] = scale
    d.update(kw)
    S.append(d)


def wall(a, b, gate=None, max_seg=80.0):
    """Wall from a to b with a tower at every node: corners, <= max_seg apart, and both sides of the gate."""
    import numpy as _np
    a, b = _np.array(a, float), _np.array(b, float)
    t = (b - a) / _np.hypot(*(b - a))
    runs = [(a, b)] if gate is None else None
    gap = None
    if gate is not None:
        g = _np.array(gate, float)
        runs = [(a, g - t * 8.8), (g + t * 8.8, b)]
    nodes = []
    for i, (p, q) in enumerate(runs):
        n = max(1, int(_np.ceil(_np.hypot(*(q - p)) / max_seg)))
        pts = [p + (q - p) * k / n for k in range(n + 1)]
        if i == 1:
            gap = len(nodes) - 1
        nodes += pts
    st = {"type": "wall", "prop": "city_wall", "segment": 4.0, "tower_r": 2.6,
          "nodes": [[rd(float(n[0])), rd(float(n[1]))] for n in nodes]}
    if gap is not None:
        st["gaps"] = [gap]
    S.append(st)


def pad(pid, c, size, height="auto", blend=8.0, ground="paved", late=False):
    PADS.append({"id": pid, "center": [rd(c[0]), rd(c[1])], "size": list(size), "ground": ground, "height": height,
                 "blend": blend, **({"late": True} if late else {})})


def road(rid, pts, width=4.0, kind="road", grade=0.2, shoulder=None, **kw):
    r = {"id": rid, "type": kind, "width": width, "max_grade": grade,
         "shoulder": shoulder if shoulder is not None else (14.0 if kind == "road" else 5.0), "points": pts}
    r.update(kw)
    ROADS.append(r)


def poi(pid, typ, x, z, radius=5, **kw):
    d = {"id": pid, "type": typ, "pos": [rd(x), rd(z)], "radius": radius}
    d.update(kw)
    POIS.append(d)


def zone(typ, shape, **kw):
    ZONES.append({"type": typ, "shape": shape, **kw})


# ------------------------------------------------------------------ the capital (D-37)
CX0, CX1, CZ0, CZ1 = 500, 818, 1240, 1415       # wall rectangle
GN, GS, GE = (700, 1240), (700, 1415), (818, 1335)

pad("lower_town", (744.5, 1327.5), (179, 191), blend=9, ground="dirt")
pad("quay", (827, 1327.5), (13, 168), blend=3)
pad("market_plaza", (700, 1335), (44, 34), blend=3)
pad("upper_terrace", (594, 1330), (64, 60), blend=16)
pad("keep_terrace", (590, 1322), (36, 30), height="auto+3", blend=10)
pad("keep_yard", (586, 1318), (24, 20), height="auto+3", blend=8)

wall((CX0, CZ0), (CX1, CZ0), gate=GN)
wall((CX0, CZ1), (CX1, CZ1), gate=GS)
wall((CX0, CZ0), (CX0, CZ1))
wall((CX1, CZ0), (CX1, CZ1), gate=GE)
for (gx, gz, yaw) in ((*GN, 0), (*GS, 0), (*GE, 90)):
    prop("city_gate", gx, gz, yaw, col=[box(3.7, 3.5, -4.35, 0), box(3.7, 3.5, 4.35, 0)])
    ux, uz = (1, 0) if yaw == 0 else (0, 1)
    for s in (-4.5, 4.5):
        prop("lantern_post", gx + ux * s + uz * 4, gz + uz * s - ux * 4, kind="decor", col=circ(0.3))

# lower town: houses along the two streets and in back blocks (8 x 4.6 m, door on the gable ends)
for i in range(7):
    for dz in (-12.5, 12.5):
        S.append({"type": "house", "pos": [732 + i * 12, 1335 + dz], "yaw_deg": 0})
for i in range(6):
    for dx in (-6.9, 6.9):
        S.append({"type": "house", "pos": [700 + dx, 1259 + i * 10.5], "yaw_deg": 90})
for i in range(4):
    for dx in (-6.9, 6.9):
        S.append({"type": "house", "pos": [700 + dx, 1366 + i * 10.5], "yaw_deg": 90})
for zz in (1262, 1282, 1388, 1406):
    for i in range(6):
        S.append({"type": "house", "pos": [732 + i * 14, zz], "yaw_deg": 0 if zz < 1300 else 180})
for zz in (1262, 1280, 1296, 1380, 1397):
    for i in range(2):
        S.append({"type": "house", "pos": [671 + i * 12, zz], "yaw_deg": 0})
# upper town (terrace 1)
for (hid, hx, hz, yaw) in (("house_hill_a", 574, 1354, 0), ("house_hill_b", 590, 1354, 0), ("house_hill_c", 610, 1355, 0),
                           ("house_hill_a", 622, 1322, 90)):
    prop(hid, hx, hz, yaw, col=box(8.4, 6.0))
prop("castle_keep", 586, 1318, 0, col=box(15, 15))
for (tx, tz) in ((568, 1304), (620, 1304), (568, 1356), (620, 1356)):
    prop("tower_round", tx, tz, col=circ(2.6), scale=0.8)
prop("stairs_stone_wide", 590, 1343, 0, kind="decor")
prop("stairs_stone_wide", 586, 1329, 0, kind="decor")
prop("stairs_stone_wide", 660, 1338, 90, kind="decor")
for dz in (-22, -10, 10, 22):
    prop("market_stall", 700 + (14 if dz < 0 else -14), 1335 + dz * 0.5, 90 if dz < 0 else 270, kind="building",
         col=box(3.3, 2.3))
prop("well", 700, 1342, col=circ(1.3))
prop("statue_fountain", 700, 1327, col=circ(2.6))
for (x, z) in ((690, 1349), (712, 1349), (688, 1322), (714, 1322)):
    prop("crate", x, z, kind="decor", col=circ(0.5))
    prop("barrel", x + 1.4, z + 0.6, kind="decor", col=circ(0.5))
S.append({"type": "row", "id": "lantern_post", "from": [660, 1331.5], "to": [816, 1331.5], "spacing": 13,
          "kind": "decor", "collision": circ(0.3)})
S.append({"type": "row", "id": "lantern_post", "from": [696.5, 1245], "to": [696.5, 1410], "spacing": 14,
          "kind": "decor", "collision": circ(0.3)})
# quay, piers, boats on the river (river centre x ~ 852 at z 1335)
S.append({"type": "row", "id": "quay_straight", "from": [839.5, 1262], "to": [839.5, 1316], "spacing": 4.0, "yaw_deg": 90,
          "kind": "building", "collision": box(4.0, 1.2)})
S.append({"type": "row", "id": "quay_straight", "from": [839.5, 1354], "to": [839.5, 1408], "spacing": 4.0, "yaw_deg": 90,
          "kind": "building", "collision": box(4.0, 1.2)})
for z in (1292, 1380):
    prop("dock_pier", 843.5, z, 0, kind="decor", on_water=False)
for (bx, bz, by) in ((850, 1288, 70), (850, 1377, 100), (851, 1304, 80)):
    prop("boat_rowing", bx, bz, by, kind="decor", on_water=True)
for z in (1264, 1280, 1296, 1312, 1356, 1372, 1388, 1404):
    prop("bollard", 842.2, z, kind="decor", col=circ(0.25))
BRIDGES.append({"id": "great_bridge", "road": "high_street", "at": [852, 1335], "width": 8,
                "prop": "bridge_stone", "land_margin": 1.5})

road("high_street", [[655, 1335], [700, 1335], [760, 1335], [818, 1335], [828, 1335], [836, 1335], [870, 1335],
                     [900, 1335]], width=5.0, grade=0.25, shoulder=4.0)
road("gate_street", [[700, 1240], [700, 1290], [700, 1335], [700, 1390], [700, 1415]], width=5.0, grade=0.25, shoulder=4.0)
road("quay_north", [[828, 1250], [828, 1335]], width=4.0, kind="path", grade=0.25, shoulder=3.0)
road("quay_south", [[828, 1335], [828, 1415]], width=4.0, kind="path", grade=0.25, shoulder=3.0)
road("ramp_upper", [[655, 1335], [642, 1342], [628, 1350], [612, 1351], [598, 1350]], width=4.0, grade=0.4, shoulder=4.0)
road("keep_path", [[598, 1350], [592, 1340], [588, 1330], [586, 1322]], width=3.0, kind="path", grade=0.45, shoulder=3.0)

poi("player_spawn", "spawn", 700, 1327, 4)
poi("respawn_haelion", "respawn", 700, 1350, 4)
poi("haelion_plaza", "waypoint", 700, 1335, 6)
poi("north_gate", "poi", *GN, 6)
poi("south_gate", "poi", *GS, 6)
poi("bridge_gate", "poi", *GE, 6)
poi("great_bridge", "poi", 852, 1335, 8)
poi("quay", "poi", 828, 1300, 6)
poi("quay_north", "poi", 828, 1250, 4)
poi("quay_south", "poi", 828, 1415, 4)
poi("upper_town", "poi", 598, 1350, 6)
poi("keep", "poi", 586, 1322, 6)
poi("east_bank", "waypoint", 884, 1335, 5)
poi("npc_merchant_brenna", "npc", 710, 1326, 2, npc="merchant_brenna")
poi("npc_blacksmith_doran", "npc", 686, 1326, 2, npc="blacksmith_doran")
poi("npc_trainer_selene", "npc", 700, 1320, 2, npc="trainer_selene")
poi("npc_elder_maren", "npc", 606, 1349, 2, npc="elder_maren")

# ------------------------------------------------------------------ outside: roads
def gv(gx, gz):
    """Greenvale region coordinates -> world."""
    return 700 + 3.0 * gx, 900 + 3.0 * gz


def ew(rx, rz):
    """Ember Wastes region coordinates -> world."""
    return 1330 + 3.2 * rx, 300 - 3.4 * rz


road("main_road", [[700, 1240], [702, 1190], [700, 1134], [698, 1080], [704, 1000], [700, 940], [700, 900],
                   [702, 840], [698, 790], [700, 735], [704, 690], [708, 650], [715, 618]], width=4.0, grade=0.2)
road("south_road", [[700, 1415], [700, 1445], [700, 1470], [695, 1495], [640, 1510], [520, 1500], [380, 1470],
                    [250, 1420], [170, 1340], [140, 1262]], width=4.0, grade=0.2)
road("east_road", [[900, 1335], [960, 1300], [1050, 1230], [1110, 1120], [1150, 1000], [1160, 880], [1170, 780],
                   [1190, 690], [1240, 620], [1300, 560], [1330, 528], [1330, 484]], width=4.0, grade=0.2)
road("east_cross", [[700, 900], [770, 895], [850, 890], [930, 905], [995, 920], [1060, 925], [1110, 900], [1160, 880]],
     width=3.0, kind="path", grade=0.25)
road("ruins_path", [[700, 790], [660, 782], [625, 772], [598, 768]], width=2.6, kind="path", grade=0.25)
road("north_pass", [[715, 618], [750, 570], [790, 505],
                    {"serpentine": {"to": [836, 372], "switchbacks": 3, "radius": 8.0, "span": 44.0}},
                    [836, 350]], width=3.5, grade=0.2)
road("lake_path", [[836, 350], [822, 336], [812, 322]], width=2.4, kind="path", grade=0.25)
road("sanctum_road", [[598, 768], [535, 700], [470, 620], [420, 540],
                      {"serpentine": {"to": [340, 430], "switchbacks": 3, "radius": 8.0, "span": 44.0}},
                      [330, 370],
                      {"serpentine": {"to": [304, 250], "switchbacks": 5, "radius": 7.0, "span": 40.0}},
                      [302, 222]], width=3.0, grade=0.25)
road("wastes_road", [[1330, 484], [1328, 420], [1308, 350], [1270, 290], [1240, 220], [1250, 150]], width=3.5, grade=0.2)
FORDS.append({"id": "ford_main", "river": "main", "at": [995, 920], "length": 14, "depth": 0.4, "road": "east_cross"})
BRIDGES.append({"id": "creek_bridge", "road": "south_road", "at": [700, 1470], "width": 5,
                "prop": "bridge_wood", "land_margin": 1.5})
poi("greenvale_north", "poi", 715, 618, 6)
poi("lake_shore", "waypoint", 836, 350, 6)
poi("west_mill", "poi", 140, 1262, 8)
poi("sanctum_foothold", "poi", 302, 222, 8)
pad("sanctum_terrace", (302, 214), (30, 26), blend=14, ground="dirt", late=True)
poi("east_ford", "poi", 995, 920, 8)

# ------------------------------------------------------------------ mob groups (data/regions/*.json mob_spawns)
GV_MOBS = [("skeleton_warrior", -25, 60, 4, 8), ("skeleton_warrior", 28, 55, 4, 10), ("bandit_cutthroat", -10, 42, 4, 8),
           ("bandit_cutthroat", 15, 30, 4, 8), ("forest_wolf", -40, 15, 4, 10), ("forest_wolf", 45, 15, 4, 10),
           ("cultist_acolyte", -30, -12, 3, 8), ("cultist_acolyte", 30, -12, 3, 8), ("dire_wolf", -60, -25, 4, 8),
           ("cultist_zealot", 0, -55, 5, 12), ("grave_knight", -36, -62, 2, 6), ("bandit_marauder", 40, -55, 3, 6),
           ("bandit_chieftain", 45, -72, 1, 3)]
EW_MOBS = [("bandit_marauder", -30, 10, 8, 4), ("bandit_marauder", 30, 15, 8, 4), ("cultist_zealot", -35, -35, 8, 4),
           ("cultist_zealot", 35, -35, 8, 4), ("bandit_marauder", -10, 40, 5, 4), ("cultist_zealot", 15, 45, 5, 4),
           ("bandit_chieftain", 0, 50, 1, 3), ("grave_knight", -45, 35, 2, 5)]
cnt = {}
mob_pois = []
for mob, a, b, n, r in GV_MOBS:
    x, z = gv(a, b)
    cnt[mob] = cnt.get(mob, 0) + 1
    mob_pois.append((f"{mob}_{cnt[mob]}", x, z, n, r, mob, "main_road"))
for mob, a, b, n, r in EW_MOBS:
    x, z = ew(a, b)
    cnt[mob] = cnt.get(mob, 0) + 1
    mob_pois.append((f"{mob}_w{cnt[mob]}", x, z, n, r, mob, "wastes_road"))
for pid, x, z, n, r, mob, base in mob_pois:
    poi(pid, "mob_spawn", x, z, max(16, r * 2), mob=mob, count=n, spawn_radius=r)


def branch(x, z, base_pts, name):
    """A short path from the nearest point of the base road to the clearing centre."""
    bx, bz = min(base_pts, key=lambda p: (p[0] - x) ** 2 + (p[1] - z) ** 2)
    if math.hypot(bx - x, bz - z) < 22:
        return
    mx, mz = (bx + x) / 2 + (z - bz) * 0.12, (bz + z) / 2 - (x - bx) * 0.12
    road(name, [[rd(bx), rd(bz)], [rd(mx), rd(mz)], [rd(x), rd(z)]], width=2.2, kind="path", grade=0.3)


def dense(road_pts):
    """The road's true centreline samples (same spline as the generator), so branches start on the road."""
    from terrain import sample_path
    return [tuple(q) for q in sample_path(road_pts, 4.0)[0]]


_base = {r["id"]: dense(r["points"]) for r in ROADS if r["id"] in ("main_road", "wastes_road", "east_cross")}
for pid, x, z, n, r, mob, base in mob_pois:
    branch(x, z, _base[base], "path_" + pid)

# ------------------------------------------------------------------ named places
poi("greenvale_gate", "waypoint", 700, 1134, 4)
poi("greenvale_crossroads", "waypoint", 700, 900, 4)
poi("greenvale_ruins", "waypoint", 598, 757, 4)
poi("eastern_watch", "poi", 835, 840, 8)
branch(835, 840, _base["east_cross"], "path_eastern_watch")
poi("crypt_entrance", "dungeon_portal", 598, 768, 5, dungeon="crypt_of_whispers")
poi("sunken_bastion_entrance", "dungeon_portal", 812, 322, 5, dungeon="sunken_bastion")
poi("ashen_sanctum_entrance", "dungeon_portal", 302, 215, 5, dungeon="ashen_sanctum")
poi("wastes_arrival", "waypoint", 1330, 484, 5)
poi("wastes_gate", "poi", 1330, 528, 6)
poi("ember_obelisk_ring", "poi", *min(_base["wastes_road"], key=lambda q: (q[0] - 1290) ** 2 + (q[1] - 300) ** 2), 8)
poi("npc_scout_tavian", "npc", 708, 1146, 2, npc="scout_tavian")
poi("npc_warden_corvin", "npc", 708, 906, 2, npc="warden_corvin")
poi("npc_sister_aldara", "npc", 608, 762, 2, npc="sister_aldara")
prop("crypt_portal", 598, 768, 0, col=circ(1.2))
prop("bastion_portal", 812, 322, 0, col=circ(1.2))
prop("sanctum_portal", 302, 215, 0, col=circ(1.2))
for (rx, rz, ry, rl) in ((580, 738, 0, 6), (618, 742, 0, 6), (560, 760, 90, 6), (636, 760, 90, 6), (586, 790, 0, 6),
                         (612, 792, 0, 6)):
    prop("ruin_wall", rx, rz, ry, col=box(rl, 1) if ry == 0 else box(1, rl))
for (px, pz) in ((570, 748), (626, 750), (572, 782), (624, 784), (598, 728)):
    prop("ruin_pillar", px, pz, kind="rock", col=circ(0.7))
prop("signpost", 706, 1142, kind="decor", col=circ(0.2))
prop("signpost", 706, 908, kind="decor", col=circ(0.2))
prop("watchtower_wood", 835, 840, 0, col=box(3, 3))
prop("campfire", 838, 846, kind="decor", col=circ(0.5))
prop("mill", 160, 1285, 0, col=circ(4.0))
prop("farm_house", 200, 1310, 0, col=box(9, 6))
prop("farm_house", 1050, 1380, 20, col=box(9, 6))
prop("mill", 1090, 1350, 0, col=circ(4.0))
for (x, z) in ((1290, 224), (1318, 232), (1305, 262), (1258, 330), (1352, 336), (1330, 388), (1300, 424), (1360, 430)):
    prop("ember_obelisk", x, z, kind="building", col=circ(0.8))
prop("ember_gate", 1330, 530, 0, col=[box(2.4, 2.4, -4.4, 0), box(2.4, 2.4, 4.4, 0)])
prop("ember_brazier", 1322, 496, kind="decor", col=circ(0.5))
prop("ember_brazier", 1338, 496, kind="decor", col=circ(0.5))
for (x, z, yaw) in ((1195, 300, 0), (1215, 270, 90), (1420, 330, 0), (1455, 300, 90), (1260, 120, 0)):
    prop("ruin_wall", x, z, yaw, col=box(6, 1) if yaw == 0 else box(1, 6))
for (x, z) in ((1250, 80), (1340, 90), (1480, 140), (1410, 60)):
    prop("ash_pile", x, z, kind="decor")
for (cx_, cz_) in (gv(40, -55), ew(-30, 10)):
    for k in range(3):
        a = k * 2.1
        prop("camp_tent", cx_ + 9 * math.cos(a), cz_ + 9 * math.sin(a), math.degrees(a) + 90, col=box(3.6, 3.0))
    prop("campfire", cx_, cz_, kind="decor", col=circ(0.5))

# reserved flat pads for future content (ground dirt, kept free of procedural objects)
for pid, (x, z), size in (("reserved_greenvale_camp", (545, 965), (40, 30)), ("reserved_lakeside", (770, 290), (40, 36)),
                          ("reserved_east_farm", (1120, 1210), (44, 34)), ("reserved_wastes_fort", (1450, 250), (50, 40)),
                          ("reserved_west_hamlet", (300, 1180), (40, 30)), ("reserved_mountain_hut", (480, 410), (30, 26))):
    pad(pid, (x, z), size, blend=10, ground="dirt")
    poi(pid, "reserved", x, z, 6)

# ------------------------------------------------------------------ zones (features.json)
WP = poly((1112, 0), (1536, 0), (1536, 552), (1470, 546), (1368, 527), (1330, 530), (1292, 524), (1190, 470),
          (1125, 330), (1105, 120))
CITY = poly((CX0, 1232), (836, 1232), (836, 1423), (CX0, 1423))
zone("safe", "polygon", id="haelion", points=CITY)
zone("safe", "circle", id="wastes_arrival", center=[1330, 484], radius=30)
zone("pvp", "polygon", id="ember_wastes", points=WP)
for lo, hi, z0, z1 in ((1, 3, 1100, 1536), (3, 6, 985, 1100), (6, 10, 840, 985), (10, 14, 750, 840)):
    zone("level", "polygon", range=[lo, hi], points=poly((0, z0), (1536, z0), (1536, z1), (0, z1)))
zone("level", "polygon", range=[14, 18], points=poly((0, 440), (1110, 440), (1110, 545), (1536, 552), (1536, 750), (0, 750)))
zone("level", "polygon", range=[15, 20], points=poly((0, 0), (1110, 0), (1110, 440), (0, 440)))
zone("level", "polygon", range=[14, 18], points=WP)
zone("area", "polygon", id="haelion_city", points=CITY)
zone("area", "polygon", id="haelion_upper_town", points=poly((556, 1292), (630, 1292), (630, 1362), (556, 1362)))
zone("area", "polygon", id="haelion_quay", points=poly((820, 1250), (846, 1250), (846, 1415), (820, 1415)))
zone("area", "circle", id="old_ruins", center=[598, 750], radius=60)
zone("area", "circle", id="eastern_watch", center=[835, 840], radius=40)
zone("area", "circle", id="greenvale_crossroads", center=[700, 900], radius=40)
zone("area", "circle", id="mirror_lake", center=[890, 250], radius=120)
zone("area", "circle", id="grey_peaks", center=[500, 180], radius=260)
zone("area", "polygon", id="greenvale", points=poly((120, 560), (1010, 560), (1010, 1180), (120, 1180)))
zone("area", "polygon", id="haelion_fields", points=poly((0, 1200), (1536, 1200), (1536, 1536), (0, 1536)))
zone("area", "polygon", id="ember_wastes", points=WP)

# ------------------------------------------------------------------ biomes (later zones override earlier ones)
def bz(biome, pts, blend=14):
    L.setdefault("biome_zones", []).append({"biome": biome, "shape": "polygon", "edge_blend": blend, "points": pts})


bz("fields", poly((0, 1230), (260, 1170), (480, 1240), (500, 1536), (0, 1536)))
bz("fields", poly((500, 1436), (880, 1436), (880, 1536), (500, 1536)))
bz("fields", poly((870, 1160), (1000, 1200), (1120, 1150), (1260, 1250), (1536, 1300), (1536, 1536), (880, 1536), (870, 1440)))
bz("forest", poly((0, 780), (180, 700), (420, 590), (640, 545), (900, 560), (1010, 640), (1010, 1100), (880, 1170),
                  (500, 1160), (300, 1090), (0, 1120)), 24)
bz("forest", poly((1010, 640), (1230, 610), (1330, 700), (1340, 1000), (1100, 1150), (1010, 1100)), 24)
bz("hills", poly((0, 470), (300, 440), (620, 420), (800, 440), (1000, 450), (1110, 480), (1110, 600), (900, 600),
                 (640, 560), (420, 590), (180, 650), (0, 700)), 20)
bz("mountain", poly((0, 0), (1120, 0), (1112, 480), (1000, 450), (800, 440), (620, 420), (300, 440), (0, 470)), 22)
bz("volcanic", poly((1120, 0), (1536, 0), (1536, 545), (1368, 520), (1330, 516), (1292, 515), (1195, 462), (1135, 330),
                    (1112, 120)), 10)
bz("city", poly((CX0, 1232), (836, 1232), (836, 1423), (CX0, 1423)), 2)

def _c(r):
    return {"shape": "circle", "r": r}


def _b(w, d):
    return {"shape": "box", "size": [w, d]}


NEEDS = {  # id: (description, collision footprint at scale 1 (None = none), size [x, y, z] metres)
    "castle_keep": ("Stone castle keep with crenellated corner turrets and a gatehouse door; the upper-town landmark.", _b(15, 15), [14, 26, 14]),
    "dock_pier": ("Wooden pier on piles reaching into the river; walkable deck ~0.5 m above water.", None, [3, 1.5, 12]),
    "boat_rowing": ("Small wooden rowing boat, floats on the water surface (y = water level), decor.", None, [2, 1.2, 5]),
    "statue_fountain": ("Plaza fountain: round basin with a statue in the middle.", _c(2.6), [5, 4, 5]),
    "signpost": ("Wooden crossroads signpost with two plank arms.", _c(0.2), [0.5, 2.4, 0.5]),
    "watchtower_wood": ("Wooden lookout tower on stilts with a small roofed platform.", _b(3, 3), [3, 9, 3]),
    "campfire": ("Campfire ring with logs, animated flame, decor.", None, [1, 0.8, 1]),
    "camp_tent": ("Ragged bandit camp tent.", _b(3.6, 3.0), [3.6, 2.4, 3.0]),
    "farm_house": ("Farm house with thatched roof and a lean-to.", _b(9, 6), [9, 6, 6]),
    "scarecrow": ("Scarecrow on a pole, decor with a tiny collision.", _c(0.3), [0.8, 2.2, 0.8]),
    "ruin_pillar": ("Broken weathered stone pillar for the old ruins.", _c(0.7), [1.4, 4, 1.4]),
}
# waterfall: steepest 8-sample drop of the main river (found on the generated water.json), pool at its foot
prop("waterfall", 893.5, 378.0, 25.2, kind="decor", on_water=True)
prop("waterfall_pool", 900.4, 392.1, 25.2, kind="decor", on_water=True)
for k, (vx, vz) in enumerate(L["lakes"][0]["polygon"]):
    dx, dz = vx - 890, vz - 250
    n = math.hypot(dx, dz)
    prop("lake_shore_rocks", vx + dx / n * 9, vz + dz / n * 9, 40 * k, kind="rock", col=circ(1.0))
KIT = ["rock_snow_small", "rock_snow_large", "tree_pine_snow_01", "tree_pine_snow_02", "waterfall", "waterfall_pool",
       "reeds_01", "reeds_02", "lake_shore_rocks", "rock_volcanic_small", "rock_volcanic_large", "rock_volcanic_spire",
       "lava_crack_01", "lava_crack_02", "tree_burnt_01", "tree_burnt_02", "ash_pile", "house_hill_a", "house_hill_b",
       "house_hill_c", "stairs_stone_wide", "quay_straight", "bollard", "mill", "field_wheat", "field_cabbage",
       "haystack"]   # promised by the client session (kits in progress); not yet in client/assets/generated/props
FALLS = []   # filled by hand after looking at the river profile (see main)


def main():
    L["structures"] = S
    L["pads"] = PADS
    L["roads"] = ROADS
    L["fords"] = FORDS
    L["bridges"] = BRIDGES
    L["pois"] = POIS
    L["zones"] = ZONES
    L["needs_assets"] = NEEDS
    L["kit_assets"] = KIT
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(L, separators=(",", ":")), encoding="utf8")
    print("wrote", OUT, OUT.stat().st_size, "bytes;", len(S), "structures,", len(ROADS), "roads,", len(POIS), "pois")


if __name__ == "__main__":
    main()
