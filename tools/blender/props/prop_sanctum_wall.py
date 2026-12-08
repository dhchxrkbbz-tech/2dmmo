"""prop_sanctum_wall: modular sanctum wall tile, 4.0 x 2.0 m footprint (repeat along the collision box)."""
from hae import dungeon as d

mb, th = d.wall("sanctum", 2.0, 4.0, 3.4, False, 13)
d.finish(mb, "prop_sanctum_wall", th, emissive=True)
