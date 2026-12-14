import random

import pytest

from conftest import DATA
from haelion_server.data import DataError, load_game_data
from haelion_server.items import roll_item
from haelion_server.world import inventory as inv
from haelion_server.world import loot
from haelion_server.world.realm import Realm
from test_combat import place
from test_data import data_dir, edit  # noqa: F401 (data_dir is a fixture)
from test_dungeon import D, LEVEL, at_portal, evs, inside
from test_loot import city_player, lw  # noqa: F401 (lw is a fixture)
from test_realm import tick

B = "whisper_lich"
SPEC = DATA.bosses[B]
LOOT = DATA.loot[B]
UNIQUES = LOOT["unique"]["bases"]


def arena(realm=None, cid=1):
    """A player in the dungeon, standing in the boss arena well outside the boss's aggro range."""
    r = realm or Realm(DATA)
    s, p, w = inside(r, cid)
    place(w, p, 0.0, 67.0)
    p.hp = p.hp_max = 10 ** 6
    return r, s, p, w, w.boss_fight


def pull(r, p, w):
    place(w, p, 0.0, 74.0)
    tick(r, 2)  # the AI aggros first, the fight notices the threat on the next tick


def bosses_evs(s):
    return evs(s, "boss")


def test_boss_data():
    mob = DATA.mobs[B]
    assert mob["rank"] == "boss" and mob["model"] == "boss_whisper_lich" and mob["loot_table"] == B
    assert [ph["hp_pct"] for ph in SPEC["phases"]] == [100, 60, 30] and SPEC["enrage_s"] == 180 and SPEC["enrage_dmg_mult"] == 3
    shapes = {DATA.abilities[a]["shape"] for a in SPEC["phases"][0]["abilities"]}
    assert shapes == {"target", "circle"} and "mechanics" not in SPEC["phases"][0]
    assert SPEC["phases"][1]["adds"]["count"] == 2 and SPEC["phases"][1]["adds"]["mob"] == "crypt_skeleton"
    assert SPEC["phases"][2]["cooldown_mult"] < 1 and DATA.dungeons[D]["boss"] == B
    for u in UNIQUES:
        b = DATA.items["bases"][u]
        assert b["unique"] and len(b["affixes"]) >= 3 and 2 <= len(UNIQUES) <= 3


@pytest.mark.parametrize("name,fn,expect", [
    ("bosses", lambda o: o[B].__setitem__("enrage_s", 0), "'enrage_s' must be > 0"),
    ("bosses", lambda o: o[B].__setitem__("enrage_dmg_mult", 0.5), "'enrage_dmg_mult' must be >= 1"),
    ("bosses", lambda o: o[B]["phases"][0].__setitem__("hp_pct", 90), "start at 100"),
    ("bosses", lambda o: o[B]["phases"][2].__setitem__("hp_pct", 60), "strictly decrease"),
    ("bosses", lambda o: o[B]["phases"][1].__setitem__("abilities", ["cleave"]), "non-empty list of mob abilities"),
    ("bosses", lambda o: o[B]["phases"][1]["adds"].__setitem__("mob", B), "known normal mob"),
    ("bosses", lambda o: o[B]["phases"][1]["adds"].__setitem__("positions", []), "'positions' must be"),
    ("bosses", lambda o: o[B]["phases"][1].__setitem__("speed_mult", 0), "'speed_mult' must be > 0"),
    ("bosses", lambda o: o.__setitem__("skeleton_warrior", o[B]), "rank 'boss'"),
    ("dungeons", lambda o: o[D].pop("boss"), "must match the template's boss_spawn"),
    ("dungeons", lambda o: o[D].__setitem__("boss", "ghost"), "must match the template's boss_spawn"),
    ("loot", lambda o: o[B]["unique"].__setitem__("bases", ["sword_t1"]), "unique item bases"),
    ("loot", lambda o: o[B]["unique"].__setitem__("chance", 1.5), "unique 'chance'"),
    ("loot", lambda o: o[B]["guaranteed"].__setitem__("count", 0), "'count' must be > 0"),
])
def test_boss_validation(data_dir, name, fn, expect):  # noqa: F811
    edit(data_dir, name, fn)
    with pytest.raises(DataError, match=expect):
        load_game_data(data_dir)


def test_boss_spawns_with_flag_in_snapshot_on_first_appearance_only():
    r, s, p, w, fight = arena()
    b = fight.boss
    assert b.boss and b.proto == B and (b.x, b.z) == (0.0, 82.0) and b.hp == b.hp_max == DATA.mobs[B]["hp"]
    place(w, p, 0.0, 70.0)
    tick(r, 2)
    ents = [e for d in s.snaps() for e in d["ents"] if e["id"] == b.id]
    assert ents[0]["kind"] == "mob" and ents[0]["proto"] == B and ents[0]["boss"] is True
    assert all("boss" not in e for e in ents[1:])
    trash = [e for d in s.snaps() for e in d["ents"] if e.get("kind") == "mob" and e["id"] != b.id]
    assert all("boss" not in e for e in trash)


def test_pull_event_phase_one_and_enrage_tick():
    r, s, p, w, fight = arena()
    tick(r, 3)
    assert fight.phase == 0 and not bosses_evs(s)
    pull(r, p, w)
    t = w.tick_no
    assert fight.phase == 1 and fight.enrage_tick == t + 180 * r.tick_rate
    assert bosses_evs(s) == [{"k": "boss", "id": fight.boss.id, "phase": 1, "enrage_tick": fight.enrage_tick}]
    assert fight.boss.abilities == ("lich_cone", "lich_circle") and not fight.adds
    tick(r, 5)
    assert len(bosses_evs(s)) == 1


def test_phase_transitions_at_hp_thresholds_adds_and_modifiers():
    r, s, p, w, fight = arena()
    b = fight.boss
    pull(r, p, w)
    base = fight.base_atk
    b.hp = round(b.hp_max * 0.61)
    tick(r)
    assert fight.phase == 1 and not fight.adds
    b.hp = round(b.hp_max * 0.60)
    tick(r)
    assert fight.phase == 2 and b.abilities == ("lich_beam", "lich_cone", "lich_circle")
    assert len(fight.adds) == 2 and all(a.proto == "crypt_skeleton" and a in w.mobs for a in fight.adds)
    assert {tuple(round(v) for v in (a.home)) for a in fight.adds} == {(-8, 78), (8, 78)}
    assert all(p.id in a.threat for a in fight.adds) and b.atk == base and b.speed_mult == 1.0
    tick(r, 4)
    assert len(fight.adds) == 2 and len(w.mobs) == 13 + 2
    b.hp = round(b.hp_max * 0.30)
    tick(r)
    assert fight.phase == 3 and b.speed_mult == 1.25 and b.cd_mult == 0.6 and b.atk == pytest.approx(base * 1.2)
    assert [e["phase"] for e in bosses_evs(s)] == [1, 2, 3] and len(fight.adds) == 2
    assert len({e["enrage_tick"] for e in bosses_evs(s)}) == 1


def test_one_big_hit_crossing_two_thresholds_enters_both_phases():
    r, s, p, w, fight = arena()
    b = fight.boss
    pull(r, p, w)
    b.hp = round(b.hp_max * 0.2)
    tick(r)
    assert fight.phase == 3 and len(fight.adds) == 2
    assert [e["phase"] for e in bosses_evs(s)] == [1, 3]


def test_boss_casts_its_phase_abilities_at_its_target_without_telegraphs():
    r, s, p, w, fight = arena()
    place(w, p, 0.0, 78.0)
    tick(r, 120)
    casts = [e for e in evs(s, "cast") if e["src"] == fight.boss.id and e["ab"] != "attack"]
    assert casts and {e["ab"] for e in casts} <= {"lich_cone", "lich_circle"}
    assert {e["ab"] for e in casts} == {"lich_cone", "lich_circle"} and all(e["dst"] == p.id for e in casts)
    assert all(e["windup_ms"] > 0 for e in casts) and not evs(s, "telegraph")


def test_enrage_triples_damage_after_the_timer():
    r, s, p, w, fight = arena()
    b = fight.boss
    pull(r, p, w)
    base = fight.base_atk
    fight.tick(fight.enrage_tick - 1)
    assert not fight.enraged and b.atk == base
    fight.tick(fight.enrage_tick)
    assert fight.enraged and b.atk == pytest.approx(base * 3)
    b.hp = round(b.hp_max * 0.25)
    fight.tick(fight.enrage_tick + 1)
    assert fight.phase == 3 and b.atk == pytest.approx(base * 3 * 1.2)


def test_boss_never_leashes_inside_the_arena():
    r, s, p, w, fight = arena()
    b = fight.boss
    pull(r, p, w)
    place(w, b, 0.0, 70.0)
    b.home = (0.0, 200.0)
    tick(r, 40)
    assert b.ai != "leash" and b.state != "dead" and b.threat


def test_wipe_resets_boss_hp_phase_adds_and_enrage():
    r, s, p, w, fight = arena()
    b = fight.boss
    pull(r, p, w)
    b.hp = round(b.hp_max * 0.5)
    tick(r)
    adds = list(fight.adds)
    assert fight.phase == 2 and adds
    place(w, b, 5.0, 75.0)
    w.combat._die(p)
    tick(r)
    assert fight.phase == 0 and not fight.enraged and fight.enrage_tick == 0
    assert b.hp == b.hp_max and (b.x, b.z) == (0.0, 82.0) and not b.threat and b.abilities is None and b.atk == fight.base_atk
    assert not fight.adds and all(a not in w.mobs and a.id not in w.entities for a in adds)
    assert bosses_evs(s)[-1] == {"k": "boss", "id": b.id, "phase": 0, "enrage_tick": 0}
    tick(r, 2)
    gone = {i for d in s.snaps() for i in d["gone"]}
    assert {a.id for a in adds} <= gone
    p.state, p.hp = "idle", p.hp_max
    pull(r, p, w)
    assert fight.phase == 1


def test_leaving_the_dungeon_resets_the_boss_at_once():
    r, s, p, w, fight = arena()
    pull(r, p, w)
    fight.boss.hp = round(fight.boss.hp_max * 0.4)
    tick(r)
    assert fight.phase == 2
    r.dungeon_leave(p)
    assert fight.phase == 0 and fight.boss.hp == fight.boss.hp_max and not fight.adds


def test_disconnect_resets_the_boss():
    r, s, p, w, fight = arena()
    pull(r, p, w)
    fight.boss.hp = 5
    r.leave(s)
    assert fight.phase == 0 and fight.boss.hp == fight.boss.hp_max


def test_boss_death_clears_the_dungeon_and_removes_adds():
    r, s, p, w, fight = arena()
    b = fight.boss
    pull(r, p, w)
    b.hp = round(b.hp_max * 0.5)
    tick(r)
    assert fight.adds and not w.cleared
    for m in w.mobs:
        if not m.boss and m not in fight.adds:
            w.combat._die(m)
    assert not w.cleared
    b.threat = {p.id: 1.0}
    w.combat._die(b)
    assert w.cleared
    tick(r, 2)
    assert evs(s, "dungeon") == [{"k": "dungeon", "id": D, "status": "cleared"}]
    assert fight.done and not fight.adds
    w.combat._respawns(w.tick_no + 10 ** 6)
    assert b.state == "dead"


def kill_boss(w, *players):
    b = w.boss_fight.boss
    b.threat = {p.id: 1.0 for p in players}
    w.combat._die(b)
    return b


def test_boss_loot_is_personal_with_guaranteed_gear_and_gold():
    r, s, p, w, fight = arena()
    p2, _ = w.enter(type(s)(), {"id": 2, "name": "c2", "class": "warrior", "level": LEVEL})
    w.item_rng = random.Random(5)
    kill_boss(w, p, p2)
    for pl in (p, p2):
        items = [e.item for e in pl.loot.values() if e.item is not None and e.item.base in DATA.items["bases"]
                 and DATA.items["bases"][e.item.base].get("kind") != "material"]
        gear = [i for i in items if i.base not in UNIQUES]
        assert len(gear) == 1 and gear[0].rarity in ("rare", "epic")
        assert any(e.item is None and e.gold >= DATA.loot["whisper_lich"]["gold"][0] for e in pl.loot.values())
    assert not set(p.loot) & set(p2.loot)


def test_unique_drop_is_bound_legendary_with_fixed_affixes(data_dir):  # noqa: F811
    edit(data_dir, "loot", lambda o: o[B]["unique"].__setitem__("chance", 1.0))
    gd = load_game_data(data_dir)
    r, s, p, w, fight = arena(Realm(gd))
    kill_boss(w, p)
    uq = [e for e in p.loot.values() if e.item is not None and e.item.base in UNIQUES]
    assert len(uq) == 1
    it = uq[0].item
    base = gd.items["bases"][it.base]
    assert it.bound and it.rarity == "legendary" and uq[0].rarity == "legendary"
    assert it.affixes == tuple((a["stat"], a["value"]) for a in base["affixes"])
    p.x, p.z = uq[0].x, uq[0].z
    ops = loot.pickup(w, p, uq[0].id)
    assert any(o[0] == "new" and o[1].bound for o in ops) and any(i is not None and i.bound for i in p.bag)
    shown = [v for v in inv.full_view(p)["bag"] if v is not None and v["base"] == it.base]
    assert len(shown) == 1 and shown[0]["bound"] is True and shown[0]["rarity"] == "legendary"


def test_unique_chance_is_a_real_roll():
    rng = random.Random(1)
    lw_ = Realm(DATA)
    r, s, p, w, fight = arena(lw_)
    w.item_rng = rng
    hits = 0
    for _ in range(200):
        p.loot.clear()
        kill_boss_fresh(w, p)
        hits += any(e.item is not None and e.item.base in UNIQUES for e in p.loot.values())
    assert 30 <= hits <= 90, hits


def kill_boss_fresh(w, p):
    b = w.boss_fight.boss
    b.state, b.hp = "idle", b.hp_max
    b.threat = {p.id: 1.0}
    w.combat._die(b)


def test_unique_items_cannot_be_sold_or_dropped_into_pools(lw):  # noqa: F811
    it = roll_item(DATA, UNIQUES[0], 12, "legendary", random.Random(1))
    assert it.bound
    s, p = city_player(lw, [{**it.to_row(), "uid": 1, "bag_idx": 0, "equip_slot": None}])
    with pytest.raises(inv.InvError) as e:
        loot.sell(lw, p, 1)
    assert e.value.code == "INVALID_INPUT" and p.bag[0] is not None and p.gold == 0
    from haelion_server.data import drop_pool
    assert not set(UNIQUES) & set(drop_pool(DATA.items, 20))
