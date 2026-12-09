"""mob_animal_rabbit: small wild rabbit on the shared quadruped rig (live-world animals)."""
import bpy

from hae import animal_parts as ap
from hae import common as c

FUR, BELLY, DARK, EAR = "#8C7A64", "#E6DCC8", "#4E4034", "#C9A9A0"
c.reset_scene()
bpy.context.scene.frame_start = 0
mb = c.MeshBuilder()
HB = [(0, "Head")]

mb.tube((0, .5, .66), (0, -.34, .74),
        [(0, 0, 0), (.06, .2, .2), (.3, .3, .24), (.55, .27, .2), (.8, .22, .17), (.95, .12, .1), (1, 0, 0)], 14,
        [(0, "Hips"), (.25, "Hips"), (.5, "Spine"), (.7, "Chest"), (1, "Chest")], FUR, 2)
mb.ellipsoid((0, -.26, .78), (.17, .19, .16), 10, 5, [(0, "Chest")], BELLY)
mb.tube((0, -.3, .8), (0, -.54, .86), [(0, .16, .14), (1, .13, .12)], 10, [(0, "Chest"), (.5, "Neck"), (1, "Head")], FUR, 1)
# Round head, blunt muzzle, long ears.
mb.ellipsoid((0, -.62, .86), (.13, .15, .13), 12, 6, HB, FUR)
mb.ellipsoid((0, -.76, .82), (.07, .08, .06), 8, 4, HB, BELLY)
mb.ellipsoid((0, -.83, .84), (.025, .02, .02), 6, 3, HB, "#C98A8A")
mb.ellipsoid((0, -.68, .76), (.06, .08, .05), 8, 4, [(0, "Head"), (.2, "Jaw"), (1, "Jaw")], BELLY)
for s in (1, -1):
    mb.tube((s * .06, -.56, .95), (s * .09, -.5, 1.34), [(0, .05, .02), (.4, .06, .02), (1, .02, .01)], 8, HB, FUR)
    mb.tube((s * .06, -.57, .98), (s * .085, -.51, 1.28), [(0, .035, .012), (.5, .04, .012), (1, .01, .006)], 6, HB, EAR)
    mb.ellipsoid((s * .095, -.72, .9), (.022, .02, .026), 8, 4, HB, "glow_amber")
mb.ellipsoid((0, .86, .66), (.1, .1, .1), 8, 4, [(0, "Tail1")], "#F2EBDD")

ap.legs(mb, FUR, FUR, BELLY, (.07, .1, .05, .04), (.2, .6, .17, .3, .3), (.12, .66, .08, .12, .14), .09)
ap.paint(mb, FUR, BELLY, DARK)
ap.finish(mb, "mob_animal_rabbit", (.55, .62, .5))
