"""prop_bastion_pillar: bastion column, collision radius 0.8 m."""
from hae import dungeon as d

mb, th = d.pillar("bastion", 0.8, 3.6, 22, False)
d.finish(mb, "prop_bastion_pillar", th, 1024)
