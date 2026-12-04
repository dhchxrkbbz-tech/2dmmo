"""prop_roof_gable: 4 m roof module, ridge along X, 4.8 m deep with thick eaves; built at wall-top height (z 3.1)."""
from hae import architecture as a
from hae import common as c

mb, rng = a.new(25)
a.gable_roof(mb, rng)
c.finish_static(mb, "prop_roof_gable", 1024, 14.0, pbr="full")
