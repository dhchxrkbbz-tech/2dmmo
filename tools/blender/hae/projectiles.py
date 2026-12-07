"""Projectile meshes. Arrow: origin at the nock, tip along Blender +Y (= Godot -Z), length ~0.8 m."""
import math

from hae import common as c

B = [(0, "x")]


def arrow(mb):
    mb.tube((0, 0, 0), (0, 0, 0.72), [(0, .0075, .0075), (1, .0075, .0075)], 8, B, [(0.7, "#D8C9A0"), (1.0, "#B89B6A")], 2)
    mb.tube((0, 0, -0.012), (0, 0, 0.012), [(0, .011, .011), (1, .011, .011)], 8, B, "#5A3720")
    mb.tube((0, 0, 0.66), (0, 0, 0.7), [(0, .0095, .0095), (1, .0095, .0095)], 8, B, "gold")
    mb.tube((0, 0, 0.7), (0, 0, 0.8), [(0, .02, .014), (.35, .016, .012), (1, 0, 0)], 6, B,
            [(0.2, "metal_shadow"), (1.0, "#C9CED8")], 2)
    for i, col in enumerate(("cloth_blue", "cloth_blue", "lightest")):
        a = 2 * math.pi * i / 3
        r = .022
        mb.box((r * math.cos(a), r * math.sin(a), 0.08), (.034, .004, .13), col, yaw=math.degrees(a))


def build(name: str) -> None:
    c.reset_scene()
    mb = c.MeshBuilder()
    arrow(mb)
    for v in mb.bm.verts:
        x, y, z = v.co
        v.co = (x, z, -y)
    c.finish_static(mb, name, size=256, wear="t2", pbr="lite")
