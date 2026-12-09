"""mob_animal_deer: slender stag with antlers on the shared quadruped rig (live-world animals)."""
import bpy

from hae import animal_parts as ap
from hae import common as c

FUR, BELLY, DARK, HOOF, ANTLER = "#9A6B3F", "#DCC9A4", "#4A3523", "#2A2018", "#CBB894"
N = 12

c.reset_scene()
bpy.context.scene.frame_start = 0
mb = c.MeshBuilder()
HB = [(0, "Head")]

mb.tube((0, .46, .72), (0, -.40, .80),
        [(0, 0, 0), (.06, .15, .13), (.25, .2, .16), (.5, .19, .14), (.75, .2, .15), (.93, .16, .12), (1, 0, 0)], 14,
        [(0, "Hips"), (.25, "Hips"), (.45, "Spine"), (.65, "Chest"), (1, "Chest")], FUR, 2)
mb.ellipsoid((0, -.32, .86), (.15, .17, .15), 10, 5, [(0, "Chest")], FUR)
# Long neck rising to a raised head.
mb.tube((0, -.3, .84), (0, -.62, 1.08), [(0, .13, .12), (.5, .09, .08), (1, .075, .07)], N,
        [(0, "Chest"), (.5, "Neck"), (1, "Head")], FUR, 1)
mb.ellipsoid((0, -.5, .92), (.09, .1, .1), 8, 4, [(0, "Neck")], BELLY)
# White rump patch and short tail.
mb.ellipsoid((0, .5, .8), (.13, .1, .14), 8, 4, [(0, "Hips")], BELLY)
mb.tube((0, .56, .84), (0, .68, .8), [(0, .05, .05), (1, 0, 0)], 6, [(0, "Tail1")], BELLY)

# Head.
mb.ellipsoid((0, -.66, 1.1), (.08, .11, .08), 12, 6, HB, FUR)
mb.tube((0, -.7, 1.08), (0, -.9, 1.0), [(0, .07, .075), (.6, .05, .055), (1, .04, .045)], 10, HB,
        [(.6, FUR), (1, DARK)], 1)
mb.ellipsoid((0, -.915, 1.0), (.035, .03, .03), 8, 4, HB, "darkest")
mb.tube((0, -.7, 1.02), (0, -.88, .96), [(0, .035, .06), (1, .02, .035)], 8, [(0, "Head"), (.2, "Jaw"), (1, "Jaw")], BELLY)
for s in (1, -1):
    mb.tube((s * .07, -.64, 1.14), (s * .17, -.6, 1.26), [(0, .035, .02), (.5, .04, .025), (1, 0, 0)], 8, HB, FUR)
    mb.ellipsoid((s * .06, -.74, 1.13), (.02, .02, .018), 8, 4, HB, "glow_amber")
    mb.tube((s * .035, -.62, 1.16), (s * .06, -.62, 1.34), [(0, .018, .018), (1, .014, .014)], 6, HB, ANTLER)
    mb.tube((s * .06, -.62, 1.3), (s * .15, -.7, 1.42), [(0, .014, .014), (1, 0, 0)], 5, HB, ANTLER)
    mb.tube((s * .06, -.62, 1.24), (s * .15, -.52, 1.33), [(0, .014, .014), (1, 0, 0)], 5, HB, ANTLER)
    mb.tube((s * .06, -.62, 1.34), (s * .1, -.62, 1.48), [(0, .014, .014), (1, 0, 0)], 5, HB, ANTLER)

ap.legs(mb, FUR, DARK, HOOF, (.07, .08, .042, .03), (.13, .62, .1, .17, .2), (.12, .66, .08, .12, .16), .07)
ap.paint(mb, FUR, BELLY, DARK, spots=True)
ap.finish(mb, "mob_animal_deer", (.88, 1.0, 1.12))
