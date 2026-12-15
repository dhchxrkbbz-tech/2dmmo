"""S-062b: the giant-forest island region (shared/data/regions/forest_isle.json): named sites resolved from the map's
features.json, the gate while the map does not exist, deck floors, level variants, the island camps and the pacing."""
import json
import logging
import math
import shutil
import sys
from pathlib import Path

import pytest

from conftest import DATA, ROOT
from haelion_server.data import DataError, load_game_data
from haelion_server.data.sites import deck_y
from haelion_server.world.realm import Realm
from haelion_server.world.world import World
from test_combat import tick
from test_data import REAL, data_dir, edit  # noqa: F401 (data_dir is a fixture)
from test_world import join

LAYOUT = ROOT / "tools" / "worldgen" / "forest_layout.json"  # the client session's draft; read by this fixture only
GROUND = 5.0
PX = 16.0  # metres per pixel of the synthetic map
SHORT = {"rootway": "rootway", "ravine_shade": "ravine", "deepwood": "deepwood"}


def _layout():
    if not LAYOUT.is_file():
        pytest.skip("tools/worldgen/forest_layout.json not available")
    return json.loads(LAYOUT.read_text(encoding="utf-8"))


def site_pois(lay):
    """The POIs the real map's features.json must carry (names: see the _note of regions/forest_isle.json)."""
    pois = {"player_spawn": lay["capital"]["player_spawn"], "respawn_capital": lay["capital"]["respawn"],
            "capital": lay["capital"]["center"], "crypt_entrance": lay["crypt_entrance"]["pos"],
            lay["boss_site"]["id"]: lay["boss_site"]["pos"]}
    pois.update({o["id"]: o["pos"] for o in lay["outposts"]})
    pois.update({c["id"]: c["pos"] for c in lay["camps"]})
    pois.update({lk["id"]: lk["pos"] for lk in lay["lookouts"]})
    n: dict[str, int] = {}
    for w in lay["wildlife"]:
        k = SHORT[w["zone"]]
        n[k] = n.get(k, 0) + 1
        pois[f"wild_{k}_{n[k]}"] = w["pos"]
    return pois


def build_world(folder: Path, lay, *, drop=(), deck_extra=True, no_decks=False, safe=True, skew=None):
    """A flat 1536 m synthetic map `forest_isle` with the layout's sites as POIs, its zones and one deck per deck camp."""
    folder.mkdir(parents=True)
    n = int(1536 / PX)
    (folder / "meta.json").write_text(json.dumps({
        "resolution_m": PX, "width_px": n, "height_px": n, "height_min": GROUND, "height_max": GROUND + 1.0,
        "water_depth_max": 1.0}), encoding="utf-8")
    (folder / "height.r16").write_bytes(bytes(n * n * 2))
    (folder / "water.r16").write_bytes(bytes(n * n * 2))
    (folder / "slope.r8").write_bytes(bytes(n * n))
    (folder / "objects.json").write_text(json.dumps({"objects": []}), encoding="utf-8")
    (folder / "water.json").write_text(json.dumps({"rivers": [], "lakes": [], "bridges": []}), encoding="utf-8")
    pois = {k: v for k, v in site_pois(lay).items() if k not in drop}
    if skew:
        pois = {k: [v[0] + skew[0], v[1] + skew[1]] for k, v in pois.items()}
    zones = []
    for z in lay["zones"]:
        shape = {"shape": "polygon", "points": z["poly"]}
        zones += [{"type": "level", "range": z["levels"], **shape}, {"type": "area", "id": z["id"], **shape}]
    if safe:
        zones.append({"type": "safe", "shape": "circle", "id": "capital", "center": lay["capital"]["center"],
                      "radius": lay["capital"]["safe_radius_m"]})
        zones += [{"type": "safe", "shape": "circle", "id": o["id"], "center": o["pos"], "radius": o["safe_radius_m"]}
                  for o in lay["outposts"]]
    (folder / "features.json").write_text(json.dumps({
        "version": 1, "zones": zones, "pois": [{"id": k, "type": "poi", "pos": v, "radius": 4} for k, v in pois.items()]}),
        encoding="utf-8")
    if not no_decks:
        surfaces = []
        for c in lay["camps"]:
            if c.get("deck"):
                x, z = c["pos"]
                for sid, up in ((c["id"], c["deck_height_m"]), (c["id"] + "_crown", c["deck_height_m"] + 12)):
                    if sid.endswith("_crown") and not deck_extra:
                        continue
                    y = GROUND + up
                    surfaces.append({"id": sid, "kind": "poly", "pts": [[x - 14, y, z - 14], [x + 14, y, z - 14],
                                     [x + 14, y, z + 14], [x - 14, y, z + 14]], "edges": ["open"] * 4})
        (folder / "decks.json").write_text(json.dumps({"version": 1, "surfaces": surfaces}), encoding="utf-8")


@pytest.fixture
def isle_data_dir(tmp_path):
    """A copy of shared/data next to a world folder that holds the synthetic forest_isle map."""
    shutil.copytree(REAL, tmp_path / "data")
    return tmp_path / "data"


@pytest.fixture
def isle(isle_data_dir):
    lay = _layout()
    build_world(isle_data_dir.parent / "world" / "forest_isle", lay)
    return load_game_data(isle_data_dir), lay


# --- the gate ------------------------------------------------------------------------------------------------------------

def test_without_its_map_the_region_is_skipped_with_a_warning(isle_data_dir, caplog, monkeypatch):
    # forest_isle is the start region by default (a missing start map is a DataError: test_start_region.py), so pin haelion
    edit(isle_data_dir, "balance", lambda b: b["world"].__setitem__("start_region", "haelion"))
    monkeypatch.setattr("haelion_server.data.sites.terrain_folder", lambda root, name: None)
    with caplog.at_level(logging.WARNING, logger="haelion_server.data.sites"):
        gd = load_game_data(isle_data_dir)
    assert "forest_isle" not in gd.regions and "isle_crypt" not in gd.regions and "isle_crypt" not in gd.dungeons
    assert not [n for n in gd.npcs.values() if n["region"] == "forest_isle"]
    assert "region 'forest_isle' skipped" in caplog.text and "features.json does not exist yet" in caplog.text
    assert "haelion" in gd.regions and "crypt_of_whispers" in gd.dungeons and "whisper_lich_l10" in gd.bosses


# --- site resolution -----------------------------------------------------------------------------------------------------

def test_positions_come_from_the_named_sites_plus_offsets(isle):
    gd, lay = isle
    r, sites = gd.regions["forest_isle"], site_pois(lay)
    assert list(r["spawn"]) == lay["capital"]["player_spawn"] and list(r["respawn"]) == lay["capital"]["respawn"]
    wp = {w["id"]: w for w in r["waypoints"]}
    assert list(wp["rootway_post"]["pos"]) == lay["outposts"][0]["pos"]
    sx, sz = sites["player_spawn"]
    assert list(wp["forest_capital"]["pos"]) == [sx, sz - 6]
    assert list(gd.npcs["isle_merchant_capital"]["pos"]) == [sx + 8, sz - 2]
    ent = gd.dungeons["isle_crypt"]["entrance"]
    cx, cz = sites["crypt_entrance"]
    assert (list(ent["pos"]), list(ent["arrive"])) == ([cx, cz], [cx, cz + 7])
    spawn = {(m["mob"], tuple(m["pos"])) for m in r["mob_spawns"]}
    assert ("forest_wolf", tuple(sites["wild_deepwood_1"])) in spawn and ("rabbit", tuple(sites["wild_rootway_1"])) in spawn
    assert {tuple(c["pos"]) for c in r["camps"]} == {tuple(sites[c["id"]]) for c in lay["camps"]} | {tuple(sites["hollow_giant"])}


def test_a_shifted_site_moves_its_content(isle_data_dir):
    lay = _layout()
    build_world(isle_data_dir.parent / "world" / "forest_isle", lay, skew=(7, -9))
    gd = load_game_data(isle_data_dir)
    assert list(gd.regions["forest_isle"]["spawn"]) == [lay["capital"]["player_spawn"][0] + 7, lay["capital"]["player_spawn"][1] - 9]


def test_a_map_that_lacks_a_site_is_a_load_error_naming_it(isle_data_dir):
    lay = _layout()
    build_world(isle_data_dir.parent / "world" / "forest_isle", lay, drop=("goblin_hollow", "wild_ravine_1"))
    with pytest.raises(DataError, match=r"forest_isle: sites missing .*\['goblin_hollow', 'wild_ravine_1'\]"):
        load_game_data(isle_data_dir)


def test_the_spawn_must_lie_in_a_safe_zone(isle_data_dir):
    build_world(isle_data_dir.parent / "world" / "forest_isle", _layout(), safe=False)
    with pytest.raises(DataError, match="'spawn' .* is not inside a safe zone"):
        load_game_data(isle_data_dir)


def test_a_camp_must_fit_the_level_band_of_its_zone(isle_data_dir):
    build_world(isle_data_dir.parent / "world" / "forest_isle", _layout())
    p = isle_data_dir / "regions" / "forest_isle.json"
    reg = json.loads(p.read_text(encoding="utf-8"))
    reg["camps"][0] = {**reg["camps"][0], "mob": "goblin_brute"}  # level 9 in the 1-4 zone
    p.write_text(json.dumps(reg), encoding="utf-8")
    with pytest.raises(DataError, match="goblin_brute.*does not fit the level band"):
        load_game_data(isle_data_dir)


# --- deck floors ---------------------------------------------------------------------------------------------------------

def test_a_deck_camp_stands_on_the_floor_nearest_the_layout_height(isle):
    gd, lay = isle
    decks = {c["id"]: c for c in lay["camps"] if c.get("deck")}
    on = {c["site"]: c for c in gd.regions["forest_isle"]["camps"] if c.get("deck")}
    assert set(on) == set(decks)
    for sid, c in on.items():  # two floors stand there (+16 and +28 m): the one at deck_height_m wins
        assert c["y"] == GROUND + decks[sid]["deck_height_m"]
    assert all("y" not in c for c in gd.regions["forest_isle"]["camps"] if not c.get("deck"))


def test_deck_floor_rule_highest_without_a_height_and_loud_when_nothing_matches(isle):
    gd, lay = isle
    t = gd.terrains["forest_isle"]
    x, z = next(c["pos"] for c in lay["camps"] if c.get("deck"))
    assert deck_y(t, x, z, None, "t") == GROUND + 28
    assert deck_y(t, x, z, 20, "t") == GROUND + 16  # between the two floors: the nearer one
    with pytest.raises(DataError, match="nearest deck floor .* is 16.0 m above the ground, expected about 3"):
        deck_y(t, x, z, 3, "t")
    with pytest.raises(DataError, match="no deck floor"):
        deck_y(t, 5.0, 5.0, 16, "t")


def test_a_deck_camp_without_a_deck_floor_in_the_map_is_a_load_error(isle_data_dir):
    build_world(isle_data_dir.parent / "world" / "forest_isle", _layout(), no_decks=True)
    with pytest.raises(DataError, match="no deck floor at"):
        load_game_data(isle_data_dir)


# --- the island world ----------------------------------------------------------------------------------------------------

def test_the_island_world_wakes_a_deck_camp_on_its_platform(isle):
    gd, lay = isle
    w = World(gd, "forest_isle", camps=True)
    assert w.camps is not None and len(w.camps.camps) == len(lay["camps"]) + 1
    site = next(s for s in (c.site for c in w.camps.camps) if s.y is not None)
    w.camps.cells = {(math.floor(site.x / 64), math.floor(site.z / 64)): [w.camps.camps[site.id]]}
    _, p, _ = join(w, pos=(site.x + 30, site.z))
    p.hp = p.hp_max = 10 ** 7
    tick(w, w.camps.cfg["activation"]["check_ticks"] + 1)
    c = w.camps.camps[site.id]
    assert c.active and len(c.members) == site.size
    assert all(m.deck is not None and m.fy == site.y and m.home_fy == site.y for m in c.members)
    assert sum(m.elite for m in c.members) == 1


def test_the_island_realm_builds_and_the_crypt_is_open_to_level_8(isle):
    gd, _ = isle
    Realm(gd)  # every region, the island among them, becomes a world; the crypt template is an instance
    d = gd.dungeons["isle_crypt"]
    assert d["region"] == "isle_crypt" and d["min_level"] == 8 and d["boss"] == "whisper_lich_l10"
    assert gd.regions["isle_crypt"]["boss_spawn"]["boss"] == "whisper_lich_l10"
    assert gd.bosses["whisper_lich_l10"]["phases"] == gd.bosses["whisper_lich"]["phases"]


def test_the_island_world_has_no_haelion_spawns_and_its_wildlife_flees_or_fights(isle):
    gd, _ = isle
    w = World(gd, "forest_isle")
    protos = {m.proto for m in w.mobs}
    assert protos == {"rabbit", "deer", "young_wolf", "wild_boar", "forest_wolf"}
    assert len(w.mobs) == sum(s["count"] for s in gd.regions["forest_isle"]["mob_spawns"])


# --- level variants ------------------------------------------------------------------------------------------------------

VARIANTS = {"bandit_ruffian_l7": 7, "cultist_acolyte_l8": 8, "grave_knight_l10": 10, "whisper_lich_l10": 10}
SOLO_TUNED = {"grave_knight_l10", "whisper_lich_l10"}


@pytest.mark.parametrize("vid,level", VARIANTS.items())
def test_a_variant_keeps_model_and_abilities_and_scales_the_stats_with_its_level(vid, level):
    v = DATA.mobs[vid]
    b = DATA.mobs[v["variant_of"]]
    assert v["level"] == level and (b["level"] > level) and all(v[k] == b[k] for k in ("model", "rig", "rank", "abilities", "loot_table"))
    assert v["hp"] < b["hp"] and v["defense"] <= b["defense"] and v["attack"] <= b["attack"]
    sys.path.insert(0, str(ROOT / "server" / "tools"))
    import pacing
    mean = lambda mob, lv: sum(pacing.hits_to_kill(DATA, c, lv, mob) for c in DATA.classes) / len(DATA.classes)  # noqa: E731
    # the hp is set so that the classes need as many hits at the variant's level as at the base mob's (mean over the classes);
    # the solo crypt's variants are tuned lighter (S-064: no telegraphs to dodge, no healing between fights), never heavier
    if vid in SOLO_TUNED:
        assert mean(vid, level) <= mean(v["variant_of"], b["level"]) * 1.05
    else:
        assert mean(vid, level) == pytest.approx(mean(v["variant_of"], b["level"]), rel=0.05)


def test_a_variant_must_derive_from_a_mob_with_the_same_model_and_abilities(data_dir):
    def bad(m):
        m["bandit_ruffian_l7"]["model"] = "mob_forest_wolf"
    edit(data_dir, "mobs", bad)
    with pytest.raises(DataError, match="a variant keeps its base mob's model"):
        load_game_data(data_dir)


def test_the_island_camp_templates_never_serve_the_generated_haelion_camps():
    for tid in ("isle_bandit_camp", "isle_cultist_circle"):
        assert DATA.camps["templates"][tid]["fixed_only"]
    before = World(DATA, "haelion", camps=True).camps.camps
    assert not any(c.site.template.startswith("isle_") for c in before)


def test_the_island_roster_fits_the_zone_bands():
    r = {"rootway": (1, 4), "ravine_shade": (4, 7), "deepwood": (7, 10)}
    by_site = {c["site"]: c for c in json.loads((REAL / "regions" / "forest_isle.json").read_text(encoding="utf-8"))["camps"]}
    lv = {s: DATA.mobs[c["mob"]]["level"] for s, c in by_site.items()}
    assert max(lv.values()) <= 10 and min(lv.values()) >= 2
    assert lv["goblin_hollow"] <= r["rootway"][1] and r["ravine_shade"][0] <= lv["raider_ford"] <= r["ravine_shade"][1]
    assert lv["cultist_treecamp"] == 10 and lv["bandit_treecamp"] == 7


# --- pacing --------------------------------------------------------------------------------------------------------------

def test_the_region_xp_mult_scales_the_mob_xp_and_sets_the_island_pace(isle):
    sys.path.insert(0, str(ROOT / "server" / "tools"))
    import pacing
    from haelion_server.world import progression
    from test_world import FakeSession, char
    gd, _ = isle
    assert gd.regions["forest_isle"]["xp_mult"] == 0.78 and "xp_mult" not in gd.regions["haelion"]
    w = World(gd, "forest_isle")
    p, _ = w.enter(FakeSession(), char(1))
    m = next(e for e in w.mobs if gd.mobs[e.proto]["level"] <= 2)
    m.threat = {p.id: 1.0}
    progression.award_xp(w, w.combat, m)
    assert p.level == 1 and p.xp == round(gd.mobs[m.proto]["xp_reward"] * 0.78 * progression.xp_factor(w, 1, m.level))
    assert 1.3 < pacing.simulate(gd, "warrior", 10, "forest_isle")[10] < 1.7  # S-064: about 1.5 h on mob xp alone


def test_pacing_can_be_pointed_at_the_island_and_ignores_haelion_quests(isle):
    sys.path.insert(0, str(ROOT / "server" / "tools"))
    import pacing
    gd, _ = isle
    t = pacing.simulate(gd, "warrior", 10, "forest_isle")
    assert 0.5 < t[5] < t[10] < 3.0  # level 10 is reachable on mob xp alone (the island has no quests), in a sane time
    groups = pacing._camps(gd, "forest_isle")
    assert {g["mob"] for g in groups} >= {"goblin_scrapper", "cultist_acolyte", "rabbit"}
    assert not [q for q in gd.quests.values() if gd.npcs[q["giver"]]["region"] == "forest_isle"]
