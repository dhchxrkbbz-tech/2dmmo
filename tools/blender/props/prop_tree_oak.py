"""prop_tree_oak: ~5 m stylized oak; trunk footprint matches the region collision radius 0.6 m at scale 1."""
from hae import common as c

c.reset_scene()
mb = c.MeshBuilder()
B = [(0, "x")]
TRUNK = "#7A5230"
mb.tube((0, 0, -0.05), (0, 0, 3.0),
        [(0, .6, .56), (.06, .5, .47), (.3, .36, .34), (.7, .3, .29), (1, .24, .24)], 12, B,
        [(0.12, "#5E3F26"), (1.0, TRUNK)], 2)
for ang, (dx, dy) in enumerate(((.35, 0), (-.3, .2), (0, -.35), (-.15, -.3))):
    mb.tube((dx, dy, 0.05), (dx * 2.1, dy * 2.1, 0.0), [(0, .13, .1), (1, .06, .04)], 6, B, "#5E3F26")
for p0, p1 in (((0, 0, 2.2), (1.0, .3, 3.3)), ((0, 0, 2.5), (-.9, -.4, 3.4))):
    mb.tube(p0, p1, [(0, .17, .17), (1, .08, .08)], 7, B, TRUNK)
blobs = [((0, 0, 4.0), (1.7, 1.6, 1.15)), ((1.2, .4, 3.4), (1.2, 1.1, .9)), ((-1.2, -.3, 3.5), (1.25, 1.15, .9)),
         ((.3, -1.1, 3.5), (1.0, 1.0, .85)), ((-.3, 1.0, 4.4), (1.1, 1.0, .85)), ((0.1, .1, 4.9), (1.0, .95, .8))]
for centre, radii in blobs:
    mb.ellipsoid(centre, radii, 12, 8, B, [(0.35, "#3F6A30"), (0.7, "cloth_green"), (1.0, "#8DA83E")])
c.finish_static(mb, "prop_tree_oak", 1024, 5.0, wear=("wild", {"dirt": 0.15, "moss": 0.3}))
