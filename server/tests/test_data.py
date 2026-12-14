import json
import shutil
from pathlib import Path

import pytest

from haelion_server.data import DataError, load_game_data

REAL = Path(__file__).resolve().parents[2] / "shared" / "data"

# Assumed average earn rate over the whole 1-60 climb; used only to sanity check the curve length.
ASSUMED_XP_PER_HOUR = 25000


@pytest.fixture
def data_dir(tmp_path):
    shutil.copytree(REAL, tmp_path / "d")
    return tmp_path / "d"


def edit(data_dir, name, fn):
    p = data_dir / f"{name}.json"
    obj = json.loads(p.read_text(encoding="utf-8"))
    fn(obj)
    p.write_text(json.dumps(obj), encoding="utf-8")


def test_real_data_validates_and_is_immutable():
    gd = load_game_data(REAL)
    assert set(gd.classes) == {"warrior", "ranger", "mage"}
    assert all(len(c["abilities"]) == 4 and c["rmb"] for c in gd.classes.values())
    assert "skeleton_warrior" in gd.mobs
    with pytest.raises(TypeError):
        gd.balance["damage"]["k"] = 1


def test_xp_curve_monotonic_and_plausible_length():
    gd = load_game_data(REAL)
    steps = [gd.xp_to_next(n) for n in range(1, gd.balance["xp"]["max_level"])]
    assert all(b > a for a, b in zip(steps, steps[1:]))
    hours = sum(steps) / ASSUMED_XP_PER_HOUR
    assert 100 <= hours <= 150, hours


@pytest.mark.parametrize("name,fn,expect", [
    ("mobs", lambda o: o["skeleton_warrior"].pop("hp"), "mobs.json: skeleton_warrior: missing field 'hp'"),
    ("classes", lambda o: o["warrior"]["abilities"].__setitem__(0, "nope"), "classes.json: warrior: unknown ability 'nope'"),
    ("classes", lambda o: o["warrior"]["abilities"].append("nope"), "classes.json: warrior: 'abilities' must list exactly 4"),
    ("classes", lambda o: o["warrior"].__setitem__("rmb", "cleave"), "classes.json: warrior: 'rmb' and 'abilities' must be distinct"),
    ("items", lambda o: o["types"]["shield"].__setitem__("two_handed", True), "items.json: types.shield: 'two_handed' must be true and only on a weapon type"),
    ("classes", lambda o: o["warrior"]["abilities"].__setitem__(0, "smite"), "classes.json: warrior: ability 'smite' belongs to class 'mage'"),
    ("abilities", lambda o: o["cleave"].__setitem__("cooldown_s", -1), "abilities.json: cleave: 'cooldown_s' must be > 0"),
    ("abilities", lambda o: o["cleave"].__setitem__("class", "priest"), "abilities.json: cleave: unknown class 'priest'"),
    ("abilities", lambda o: o["smite"].__setitem__("heal_pct", 0.1), "exactly one of"),
    ("abilities", lambda o: o["smite"].__setitem__("shape", "cone"), "unknown shape 'cone'"),
    ("balance", lambda o: o["xp"].__setitem__("g", 1), "balance.json: xp.g must be > 1"),
    ("balance", lambda o: o["dodge"].__setitem__("iframe_s", 5), "iframe_s"),
    ("balance", lambda o: o["world"].__setitem__("fixed_time", 1), "world.fixed_time must be in"),
    ("balance", lambda o: o["world"].__setitem__("weather_enabled", 0), "weather_enabled must be true or false"),
    ("items", lambda o: o["bases"]["sword_t1"].pop("name"), "items.json: bases.sword_t1: missing field 'name'"),
    ("items", lambda o: o["bases"]["arcane_dust"].__setitem__("name", ""), "items.json: bases.arcane_dust: 'name' must be a non-empty string"),
    ("sets", lambda o: o["vanguard_t2"].__setitem__("name", ""), "sets.json: vanguard_t2: 'name' must be a non-empty string"),
    ("classes", lambda o: o["ranger"]["growth_weights"].__setitem__("dex", 0.9), "classes.json: ranger: 'growth_weights' must sum to 1"),
])
def test_broken_data_fails_with_clear_error(data_dir, name, fn, expect):
    edit(data_dir, name, fn)
    with pytest.raises(DataError, match=expect.replace("(", r"\(")):
        load_game_data(data_dir)


def test_invalid_json_and_missing_file(data_dir):
    (data_dir / "mobs.json").write_text("{oops", encoding="utf-8")
    with pytest.raises(DataError, match="mobs.json: invalid JSON"):
        load_game_data(data_dir)
    (data_dir / "mobs.json").unlink()
    with pytest.raises(DataError, match="mobs.json: cannot read"):
        load_game_data(data_dir)


@pytest.mark.parametrize("fn,expect", [
    (lambda o: o["mob_spawns"][0].__setitem__("mob", "ghost"), "crypt_of_whispers: mob_spawns\\[0\\]: unknown mob 'ghost'"),
    (lambda o: o["obstacles"][0].__setitem__("shape", "hex"), "obstacles\\[0\\]: 'shape' must be"),
    (lambda o: o["obstacles"][0].__setitem__("pos", [999, 0]), "obstacles\\[0\\]: 'pos' must be inside bounds"),
    (lambda o: o.__setitem__("spawn", [999, 0]), "spawn and respawn must be inside bounds"),
    (lambda o: o.pop("respawn"), "missing field 'respawn'"),
])
def test_broken_region_fails(data_dir, fn, expect):
    p = data_dir / "regions" / "crypt_of_whispers.json"
    obj = json.loads(p.read_text(encoding="utf-8"))
    fn(obj)
    p.write_text(json.dumps(obj), encoding="utf-8")
    with pytest.raises(DataError, match=expect):
        load_game_data(data_dir)
