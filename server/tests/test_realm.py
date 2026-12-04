import json
import random
import shutil
import sqlite3
import time
from pathlib import Path

import pytest

from conftest import DATA, WILD, poi
from haelion_server.combat.system import PLAYER_RESPAWN_S
from haelion_server.data import DataError, load_game_data
from haelion_server.db import Database
from haelion_server.db import repository as repo
from haelion_server.world.realm import Realm
from test_combat import place
from test_data import data_dir, edit  # noqa: F401 (data_dir is a fixture)
from test_persist import db, make_char  # noqa: F401 (db is a fixture)
from test_world import FakeSession, char

SAMPLE_SPAWN = tuple(DATA.regions["sample"]["spawn"])
MIGRATIONS = Path(__file__).resolve().parents[1] / "src" / "haelion_server" / "db" / "migrations"


def enter(realm, cid=1, **kw):
    s = FakeSession()
    p, st = realm.enter(s, {**char(cid), **kw})
    return s, p, st


def entered(realm, rid="haelion", cid=1, **kw):
    """A character saved in `rid` (in Greenvale, outside the city, unless `pos_x`/`pos_z` say otherwise)."""
    return enter(realm, cid, **{"entered": 1, "region": rid, "pos_x": WILD[0], "pos_z": WILD[1],
                                "yaw": 0.0, "hp": 100, "last_city": "haelion", **kw})


def tick(realm, n=1):
    for _ in range(n):
        realm.tick(realm.tick_no + 1)


def msgs(s, t):
    return [d for k, d in s.sent if k == t]


def test_regions_loaded_one_world_and_a_dev_sample():
    assert set(DATA.regions) == {"haelion", "crypt_of_whispers", "sunken_bastion", "ashen_sanctum", "arena_ring",
                                 "sample"}
    assert set(Realm(DATA).worlds) == {"haelion", "sample"}
    world = DATA.regions["haelion"]
    assert world["terrain"] == "haelion" and not world.get("dev") and DATA.regions["sample"]["dev"]
    assert world["bounds"] == {"min": (0, 0), "max": (1536, 1536)} and len(world["mob_spawns"]) == 21
    assert not any(r.get("exits") for r in DATA.regions.values() if not r.get("instance"))
    assert tuple(world["spawn"]) == poi("player_spawn") and tuple(world["respawn"]) == poi("respawn_haelion")


def test_regions_are_isolated():
    r = Realm(DATA)
    world, sample = r.worlds["haelion"], r.worlds["sample"]
    assert len(world.mobs) == 90 and len(sample.mobs) == 7
    sa, a, _ = enter(r, 1)
    sb, b, _ = entered(r, "sample", 2, pos_x=SAMPLE_SPAWN[0], pos_z=SAMPLE_SPAWN[1])
    place(sample, b, SAMPLE_SPAWN[0] + 5, SAMPLE_SPAWN[1] + 5)
    place(world, a, poi("player_spawn")[0] + 5, poi("player_spawn")[1] + 5)
    tick(r, 2)
    seen_a = {e["id"] for d in sa.snaps() for e in d["ents"]}
    seen_b = {e["id"] for d in sb.snaps() for e in d["ents"]}
    assert a.id in seen_a and b.id not in seen_a
    assert b.id in seen_b and a.id not in seen_b
    assert len({a.id, b.id, *(m.id for m in sample.mobs)}) == 2 + len(sample.mobs)
    assert {p.id for p in r.all_players()} == {a.id, b.id}


def test_new_character_enters_the_world_and_unknown_region_falls_back():
    r = Realm(DATA)
    assert enter(r, 1)[1].region == "haelion"
    s, p, st = enter(r, 2, entered=1, region="atlantis", pos_x=10.0, pos_z=10.0, yaw=0.0, hp=50)
    assert p.region == "haelion" and (p.x, p.z) == tuple(r.worlds["haelion"].region.spawn) and p.hp == 50
    s, p, st = entered(r, "haelion", 3)
    assert p.region == "haelion" and st["pos"] == list(WILD)


def test_dead_saved_character_wakes_at_the_respawn_spot():
    r = Realm(DATA)
    s, p, _ = entered(r, "haelion", hp=0)
    assert p.region == "haelion" and (p.x, p.z) == tuple(r.worlds["haelion"].region.respawn) and p.hp == p.hp_max


def test_relocation_gives_a_new_id_and_clean_state():
    r = Realm(DATA)
    s, p, _ = entered(r, "haelion")
    world, sample = r.worlds["haelion"], r.worlds["sample"]
    old_id = p.id
    tick(r)
    s.sent.clear()
    r._relocate(p, sample, *SAMPLE_SPAWN, 0.0)
    assert p.region == "sample" and p.id != old_id and p.session is s and s.player is p
    assert old_id not in world.entities and old_id not in world.players and old_id not in world.grid.candidates(*WILD, 1)
    assert sample.players == {p.id: p} and sample.entities[p.id] is p
    [rc] = msgs(s, "region_change")
    assert rc["region"] == "sample" and rc["you"] == p.id
    assert rc["self"]["pos"] == list(SAMPLE_SPAWN) and rc["self"]["name"] == p.name and "waypoints" in rc["self"]
    assert not msgs(s, "inventory") and not msgs(s, "world_enter")
    s.sent.clear()
    tick(r)
    full = [e for d in s.snaps() for e in d["ents"] if e["id"] == p.id]
    assert len(full) == 1 and full[0]["kind"] == "player" and list(full[0]["pos"]) == list(SAMPLE_SPAWN)
    assert all(e["id"] != old_id for d in s.snaps() for e in d["ents"] + [{"id": g} for g in d["gone"]])
    r._relocate(p, world, *WILD, 0.0)
    assert p.region == "haelion" and world.players == {p.id: p} and sample.players == {} and len(r.all_players()) == 1


def test_safe_zone_ignores_attacks_and_abilities_but_not_movement():
    r = Realm(DATA)
    s, p, _ = enter(r)
    city = r.worlds["haelion"]
    x0 = p.x
    for i, act in enumerate(("attack", "ab1", "ab2", "dodge")):
        city.queue_input(p, i + 1, (1.0, 0.0), 0.0, act, (x0 + 5.0, p.z))
        tick(r)
    fired = [e for d in msgs(s, "ev") for e in d["list"] if e["k"] in ("cast", "dmg") or (e["k"] == "cd" and e["ab"] != "dodge")]
    assert fired == []
    assert p.cd == {} and p.next_attack == 0 and p.combat_tick < 0
    assert p.x > x0


def test_defeat_respawns_at_the_world_respawn_spot():
    r = Realm(DATA)
    s, p, _ = entered(r, "haelion")
    world = r.worlds["haelion"]
    world.combat._die(p)
    tick(r, round(PLAYER_RESPAWN_S * r.tick_rate) - 2)
    assert p.state == "dead" and (p.x, p.z) == WILD
    s.sent.clear()
    tick(r, 4)
    assert p.region == "haelion" and p.state == "idle" and p.hp == p.hp_max and not msgs(s, "region_change")
    assert (p.x, p.z) == tuple(world.region.respawn)
    assert {"k": "respawn", "id": p.id, "pos": list(world.region.respawn)} in [e for d in msgs(s, "ev") for e in d["list"]]
    assert p.id not in world.combat.dead and p.id in world.players


async def test_persist_saves_region_and_legacy_start_is_migrated(tmp_path, db):  # noqa: F811
    from haelion_server.persist import Persistence

    r = Realm(DATA)
    c = await make_char(db, 1)
    s, p, _ = entered(r, "haelion", c["id"])
    place(r.worlds["haelion"], p, WILD[0] + 10, WILD[1])
    tick(r)
    await Persistence(db, r).save(r.all_players())
    saved = await db.run(repo.get_character, c["id"])
    assert saved["region"] == "haelion" and saved["last_city"] == "haelion"
    assert (saved["pos_x"], saved["pos_z"]) == (WILD[0] + 10, WILD[1])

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
    assert (row["region"], row["last_city"], row["waypoints"]) == ("haelion", "haelion", "[]")
    assert (row["pos_x"], row["pos_z"]) == poi("greenvale_gate")


async def test_world_migration_maps_positions_and_waypoints(tmp_path):
    path = tmp_path / "world.db"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE schema_version (version INTEGER PRIMARY KEY)")
    for f in sorted(MIGRATIONS.glob("*.sql")):
        if int(f.name[:3]) < 13:
            conn.executescript(f.read_text(encoding="utf-8"))
            conn.execute("INSERT INTO schema_version VALUES (?)", (int(f.name[:3]),))
    conn.execute("INSERT INTO accounts (username, pass_hash, created_at) VALUES ('a', 'x', 0)")
    rows = (("City", "haelion_city", 3.5, -4.0, '["haelion_plaza"]'),
            ("Vale", "greenvale", 10.0, 20.0, '["haelion_plaza", "greenvale_gate", "greenvale_ruins", "gone"]'),
            ("Wastes", "ember_wastes", -5.0, 7.0, '[]'),
            ("Crypt", "crypt_of_whispers", 1.0, 2.0, '[]'),
            ("Dev", "sample", 60.0, 60.0, '[]'))
    for name, region, x, z, wps in rows:
        conn.execute("INSERT INTO characters (account_id, name, class, created_at, region, pos_x, pos_z, last_city, "
                     "entered, waypoints) VALUES (1, ?, 'warrior', 0, ?, ?, ?, 'haelion_city', 1, ?)",
                     (name, region, x, z, wps))
    conn.commit()
    conn.close()
    db = Database(str(path))
    got = {r["name"]: r for r in [await db.run(repo.get_character, i) for i in range(1, 6)]}
    db.close()
    for name, spot in (("City", "player_spawn"), ("Vale", "greenvale_gate"), ("Wastes", "wastes_arrival")):
        assert (got[name]["region"], got[name]["pos_x"], got[name]["pos_z"]) == ("haelion", *poi(spot))
    assert (got["Crypt"]["region"], got["Crypt"]["pos_x"]) == ("crypt_of_whispers", 1.0)
    assert (got["Dev"]["region"], got["Dev"]["pos_x"]) == ("sample", 60.0)
    assert all(g["last_city"] == "haelion" for g in got.values())
    assert sorted(json.loads(got["Vale"]["waypoints"])) == ["greenvale_gate", "greenvale_ruins", "haelion_plaza"]
    assert json.loads(got["City"]["waypoints"]) == ["haelion_plaza"]


def test_region_data_validation(data_dir):  # noqa: F811
    def dup_waypoint(o):
        o["waypoints"].append(dict(o["waypoints"][0]))

    def unknown_zone_name(o):
        o["zone_names"]["nowhere"] = "Nowhere"

    def exit_in_world(o):
        o["exits"] = [{"id": "x", "pos": [700, 1100], "radius": 3}]

    def no_world(o):
        o["dev"] = True

    for fn, expect in ((dup_waypoint, "duplicate waypoints id"), (unknown_zone_name, "unknown area zones"),
                       (exit_in_world, "only an instance template has exits"), (no_world, "not dev-only")):
        shutil.copytree(data_dir, data_dir.parent / "x", dirs_exist_ok=True)
        edit(data_dir.parent / "x" / "regions", "haelion", fn)
        with pytest.raises(DataError, match=expect):
            load_game_data(data_dir.parent / "x")


def test_perf_fifty_bots_across_two_regions():
    r = Realm(DATA, rng=random.Random(1))
    rng = random.Random(2)
    bots = []
    for i in range(50):
        rid = ("haelion", "sample")[i % 2]
        cx, cz = poi("bandit_cutthroat_1") if rid == "haelion" else (60.0, 38.0)
        s, p, _ = entered(r, rid, i + 1, pos_x=cx, pos_z=cz)
        place(r.worlds[rid], p, cx + rng.uniform(-30, 30), cz + rng.uniform(-30, 30))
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
    assert per_tick_ms < 50 and {w for w in r.worlds if r.worlds[w].players} == {"haelion", "sample"}
