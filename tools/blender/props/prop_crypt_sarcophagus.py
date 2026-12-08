"""prop_crypt_sarcophagus: dungeon-kit set piece (hae/dungeon.py)."""
from hae import dungeon as d

mb, th = d.sarcophagus("crypt")
th = dict(th, wear_o={"moss": .3, "stain": .12})
d.finish(mb, "prop_crypt_sarcophagus", th, 1024, emissive=True)
