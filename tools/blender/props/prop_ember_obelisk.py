"""prop_ember_obelisk: dungeon-kit set piece (hae/dungeon.py)."""
from hae import dungeon as d

mb, th = d.obelisk()
d.finish(mb, "prop_ember_obelisk", th, 1024, emissive=True)
