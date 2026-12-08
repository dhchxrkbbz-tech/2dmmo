"""prop_ember_gate: dungeon-kit set piece (hae/dungeon.py)."""
from hae import dungeon as d

mb, th = d.ember_gate()
d.finish(mb, "prop_ember_gate", th, 1024, emissive=True)
