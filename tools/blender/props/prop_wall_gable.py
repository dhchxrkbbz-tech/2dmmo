"""prop_wall_gable: triangular gable-end infill, sits on a 4 m wall at z=3.2."""
from hae import architecture as a
from hae import common as c

mb, rng = a.new(24)
a.gable_wall(mb)
c.finish_static(mb, "prop_wall_gable", 1024, 10.0, pbr="full")
