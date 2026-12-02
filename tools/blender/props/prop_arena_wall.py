"""prop_arena_wall: modular arena wall tile, 4.0 x 1.0 m footprint (repeat along the collision box)."""
from hae import dungeon as d

mb, th = d.wall("arena", 1.0, 4.0, 2.6, True, 14)
d.finish(mb, "prop_arena_wall", th)
