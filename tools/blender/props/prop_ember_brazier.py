"""prop_ember_brazier: dungeon-kit set piece (hae/dungeon.py)."""
from hae import dungeon as d

mb, th = d.brazier("ember", .45, 9, 1.3)
d.finish(mb, "prop_ember_brazier", th, 512, emissive=True)
