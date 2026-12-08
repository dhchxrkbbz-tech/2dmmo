"""prop_arena_pillar: arena column, collision radius 1.0 m."""
from hae import dungeon as d

mb, th = d.pillar("arena", 1.0, 4.2, 24, True)
d.finish(mb, "prop_arena_pillar", th, 1024)
