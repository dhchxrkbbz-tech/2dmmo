"""weapon_sword_iron: 1.0 m one-handed sword. Origin = grip centre, blade along +Z (Godot +Y = socket +Y)."""
from hae import common as c

c.reset_scene()
mb = c.MeshBuilder()
B = [(0, "x")]
mb.tube((0, 0, -0.07), (0, 0, 0.09), [(0, .022, .022), (.5, .026, .026), (1, .022, .022)], 10, B, "leather", 2)
mb.ellipsoid((0, 0, -0.095), (.034, .034, .03), 12, 6, B, "gold")
mb.tube((-.13, 0, 0.105), (.13, 0, 0.105), [(0, .018, .024), (.5, .03, .034), (1, .018, .024)], 10, B, "gold", 2)
mb.tube((0, 0, 0.11), (0, 0, 0.9), [(0, .034, .011), (.1, .042, .012), (.75, .036, .01), (1, 0, 0)], 4, B,
        [(0.08, "metal_shadow"), (1.0, "#B9BEC8")], 4)
mb.tube((0, 0, 0.12), (0, 0, 0.72), [(0, .012, .016), (1, .008, .014)], 6, B, "metal_shadow", 2)
c.finish_static(mb, "weapon_sword_iron")
