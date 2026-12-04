"""NPC generator: humanoid_base body/rig/skin with a merged outfit, beard and baked prop (ART-009).

build_npc(...) builds one single-mesh, single-material GLB at the --out path with the shared 26-joint rig,
the seven standard clips plus `talk` (2 s gesturing loop).
"""
import math

import bpy

from hae import armor as a
from hae import common as c
from hae import human_parts as hp
from hae import humanoid as h

N = 20
BELT = "#5A3A22"
GOLD, STEEL, SHADOW = a.GOLD, "#8A8F99", a.SHADOW
BLUE = "#2E4F94"


def _arm(mb, side, s, sleeve, cuff, cut, skin):
    sh, wr = h.arm_p(s)
    d = [(b - x) for x, b in zip(sh, wr)]
    ln = math.sqrt(sum(x * x for x in d))
    cap = .05
    p0 = tuple(x - v / ln * cap for x, v in zip(sh, d))
    ln2 = ln + cap
    tt = lambda t: (cap + t * ln) / ln2
    rows = [(0, 0, 0), (.012 / ln2, .046, .05), (.028 / ln2, .064, .069)] + [(tt(r[0]), r[1], r[2]) for r in h.ARM_ROWS]
    rows[3] = (cap / ln2, .071, .076)
    bones = [(tt(t), b) for t, b in h.arm_bones(side)]
    cols = [(tt(cut), sleeve)]
    if cuff:
        cols.append((tt(cut + .06), cuff))
    cols.append((1.0, skin))
    mb.tube(p0, wr, rows, 10, bones, cols, 1)


def _panel(mb, z0, z1, w0, w1, y, color, bones, thick=.014):
    mb.tube((0, y, z0), (0, y, z1), [(0, w0, thick), (1, w1, thick)], 12, bones, color)


def _prop(mb, kind):
    wrist, tip = h.hand_p(-1)
    gx = (wrist[0] + tip[0]) / 2
    rh = [(0, "RightHand")]
    if kind == "staff":
        mb.tube((gx, 0, .0), (gx, 0, 1.95), [(0, .02, .02), (.5, .017, .017), (1, .02, .02)], 8, rh, "#6B4A2A")
        mb.ellipsoid((gx, 0, 2.0), (.05, .05, .06), 10, 5, rh, "#7FD6E8")
        for k in range(3):
            ang = k * 2.094
            mb.tube((gx + .035 * math.cos(ang), .035 * math.sin(ang), 1.9), (gx + .03 * math.cos(ang), .03 * math.sin(ang), 2.06),
                    [(0, .008, .008), (1, .005, .005)], 5, rh, GOLD)
    elif kind == "cane":
        mb.tube((gx, 0, .0), (gx, 0, 1.0), [(0, .016, .016), (1, .02, .02)], 8, rh, "#5A3A22")
        mb.tube((gx, 0, 1.0), (gx - .09, 0, 1.0), [(0, .024, .024), (1, .02, .02)], 8, rh, "#5A3A22")
        mb.ellipsoid((gx, 0, 1.02), (.03, .03, .03), 8, 4, rh, GOLD)
    elif kind == "spear":
        mb.tube((gx, 0, .0), (gx, 0, 2.05), [(0, .019, .019), (1, .019, .019)], 8, rh, "#6B4A2A")
        mb.tube((gx, 0, 2.05), (gx, 0, 2.3), [(0, .03, .014), (.4, .045, .014), (1, 0, 0)], 8, rh, "#C5CAD3")
        mb.tube((gx, 0, 1.97), (gx, 0, 2.06), [(0, .03, .03), (1, .03, .03)], 8, rh, GOLD)


def _beard(mb, color, style):
    hd = [(0, "Head")]
    mb.ellipsoid((0, -.045, 1.645), (.1, .085, .062), 14, 5, hd, color)
    mb.ellipsoid((0, -.112, 1.685), (.05, .022, .016), 8, 4, hd, color)
    if style == "long":
        mb.tube((0, -.07, 1.66), (0, -.105, 1.43), [(0, .085, .06), (.35, .098, .05), (.8, .07, .035), (1, 0, 0)], 12,
                [(0, "Head"), (.5, "Neck"), (1, "UpperChest")], color)


def _robe(mb, cfg):
    col, trim, hem = cfg["robe"], cfg["trim"], cfg.get("hem", .1)
    a.torso(mb, .92, 1.575, .026, [(1.0, col), (1.6, cfg.get("robe2", col))],
            flare=lambda z: .05 * max(0.0, (1.1 - z) / .2), n=18)
    mb.tube((0, 0, hem), (0, 0, 1.0), [(0, .30, .28), (.12, .27, .23), (.55, .245, .19), (1, .235, .18)], 22,
            [(0, "Hips"), (1, "Hips")], [(.05, trim), (1.0, col)], 1)
    for side, s in a.SIDES:
        a.sleeve(mb, side, s, 0.0, .72, .028, [(1, col)])
        a.sleeve(mb, side, s, .66, .94, .05, [(.3, trim), (1, col)])
    a.torso(mb, .99, 1.07, .045, [(1.07, cfg["sash"])], n=22)
    mb.tube((0, -.2, 1.07), (0, -.2, .78), [(0, .03, .018), (1, .028, .018)], 8, [(0, "Spine"), (1, "Hips")], cfg["sash"])
    if cfg.get("hood", True):
        mb.tube((0, .0, 1.5), (0, .0, 1.6), [(0, .17, .14), (.5, .15, .13), (1, .105, .095)], 18, [(0, "UpperChest"), (1, "Neck")], col)
        mb.ellipsoid((0, .115, 1.49), (.13, .1, .1), 12, 6, [(0, "UpperChest")], col)


def _merchant(mb, cfg):
    vest, apron = cfg["vest"], cfg["apron"]
    a.torso(mb, .97, 1.55, .016, [(1.06, vest), (1.6, vest)], n=18)
    a.torso(mb, .99, 1.07, .028, [(1.07, BELT)], n=22)
    _panel(mb, .62, 1.0, .13, .16, -.172, apron, [(0, "Hips"), (1, "Hips")])
    _panel(mb, .62, .66, .135, .135, -.174, "#6B4A2A", [(0, "Hips"), (1, "Hips")], .016)
    mb.ellipsoid((.2, -.1, .93), (.06, .05, .075), 10, 5, [(0, "Hips")], "#7A5530")
    mb.ellipsoid((.2, -.1, .99), (.034, .03, .03), 8, 4, [(0, "Hips")], "#C9A24A")
    for s in (1, -1):
        mb.tube((s * .09, -.145, 1.5), (s * .075, -.16, 1.1), [(0, .02, .01), (1, .02, .01)], 6, [(0, "UpperChest"), (1, "Spine")], BELT)


def _blacksmith(mb, cfg):
    lea = "#5A3720"
    a.torso(mb, .97, 1.5, .02, [(1.06, lea), (1.5, "#6B4426")], n=18)
    a.torso(mb, .99, 1.07, .03, [(1.07, "#33241A")], n=22)
    _panel(mb, .5, 1.02, .15, .17, -.175, lea, [(0, "Hips"), (.5, "Hips"), (1, "Spine")], .016)
    _panel(mb, 1.02, 1.42, .17, .12, -.175, "#6B4426", [(0, "Spine"), (1, "Chest")], .016)
    for s in (1, -1):
        mb.tube((s * .1, -.16, 1.42), (s * .12, .12, 1.52), [(0, .02, .01), (1, .02, .01)], 6, [(0, "UpperChest")], "#33241A")
    mb.ellipsoid((.19, -.08, .86), (.045, .03, .08), 8, 4, [(0, "Hips")], "#6B6F76")
    a.gloves(mb, "leather")


def _guard(mb, cfg):
    a.torso(mb, .92, 1.57, .02, [(1.6, STEEL)], flare=lambda z: .03 * max(0.0, (1.1 - z) / .18))
    for side, s in a.SIDES:
        a.sleeve(mb, side, s, 0.0, .5, .02, [(1, STEEL)])
        a.pauldron(mb, side, s, (.205, .18, .17), 0, -.02, SHADOW, GOLD)
    a.torso(mb, .99, 1.07, .036, [(1.07, "#3A2A1A")], n=22)
    for y in (-.172, .172):
        _panel(mb, .5, 1.38, .12, .15, y, BLUE, [(0, "Hips"), (.5, "Hips"), (1, "Spine")], .016)
        _panel(mb, .5, .545, .125, .125, y * 1.01, GOLD, [(0, "Hips"), (1, "Hips")], .018)
        mb.ellipsoid((0, y * 1.04, 1.18), (.05, .016, .06), 8, 4, [(0, "Chest")], GOLD)
    a.tassets(mb, .62, .03, STEEL, SHADOW, .025)
    hd = [(0, "Head")]
    a._dome(mb, .03, .3, STEEL)
    mb.tube((0, .005, 1.735), (0, .005, 1.765), [(0, .142, .158), (1, .142, .158)], 20, hd, SHADOW)
    mb.box((0, -.158, 1.69), (.028, .026, .12), SHADOW)
    for sx in (1, -1):
        mb.box((sx * .112, -.01, 1.68), (.02, .1, .12), STEEL)
    mb.tube((0, .0, 1.84), (0, .0, 1.9), [(0, .02, .02), (1, 0, 0)], 6, hd, GOLD)
    a.gloves(mb, "leather")


OUTFITS = {
    "merchant": dict(tunic="#B8A275", pants="#5B4630", boot="#5A3A22", sleeve_cut=.52, cuff="#8A6A3A", fn=_merchant,
                     vest="#7A2F2A", apron="#C9B98A"),
    "blacksmith": dict(tunic="#7A6A58", pants="#3E342C", boot="#3A2A1C", sleeve_cut=.3, cuff=None, fn=_blacksmith),
    "mage": dict(tunic="#3B3F8C", pants="#2A2C66", boot="#2A1C2E", sleeve_cut=.0, cuff=None, fn=_robe,
                 robe="#3B3F8C", robe2="#4B52B0", trim="#C9A24A", sash="#7A2F6A", hem=.07, prop="staff"),
    "guard": dict(tunic=STEEL, pants="#33405E", boot="#3A2A1C", sleeve_cut=.9, cuff=None, fn=_guard, prop="spear"),
    "elder": dict(tunic="#8A7F68", pants="#6B614E", boot="#4A3626", sleeve_cut=.0, cuff=None, fn=_robe,
                  robe="#8A7F68", robe2="#A59A80", trim="#5A4A32", sash="#5A4A32", hem=.08, prop="cane", hood=False),
}


def _talk(rig, prop):
    clip = c.Clip(rig, "talk", "LINEAR")
    main = "al" if prop else "ar"
    other = "ar" if prop else "al"
    for i in range(11):
        p = 2 * math.pi * i / 10
        kw = dict(lean=3 + 2 * math.sin(p), twist=6 * math.sin(p), head=4 * math.sin(2 * p) - 2,
                  hz=.012 * math.sin(2 * p) - .01, hx=.01 * math.sin(p + 2))
        kw[main] = (38 + 22 * math.sin(2 * p + 1), 14 + 8 * math.sin(p))
        kw["el" if main == "al" else "er"] = 70 + 28 * math.sin(2 * p + 1)
        kw[other] = (6 + 5 * math.sin(p + 1), 9)
        kw["er" if main == "al" else "el"] = 12 + 4 * math.sin(p)
        rot, loc = h.pose(**kw)
        clip.key(i * 6, rot, loc)
    clip.push()


def build_npc(outfit, skin=hp.SKIN, hair="#3B2A20", hair_hi=None, beard=None, beard_color=None, lod=False, **over):
    cfg = {**OUTFITS[outfit], **over}
    hp.SKIN = skin
    c.reset_scene()
    scene = bpy.context.scene
    scene.frame_start = 0
    mb = c.MeshBuilder()
    pants, tunic, boot = cfg["pants"], cfg["tunic"], cfg["boot"]
    t = lambda z: (z - h.TORSO_Z0) / (h.TORSO_Z1 - h.TORSO_Z0)
    mb.tube(*h.TORSO_P, h.TORSO_ROWS, 14 if lod else N, h.TORSO_BONES, [(t(1.0), pants), (t(1.58), tunic), (1.0, tunic)], 1)
    mb.tube(*h.NECK_P, h.NECK_ROWS, 12, [(0.0, "UpperChest"), (0.3, "Neck"), (0.6, "Head")], skin, 2)
    hp.build_head(mb, 18 if lod else 26)
    hp.build_hair(mb, *((24, 6) if lod else (40, 9)), color_dark=hair, color_light=hair_hi or hp.mix(hair, "#FFFFFF", .22))
    mb.ellipsoid((0, 0.0, 0.875), (.115, .1, .075), 12, 5, [(0, "Hips")], pants)
    for s in (1, -1):
        mb.ellipsoid((s * .085, .062, .93), (.105, .095, .1), 10, 5, [(0, "Hips")], pants)
    for side, s in a.SIDES:
        _arm(mb, side, s, tunic, cfg["cuff"], cfg["sleeve_cut"], skin)
        if lod:
            mb.tube(*h.hand_p(s), [(0, .024, .04), (.5, .03, .05), (1, 0, 0)], 8, [(0, f"{side}Hand")], skin)
        else:
            hp.build_hand(mb, side, s, skin)
        lt = lambda z: (h.LEG_Z0 - z) / (h.LEG_Z0 - h.LEG_Z1)
        mb.tube(*h.leg_p(s), h.LEG_ROWS, 9 if lod else 12, h.leg_bones(side), [(lt(.46), pants), (1.0, boot)], 1)
        if lod:
            mb.tube(*h.foot_p(s), h.FOOT_ROWS, 10, h.foot_bones(side), boot)
        else:
            hp.build_boot(mb, side, s, leather=boot)
    if beard:
        _beard(mb, beard_color or hair, beard)
    cfg["fn"](mb, cfg)
    if cfg.get("prop"):
        _prop(mb, cfg["prop"])
    hp.paint(mb, tunic, pants, boot)
    body = mb.to_object("Body")
    loose = [v.index for v in body.data.vertices if not v.groups]
    if loose:
        grp = body.vertex_groups.get("Spine") or body.vertex_groups.new(name="Spine")
        grp.add(loose, 1.0, "REPLACE")
    body.data.materials.append(c.painted_vertex_material(f"mat_{outfit}"))
    c.finalize(body)
    c.smart_uv(body)
    c.bake_albedo(body, 1024, ao=.55, wear=cfg.get("wear", "city"), island=.15, pbr="full")
    body.data.color_attributes.remove(body.data.color_attributes["Col"])
    rig = h.make_rig()
    c.bind_mesh(body, rig)
    bpy.context.view_layer.objects.active = rig
    h.animate(rig)
    _talk(rig, bool(cfg.get("prop")))
    scene.frame_set(0)
    print(f"[hae] tris={c.tri_count()}")
    c.export_glb(c.parse_out(), "NLA_TRACKS")
