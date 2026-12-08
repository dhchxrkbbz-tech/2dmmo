"""prop_crypt_pillar: crypt column, collision radius 0.8 m."""
from hae import dungeon as d

mb, th = d.pillar("crypt", 0.8, 3.6, 21, False)
d.finish(mb, "prop_crypt_pillar", th, 1024)
