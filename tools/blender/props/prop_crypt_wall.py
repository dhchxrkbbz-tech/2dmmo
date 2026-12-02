"""prop_crypt_wall: modular crypt wall tile, 4.0 x 2.0 m footprint (repeat along the collision box)."""
from hae import dungeon as d

mb, th = d.wall("crypt", 2.0, 4.0, 3.2, False, 11)
d.finish(mb, "prop_crypt_wall", th)
