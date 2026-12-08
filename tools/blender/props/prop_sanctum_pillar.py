"""prop_sanctum_pillar: sanctum column, collision radius 1.0 m."""
from hae import dungeon as d

mb, th = d.pillar("sanctum", 1.0, 4.4, 23, False)
d.finish(mb, "prop_sanctum_pillar", th, 1024, emissive=True)
