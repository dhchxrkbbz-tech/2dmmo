"""`balance.world.start_region`: where a NEW character starts (default 'haelion'); saved characters keep their region."""
import pytest

from conftest import DATA, WILD
from haelion_server.data import DataError, load_game_data
from haelion_server.world.realm import Realm
from test_data import edit
from test_realm import enter, entered, tick
from test_s062b import _layout, build_world, isle_data_dir  # noqa: F401 (isle_data_dir is a fixture)


@pytest.fixture
def isle_start(isle_data_dir):
    build_world(isle_data_dir.parent / "world" / "forest_isle", _layout())
    edit(isle_data_dir, "balance", lambda b: b["world"].__setitem__("start_region", "forest_isle"))
    return load_game_data(isle_data_dir)


def test_default_is_forest_isle():
    assert DATA.start_region == "forest_isle"
    assert enter(Realm(DATA), 1)[1].region == "forest_isle"


def test_new_character_starts_on_the_isle_and_respawns_there(isle_start):
    r = Realm(isle_start)
    reg = r.worlds["forest_isle"].region
    s, p, st = enter(r, 1)
    assert p.region == "forest_isle" and (p.x, p.z) == tuple(reg.spawn) and st["pos"] == list(reg.spawn)
    s, d, _ = entered(r, "forest_isle", 2, hp=0)
    assert d.region == "forest_isle" and (d.x, d.z) == tuple(reg.respawn) and d.hp == d.hp_max


def test_isle_starter_discovers_and_uses_waypoints(isle_start):
    r = Realm(isle_start)
    s, p, _ = enter(r, 1)
    tick(r)
    assert "forest_capital" in p.waypoints
    p.waypoints.add("rootway_post")
    r.teleport(p, "rootway_post")
    wp = r.waypoints["rootway_post"][1]
    assert (p.x, p.z) == (wp.x, wp.z)


def test_saved_haelion_character_stays_in_haelion(isle_start):
    r = Realm(isle_start)
    s, p, st = entered(r, "haelion", 1)
    assert p.region == "haelion" and st["pos"] == list(WILD)


def test_start_region_must_have_its_world(isle_data_dir, monkeypatch):
    edit(isle_data_dir, "balance", lambda b: b["world"].__setitem__("start_region", "forest_isle"))
    monkeypatch.setattr("haelion_server.data.sites.terrain_folder", lambda root, name: None)
    with pytest.raises(DataError, match=r"start_region 'forest_isle' has no map yet"):
        load_game_data(isle_data_dir)


@pytest.mark.parametrize("bad", ["atlantis", "sample", "crypt_of_whispers"])
def test_start_region_must_be_a_playable_region(isle_data_dir, bad):
    edit(isle_data_dir, "balance", lambda b: b["world"].__setitem__("start_region", bad))
    with pytest.raises(DataError, match="start_region"):
        load_game_data(isle_data_dir)
