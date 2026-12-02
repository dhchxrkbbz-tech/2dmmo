"""prop_bastion_wall: modular bastion wall tile, 4.0 x 2.0 m footprint (repeat along the collision box)."""
from hae import dungeon as d

mb, th = d.wall("bastion", 2.0, 4.0, 3.2, False, 12)
d.finish(mb, "prop_bastion_wall", th)
