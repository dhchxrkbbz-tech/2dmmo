"""prop_wall_window: 4.0 x 0.5 m wall segment with a shuttered window."""
from hae import architecture as a
from hae import common as c

mb, rng = a.new(23)
a.timber_wall(mb, rng, "window")
c.finish_static(mb, "prop_wall_window", 1024, 10.0, pbr="full")
