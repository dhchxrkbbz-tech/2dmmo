"""prop_wall_plaster: 4.0 x 0.5 m timber-frame wall segment, 3.2 m tall."""
from hae import architecture as a
from hae import common as c

mb, rng = a.new(21)
a.timber_wall(mb, rng)
c.finish_static(mb, "prop_wall_plaster", 1024, 10.0, pbr="full")
