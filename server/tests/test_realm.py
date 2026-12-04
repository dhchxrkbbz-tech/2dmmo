import math
import random
import shutil
import sqlite3
import time
from pathlib import Path

import pytest

from conftest import DATA
from haelion_server.combat.system import PLAYER_RESPAWN_S
from haelion_server.data import DataError, load_game_data
from haelion_server.db import Database
from haelion_server.db import repository as repo
from haelion_server.world.realm import Realm
from test_combat import place
from test_data import data_dir, edit  # noqa: F401 (data_dir is a fixture)
from test_persist import db, make_char  # noqa: F401 (db is a fixture)
from test_world import FakeSession, char

GATE = DATA.regions["greenvale"]["exits"][0]
CITY_GATE = DATA.regions["haelion_city"]["exits"][0]
MIGRATIONS = Path(__file__).resolve().parents[1] / "src" / "haelion_server" / "db" / "migrations"


def enter(realm, cid=1, **kw):
    s = FakeSession()
    p, st = realm.enter(s, {**char(cid), **kw})
    return s, p, st


def entered(realm, rid, cid=1, **kw):
    return enter(realm, cid, **{"entered": 1, "region": rid, "pos_x": GATE["arrive"][0], "pos_z": GATE["arrive"][1],
                                "yaw": 0.0, "hp": 100, "last_city": "haelion_city", **kw})


def tick(realm, n=1):
    for _ in range(n):
        realm.tick(realm.tick_no + 1)


def msgs(s, t):
    return [d for k, d in s.sent if k == t]


def test_regions_loaded_with_safe_city_and_greenvale():
    assert set(DATA.regions) == {"haelion_city", "greenvale", "ember_wastes", "crypt_of_whispers", "sunken_bastion",
                                 "ashen_sanctum", "arena_ring", "sample", "haelion"}
    assert set(Realm(DATA).worlds) == {"haelion_city", "greenvale", "ember_wastes", "sample", "haelion"}
    city, gv = DATA.regions["haelion_city"], DATA.regions["greenvale"]
    assert city["safe"] and city["city"] and not city["mob_spawns"]
    assert city["bounds"] == {"min": (-40, -40), "max": (40, 40)} and gv["bounds"]["max"] == (100, 100)
    assert not gv.get("safe") and len(gv["mob_spawns"]) == 13


def test_regions_are_isolated():
    r = Realm(DATA)
    city, gv = r.worlds["haelion_city"], r.worlds["greenvale"]
    assert not any(e.kind == "mob" for e in city.entities.values()) and city.mobs == []
    assert len(gv.mobs) == 45
    sa, a, _ = enter(r, 1, region="haelion_city")
    sb, b, _ = entered(r, "greenvale", 2)
    place(gv, b, 5.0, 5.0)
    place(city, a, 5.0, 5.0)
    tick(r, 2)
    seen_a = {e["id"] for d in sa.snaps() for e in d["ents"]}
    seen_b = {e["id"] for d in sb.snaps() for e in d["ents"]}
    assert a.id in seen_a and b.id not in seen_a
    assert b.id in seen_b and a.id not in seen_b
    assert len({a.id, b.id, *(m.id for m in gv.mobs)}) == 2 + len(gv.mobs)
    assert {p.id for p in r.all_players()} == {a.id, b.id}


def test_new_character_enters_capital_and_unknown_region_falls_back():
    r = Realm(DATA)
    assert enter(r, 1)[1].region == "haelion_city"
    s, p, st = enter(r, 2, entered=1, region="atlantis", pos_x=10.0, pos_z=10.0, yaw=0.0, hp=50)
    assert p.region == "haelion_city" and (p.x, p.z) == tuple(r.worlds["haelion_city"].region.spawn) and p.hp == 50
    s, p, st = entered(r, "greenvale", 3)
    assert p.region == "greenvale" and st["pos"] == list(GATE["arrive"])


def test_dead_saved_character_wakes_in_last_city():
    r = Realm(DATA)
    s, p, _ = entered(r, "greenvale", hp=0)
    city = r.worlds["haelion_city"]
    assert p.region == "haelion_city" and (p.x, p.z) == tuple(city.region.respawn) and p.hp == p.hp_max


def test_exit_zone_transfers_player_with_new_id_and_clean_state():
    r = Realm(DATA)
    s, p, _ = entered(r, "greenvale")
    gv, city = r.worlds["greenvale"], r.worlds["haelion_city"]
    old_id = p.id
    tick(r)
    place(gv, p, *GATE["pos"])
    s.sent.clear()
    tick(r)
    assert p.region == "haelion_city" and p.id != old_id and p.session is s and s.player is p
    assert old_id not in gv.entities and old_id not in gv.players and old_id not in gv.grid.candidates(*GATE["pos"], 1)
    assert city.players == {p.id: p} and city.entities[p.id] is p
    ex = CITY_GATE
    assert (p.x, p.z) == tuple(ex["arrive"]) and p.yaw == pytest.approx(math.atan2(0, 1))
    [rc] = msgs(s, "region_change")
    assert rc["region"] == "haelion_city" and rc["you"] == p.id
    assert rc["self"]["pos"] == list(ex["arrive"]) and rc["self"]["name"] == p.name and "waypoints" in rc["self"]
    assert not msgs(s, "inventory") and not msgs(s, "world_enter")
    s.sent.clear()
    tick(r)
    full = [e for d in s.snaps() for e in d["ents"] if e["id"] == p.id]
    assert len(full) == 1 and full[0]["kind"] == "player" and list(full[0]["pos"]) == list(ex["arrive"])
    assert all(e["id"] != old_id for d in s.snaps() for e in d["ents"] + [{"id": g} for g in d["gone"]])
    tick(r, 3)
    assert p.region == "haelion_city"


def test_round_trip_through_both_gates_faces_away_from_exit():
    r = Realm(DATA)
    s, p, _ = enter(r)
    city, gv = r.worlds["haelion_city"], r.worlds["greenvale"]
    place(city, p, *CITY_GATE["pos"])
    tick(r)
    assert p.region == "greenvale" and (p.x, p.z) == tuple(GATE["arrive"])
    assert p.yaw == pytest.approx(math.pi)
    assert msgs(s, "region_change")[-1]["region"] == "greenvale"
    place(gv, p, *GATE["pos"])
    tick(r)
    assert p.region == "haelion_city" and r.worlds["haelion_city"].players == {p.id: p}
    assert gv.players == {} and len(r.all_players()) == 1
    tick(r, 5)
    assert p.region == "haelion_city"


def test_safe_region_ignores_attacks_and_abilities_but_not_movement():
    r = Realm(DATA)
    s, p, _ = enter(r)
    city = r.worlds["haelion_city"]
    place(city, p, 0.0, 0.0)
    for i, act in enumerate(("attack", "ab1", "ab2", "dodge")):
        city.queue_input(p, i + 1, (1.0, 0.0), 0.0, act, (5.0, 0.0))
        tick(r)
    fired = [e for d in msgs(s, "ev") for e in d["list"] if e["k"] in ("cast", "dmg") or (e["k"] == "cd" and e["ab"] != "dodge")]
    assert fired == []
    assert p.cd == {} and p.next_attack == 0 and p.combat_tick < 0
    assert p.x > 0.0


def test_defeat_outside_city_respawns_in_last_city_region():
    r = Realm(DATA)
    s, p, _ = entered(r, "greenvale")
    gv, city = r.worlds["greenvale"], r.worlds["haelion_city"]
    place(gv, p, 30.0, 30.0)
    gv.combat._die(p)
    tick(r, round(PLAYER_RESPAWN_S * r.tick_rate) - 2)
    assert p.region == "greenvale" and p.state == "dead"
    s.sent.clear()
    tick(r, 4)
    assert p.region == "haelion_city" and p.state == "idle" and p.hp == p.hp_max
    assert (p.x, p.z) == tuple(city.region.respawn)
    [rc] = msgs(s, "region_change")
    assert rc["you"] == p.id and rc["self"]["hp"] == p.hp_max
    assert {"k": "respawn", "id": p.id, "pos": list(city.region.respawn)} in [e for d in msgs(s, "ev") for e in d["list"]]
    assert p.id not in gv.entities and p.id not in gv.combat.dead and p.id in city.players


def test_defeat_in_last_city_region_respawns_locally():
    r = Realm(DATA)
    s, p, _ = enter(r)
    city = r.worlds["haelion_city"]
    city.combat._die(p)
    tick(r, round(PLAYER_RESPAWN_S * r.tick_rate) + 1)
    assert p.region == "haelion_city" and p.state == "idle" and not msgs(s, "region_change")


async def test_persist_saves_region_and_legacy_start_is_migrated(tmp_path, db):  # noqa: F811
    from haelion_server.persist import Persistence

    r = Realm(DATA)
    c = await make_char(db, 1)
    s, p, _ = entered(r, "greenvale", c["id"])
    place(r.worlds["greenvale"], p, *GATE["pos"])
    tick(r)
    await Persistence(db, r).save(r.all_players())
    saved = await db.run(repo.get_character, c["id"])
    assert saved["region"] == "haelion_city" and saved["last_city"] == "haelion_city"

    legacy = tmp_path / "legacy.db"
    conn = sqlite3.connect(legacy)
    conn.execute("CREATE TABLE schema_version (version INTEGER PRIMARY KEY)")
    for f in sorted(MIGRATIONS.glob("00[1-5]_*.sql")):
        conn.executescript(f.read_text(encoding="utf-8"))
        conn.execute("INSERT INTO schema_version VALUES (?)", (int(f.name[:3]),))
    conn.execute("INSERT INTO accounts (username, pass_hash, created_at) VALUES ('a', 'x', 0)")
    conn.execute("INSERT INTO characters (account_id, name, class, created_at, region, last_city, entered) "
                 "VALUES (1, 'Old', 'warrior', 0, 'start', 'start', 1)")
    conn.commit()
    conn.close()
    old = Database(str(legacy))
    row = await old.run(repo.get_character, 1)
    old.close()
    assert (row["region"], row["last_city"], row["waypoints"]) == ("greenvale", "haelion_city", "[]")


def test_region_data_validation(data_dir):  # noqa: F811
    def bad_exit(o):
        o["exits"][0]["to_exit"] = "nowhere"

    def bad_arrive(o):
        o["exits"][0]["arrive"] = o["exits"][0]["pos"]

    def safe_with_mobs(o):
        o["safe"] = True

    def dup_waypoint(o):
        o["waypoints"].append(dict(o["waypoints"][0]))

    for fn, expect in ((bad_exit, "leads to unknown"), (bad_arrive, "outside the exit's own radius"),
                       (safe_with_mobs, "safe region cannot have mob_spawns"), (dup_waypoint, "duplicate waypoints id")):
        shutil.copytree(data_dir, data_dir.parent / "x", dirs_exist_ok=True)
        edit(data_dir.parent / "x" / "regions", "greenvale", fn)
        with pytest.raises(DataError, match=expect):
            load_game_data(data_dir.parent / "x")


def test_region_points_are_not_blocked():
    for reg in Realm(DATA).worlds.values():
        pts = [reg.region.spawn, reg.region.respawn] + [(w.x, w.z) for w in reg.region.waypoints]
        pts += [e.arrive for e in reg.region.exits] + [(e.x, e.z) for e in reg.region.exits]
        assert not any(reg.region.blocked(x, z, 0.4) for x, z in pts), reg.region.id


def test_perf_fifty_bots_across_two_regions():
    r = Realm(DATA, rng=random.Random(1))
    rng = random.Random(2)
    bots = []
    for i in range(50):
        rid = ("greenvale", "haelion_city")[i % 2]
        s, p, _ = entered(r, rid, i + 1)
        place(r.worlds[rid], p, rng.uniform(-30, 30), rng.uniform(-30, 30))
        bots.append(p)
    acts = (None, None, "attack", "ab1")
    start = time.perf_counter()
    n = 200
    for t in range(n):
        for p in bots:
            if p.state != "dead":
                r.of(p).queue_input(p, t + 1, (rng.uniform(-1, 1), rng.uniform(-1, 1)), rng.uniform(-3, 3),
                                    rng.choice(acts), (rng.uniform(-9, 9), rng.uniform(-9, 9)))
        r.tick(r.tick_no + 1)
    per_tick_ms = (time.perf_counter() - start) / n * 1000
    print(f"\nperf: 50 bots over 2 regions: {per_tick_ms:.2f} ms/tick")
    assert per_tick_ms < 50 and {w for w in r.worlds if r.worlds[w].players} == {"greenvale", "haelion_city"}
