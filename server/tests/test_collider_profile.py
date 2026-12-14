"""Tapered trunk colliders (`collision.profile`) loaded through `_object_colliders` (S-060 fix)."""
from haelion_server.world.region import _object_colliders, profile_radius


def _trunk() -> dict:
    return {"pos": [10.0, 20.0], "collision": {"shape": "circle", "r": 6.5, "y0": 0.0, "y1": 90.0,
                                                "profile": [[0.0, 9.0], [6.0, 6.5], [60.0, 4.0]]}}


def test_profile_trunk_loads_as_round_shape() -> None:
    cols = _object_colliders([_trunk()])
    shapes = cols.near(10.0, 20.0)
    assert len(shapes) == 1 and shapes[0][0] == 2
    # the grid extent uses the widest radius, so the flared base is found 9 m out
    assert cols.near(10.0 + 8.9, 20.0) == shapes


def test_profile_radius_tapers_with_height() -> None:
    prof = ((0.0, 9.0), (6.0, 6.5), (60.0, 4.0))
    assert profile_radius(prof, 0.3, 1.8) > 8.0
    assert abs(profile_radius(prof, 60.0, 61.5) - 4.0) < 1e-9
