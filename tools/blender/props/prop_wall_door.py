"""prop_wall_door: 4.0 x 0.5 m wall segment with a 1.2 x 2.6 m plank door and stone step."""
from hae import architecture as a
from hae import common as c

mb, rng = a.new(22)
a.timber_wall(mb, rng, "door")
c.finish_static(mb, "prop_wall_door", 1024, 10.0, pbr="full")
