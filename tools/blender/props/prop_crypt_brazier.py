"""prop_crypt_brazier: dungeon-kit set piece (hae/dungeon.py)."""
from hae import dungeon as d

mb, th = d.brazier("crypt", .4, 3)
d.finish(mb, "prop_crypt_brazier", th, 512, emissive=True)
