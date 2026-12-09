"""mob_animal_boar: stocky wild boar with tusks and bristle ridge on the shared quadruped rig (live-world animals)."""
import bpy

from hae import animal_parts as ap
from hae import common as c

FUR, BELLY, DARK, SNOUT, TUSK = "#5A4A3C", "#8A7358", "#2A211C", "#9A7468", "#EFE6D0"
c.reset_scene()
bpy.context.scene.frame_start = 0
mb = c.MeshBuilder()
HB = [(0, "Head")]

mb.tube((0, .5, .72), (0, -.46, .78),
        [(0, 0, 0), (.05, .2, .2), (.22, .3, .27), (.5, .31, .27), (.78, .33, .27), (.93, .27, .22), (1, 0, 0)], 16,
        [(0, "Hips"), (.25, "Hips"), (.45, "Spine"), (.65, "Chest"), (1, "Chest")], FUR, 2)
mb.ellipsoid((0, -.36, .84), (.28, .26, .25), 12, 6, [(0, "Chest")], DARK)
# Bristle ridge along the back.
for i in range(8):
    y = .4 - i * .12
    z = .72 + (.48 - y) / .94 * .06 + .27
    mb.tube((0, y, z - .04), (0, y - .05, z + .09 + .03 * (2 < i < 6)), [(0, .05, .035), (1, 0, 0)], 6,
            [(0, "Spine" if 1 < i < 6 else ("Hips" if i < 2 else "Chest"))], DARK)
mb.tube((0, -.4, .86), (0, -.62, .86), [(0, .25, .24), (.6, .22, .2), (1, .19, .17)], 12,
        [(0, "Chest"), (.5, "Neck"), (1, "Head")], FUR, 1)

# Wedge head with a flat snout disc and upward tusks.
mb.ellipsoid((0, -.68, .84), (.2, .2, .17), 12, 6, HB, FUR)
mb.tube((0, -.72, .82), (0, -.94, .76), [(0, .13, .12), (.6, .1, .09), (1, .09, .08)], 12, HB, [(.5, FUR), (1, SNOUT)], 1)
mb.tube((0, -.93, .765), (0, -.98, .765), [(0, .09, .075), (1, .09, .075)], 12, HB, SNOUT)
for s in (1, -1):
    mb.ellipsoid((s * .03, -.985, .77), (.012, .01, .012), 6, 3, HB, "darkest")
mb.tube((0, -.72, .72), (0, -.9, .68), [(0, .06, .1), (1, .04, .07)], 8, [(0, "Head"), (.2, "Jaw"), (1, "Jaw")], SNOUT)
for s in (1, -1):
    mb.tube((s * .07, -.88, .74), (s * .1, -.99, .86), [(0, .02, .02), (.5, .018, .018), (1, 0, 0)], 6, HB, TUSK)
    mb.tube((s * .1, -.62, .93), (s * .14, -.58, 1.03), [(0, .06, .035), (1, 0, 0)], 8, HB, DARK)
    mb.ellipsoid((s * .11, -.8, .87), (.016, .014, .014), 6, 3, HB, "glow_amber")
mb.tube((0, .46, .8), (0, .62, .76), [(0, .035, .035), (1, .015, .015)], 6, [(0, "Tail1")], DARK)

ap.legs(mb, FUR, "#3E3228", "#1E1712", (.1, .1, .07, .05), (.2, .64, .13, .2, .22), (.2, .68, .12, .17, .22), .08)
ap.paint(mb, FUR, BELLY, DARK)
ap.finish(mb, "mob_animal_boar", (1.2, .92, .72))
