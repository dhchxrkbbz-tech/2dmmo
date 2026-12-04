import random
import time
from datetime import datetime, timezone

import pytest

from conftest import DATA, poi
from haelion_server.data import DataError, load_game_data
from haelion_server.db import repository as repo
from haelion_server.persist import Persistence
from haelion_server.world.raid import next_reset
from haelion_server.world.realm import Realm, TravelError
from haelion_server.world.region import Region
from haelion_server.world.social import SocialError
from test_combat import place
from test_data import data_dir, edit  # noqa: F401 (data_dir is a fixture)
from test_dungeon import evs
from test_group_dungeon import at_portal, code
from test_persist import db, make_char  # noqa: F401 (db is a fixture)
from test_realm import enter, msgs, tick

A = "ashen_sanctum"
DEF = DATA.dungeons[A]
BOSS = DEF["boss"]
SPEC = DATA.bosses[BOSS]
TPL = DATA.regions[A]
SPREAD, STACK, FIXATE = SPEC["phases"][2]["mechanics"]
T0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc).timestamp()  # a Tuesday


def make_raid(realm, n, first=1):
    out = [at_portal(realm, first + i, level=20, did=A) for i in range(n)]
    ps = [p for _, p in out]
    realm.parties.invite(ps[0], ps[1].name)
    realm.parties.accept(ps[1], realm.parties.of(ps[0]).id)
    realm.parties.convert_to_raid(ps[0])
    for q in ps[2:]:
        realm.parties.invite(ps[0], q.name)
        realm.parties.accept(q, realm.parties.of(ps[0]).id)
    return out


def spots(n):
    return [(-20.0 + 4.0 * i, 78.0) for i in range(n)]


def in_arena(realm, n, first=1):
    out = make_raid(realm, n, first)
    ps = [p for _, p in out]
    for p in ps:
        realm.dungeon_enter(p, A)
    w = realm.of(ps[0])
    for p, (x, z) in zip(ps, spots(n)):
        place(w, p, x, z)
        p.hp = p.hp_max = 10 ** 6
    return out, ps, w


def pull(realm, w, ps):
    fight = w.boss_fight
    fight.boss.threat = {p.id: 1.0 for p in ps}
    tick(realm, 2)
    fight.boss.stun_until = 10 ** 9
    return fight


def lost(ps, before):
    return {p.id: before[p.id] - p.hp for p in ps}


def hp_of(ps):
    return {p.id: p.hp for p in ps}


def aim(fight, *targets):
    fight.mech.rng.sample = lambda pop, k: list(targets)[:k]


def test_data_raid():
    assert DEF["max_players"] == 10 and DEF["min_players"] == 5 and DEF["raid"] and DEF["min_level"] == 20
    assert DATA.balance["raid"] == {"size": 10, "group_size": 5}
    assert DEF["entrance"]["region"] == "haelion" and tuple(DEF["entrance"]["pos"]) == poi("ashen_sanctum_entrance")
    assert any(o["id"] == "sanctum_portal" and tuple(o["pos"]) == tuple(DEF["entrance"]["pos"]) for o in DATA.terrains["haelion"].objects)
    mobs = [sp["mob"] for sp in TPL["mob_spawns"] for _ in range(sp["count"])]
    assert len(mobs) == 8 and all(m in DATA.mobs and DATA.mobs[m]["rank"] != "boss" for m in mobs)
    region = Region.from_data(TPL)
    assert not region.blocked(*TPL["spawn"], 0.4) and not region.blocked(*TPL["exits"][0]["pos"], 0.4)
    for sp in TPL["mob_spawns"]:
        assert not region.blocked(*sp["pos"], 0.5), sp
    x, z = TPL["spawn"]
    while z < 110:
        nx, nz = region.resolve(x, z + 0.2, 0.4)
        assert nz > z + 0.1, (x, z)
        x, z = nx, nz
    g = Region.from_data(DATA.regions["haelion"], DATA.terrains["haelion"])
    ent = DEF["entrance"]
    assert not g.blocked(*ent["arrive"], 0.4) and not g.blocked(ent["pos"][0], ent["pos"][1] + 2.0, 0.4)
    mob = DATA.mobs[BOSS]
    assert mob["rank"] == "boss" and mob["model"] == "boss_ashen_colossus" and mob["scale"] == 2.5 and mob["level"] == 20
    assert TPL["boss_spawn"]["boss"] == BOSS
    assert [ph["hp_pct"] for ph in SPEC["phases"]] == [100, 70, 35]
    kinds = {m["kind"] for ph in SPEC["phases"] for m in ph.get("mechanics", ())}
    assert kinds == {"spread", "stack", "fixate"}
    uniques = DATA.loot[mob["loot_table"]]["unique"]["bases"]
    assert 2 <= len(uniques) <= 3
    for u in uniques:
        b = DATA.items["bases"][u]
        assert b["unique"] and b["model"] == u and b["req_level"] >= 20 and len(b["affixes"]) >= 3


@pytest.mark.parametrize("name,fn,expect", [
    ("bosses", lambda o: o[BOSS]["phases"][0]["mechanics"][0].__setitem__("kind", "zap"), "'kind' must be one of"),
    ("bosses", lambda o: o[BOSS]["phases"][0]["mechanics"][0].pop("per_players"), "per_players"),
    ("bosses", lambda o: o[BOSS]["phases"][1]["mechanics"][1].__setitem__("mob", BOSS), "known normal mob"),
    ("bosses", lambda o: o[BOSS]["phases"][1]["mechanics"][0].__setitem__("radius", 0), "'radius' must be > 0"),
    ("dungeons", lambda o: o[A].__setitem__("min_players", 11), "'min_players' must be"),
    ("dungeons", lambda o: o[A].pop("boss"), "a raid needs a boss"),
    ("balance", lambda o: o["raid"].__setitem__("size", 3), "raid.size must exceed"),
])
def test_raid_validation(data_dir, name, fn, expect):  # noqa: F811
    edit(data_dir, name, fn)
    with pytest.raises(DataError, match=expect):
        load_game_data(data_dir)


def test_convert_and_limits(realm):
    out = [at_portal(realm, i, level=20, did=A) for i in range(1, 12)]
    ps = [p for _, p in out]
    with pytest.raises(SocialError) as e:
        realm.parties.convert_to_raid(ps[0])
    assert e.value.code == "NOT_IN_PARTY"
    realm.parties.invite(ps[0], ps[1].name)
    realm.parties.accept(ps[1], realm.parties.of(ps[0]).id)
    with pytest.raises(SocialError) as e:
        realm.parties.convert_to_raid(ps[1])
    assert e.value.code == "NOT_LEADER"
    realm.parties.invite(ps[0], ps[2].name)
    realm.parties.accept(ps[2], realm.parties.of(ps[0]).id)
    with pytest.raises(SocialError) as e:
        realm.parties.invite(ps[0], ps[3].name)
    assert e.value.code == "PARTY_FULL"
    realm.parties.convert_to_raid(ps[0])
    with pytest.raises(SocialError) as e:
        realm.parties.convert_to_raid(ps[0])
    assert e.value.code == "ALREADY_RAID"
    for q in ps[3:10]:
        realm.parties.invite(ps[0], q.name)
        realm.parties.accept(q, realm.parties.of(ps[0]).id)
    assert len(realm.parties.of(ps[0]).members) == 10
    with pytest.raises(SocialError) as e:
        realm.parties.invite(ps[0], ps[10].name)
    assert e.value.code == "PARTY_FULL"
    view = msgs(out[3][0], "party")[-1]
    assert view["raid"] is True and [m["group"] for m in view["members"]] == [1] * 5 + [2] * 5
    realm.parties.leave(ps[9])
    assert realm.parties.of(ps[0]).raid


def test_plain_party_view_has_no_raid_fields(realm):
    out = [at_portal(realm, i, level=20, did=A) for i in (1, 2)]
    realm.parties.invite(out[0][1], out[1][1].name)
    realm.parties.accept(out[1][1], realm.parties.of(out[0][1]).id)
    view = msgs(out[1][0], "party")[-1]
    assert "raid" not in view and all("group" not in m for m in view["members"])


def test_entry_needs_a_raid_with_enough_members(realm):
    _, solo = at_portal(realm, 1, level=20, did=A)
    assert code(realm, solo, A) == "NOT_IN_PARTY"
    pair = [at_portal(realm, i, level=20, did=A)[1] for i in (2, 3)]
    realm.parties.invite(pair[0], pair[1].name)
    realm.parties.accept(pair[1], realm.parties.of(pair[0]).id)
    assert code(realm, pair[0], A) == "NOT_IN_RAID"
    r = Realm(DATA)
    ps = [p for _, p in make_raid(r, 4)]
    assert code(r, ps[0], A) == "NOT_ENOUGH_PLAYERS"
    fifth = at_portal(r, 5, level=20, did=A)[1]
    r.parties.invite(ps[0], fifth.name)
    r.parties.accept(fifth, r.parties.of(ps[0]).id)
    for p in (*ps, fifth):
        r.dungeon_enter(p, A)
    assert len(r.of(ps[0]).players) == 5 and len(r.instances) == 1
    _, young = at_portal(r, 6, level=19, did=A)
    r.parties.invite(ps[0], young.name)
    r.parties.accept(young, r.parties.of(ps[0]).id)
    assert code(r, young, A) == "LEVEL_TOO_LOW"


def test_ten_members_share_one_instance_and_outsiders_are_kept_out(realm):
    out, ps, w = in_arena(realm, 10)
    assert len({p.instance for p in ps}) == 1 and len(w.players) == 10
    _, other = at_portal(realm, 11, level=20, did=A)
    assert code(realm, other, A) == "NOT_IN_PARTY"


def test_spread_hits_neighbours_but_not_the_far_or_the_marked(realm):
    out, ps, w = in_arena(realm, 6)
    fight = pull(realm, w, ps)
    a, b, c = ps[0], ps[1], ps[5]
    place(w, a, 0.0, 78.0)
    place(w, b, 3.0, 78.0)
    place(w, c, 20.0, 78.0)
    for q in ps[2:5]:
        place(w, q, -20.0, 78.0 + 4 * (ps.index(q) - 2))
    aim(fight, a)
    before = hp_of(ps)
    fight.mech._start(SPREAD, fight.mech._alive(), w.tick_no)
    tick(realm)
    mark = [e for e in evs(out[2][0], "mark")][-1]
    assert mark["kind"] == "spread" and mark["targets"] == [a.id] and mark["radius"] == SPREAD["radius"]
    assert mark["src"] == fight.boss.id and mark["resolve_tick"] > w.tick_no
    tick(realm, round(SPREAD["delay_s"] * 20) + 1)
    d = lost(ps, before)
    assert d[b.id] > 0 and d[a.id] == 0 and d[c.id] == 0 and all(d[q.id] == 0 for q in ps[2:5])


def test_spread_marks_scale_with_the_group_size(realm):
    out, ps, w = in_arena(realm, 10)
    fight = pull(realm, w, ps)
    fight.mech._start(SPREAD, fight.mech._alive(), w.tick_no)
    tick(realm)
    mark = [e for e in evs(out[0][0], "mark")][-1]
    assert len(mark["targets"]) == 3 and len(set(mark["targets"])) == 3


def test_stack_splits_the_damage_among_players_in_the_circle(realm):
    out, ps, w = in_arena(realm, 6)
    fight = pull(realm, w, ps)
    a, b, c, far = ps[0], ps[1], ps[2], ps[5]
    for q, x in zip((a, b, c), (0.0, 1.0, 2.0)):
        place(w, q, x, 78.0)
    place(w, ps[3], -20.0, 78.0)
    place(w, ps[4], -20.0, 82.0)
    place(w, far, 20.0, 78.0)
    aim(fight, a)
    before = hp_of(ps)
    fight.mech._start(STACK, fight.mech._alive(), w.tick_no)
    tick(realm)
    mark = [e for e in evs(out[0][0], "mark")][-1]
    assert mark["kind"] == "stack" and mark["targets"] == [a.id] and mark["radius"] == STACK["radius"]
    tick(realm, round(STACK["delay_s"] * 20) + 1)
    shared = lost(ps, before)
    assert min(shared[a.id], shared[b.id], shared[c.id]) > 0 and shared[far.id] == 0
    assert shared[ps[3].id] == shared[ps[4].id] == 0
    place(w, a, 0.0, 78.0)
    place(w, b, 12.0, 78.0)
    place(w, c, -12.0, 78.0)
    aim(fight, a)
    before = hp_of(ps)
    fight.mech._start(STACK, fight.mech._alive(), w.tick_no)
    tick(realm, round(STACK["delay_s"] * 20) + 1)
    alone = lost(ps, before)
    assert alone[a.id] > 2 * max(shared[a.id], shared[b.id], shared[c.id]) and alone[b.id] == alone[c.id] == 0


def adds_of(w, proto):
    return [m for m in w.mobs if m.proto == proto]


def test_fixate_add_pursues_its_target_and_explodes_on_contact(realm):
    out, ps, w = in_arena(realm, 6)
    fight = pull(realm, w, ps)
    tgt, near, far = ps[0], ps[1], ps[5]
    place(w, tgt, 0.0, 88.0)
    place(w, near, 2.0, 88.0)
    place(w, far, 20.0, 78.0)
    for q in ps[2:5]:
        place(w, q, -20.0, 78.0 + 4 * (ps.index(q) - 2))
    aim(fight, tgt)
    before = hp_of(ps)
    fight.mech._start(FIXATE, fight.mech._alive(), w.tick_no)
    [add] = adds_of(w, FIXATE["mob"])
    t0 = w.tick_no
    tick(realm)
    mark = [e for e in evs(out[2][0], "mark")][-1]
    assert mark["kind"] == "fixate" and mark["src"] == add.id and mark["targets"] == [tgt.id]
    assert mark["radius"] == FIXATE["radius"] and mark["resolve_tick"] == t0 + round(FIXATE["max_s"] * 20)
    d0 = ((add.x - tgt.x) ** 2 + (add.z - tgt.z) ** 2) ** 0.5
    tick(realm, 10)
    d1 = ((add.x - tgt.x) ** 2 + (add.z - tgt.z) ** 2) ** 0.5
    assert d1 < d0 - 1.0 and add.state == "move"
    tick(realm, 80)
    assert not adds_of(w, FIXATE["mob"])
    d = lost(ps, before)
    assert d[tgt.id] > 0 and d[near.id] > 0 and d[far.id] == 0


def test_fixate_follows_a_moving_target_and_a_killed_add_does_not_explode(realm):
    out, ps, w = in_arena(realm, 5)
    fight = pull(realm, w, ps)
    aim(fight, ps[0])
    fight.mech._start(FIXATE, fight.mech._alive(), w.tick_no)
    [add] = adds_of(w, FIXATE["mob"])
    before = hp_of(ps)
    w.combat._die(add)
    tick(realm, 5)
    assert not adds_of(w, FIXATE["mob"]) and not fight.mech.fixates
    assert all(v == 0 for v in lost(ps, before).values())


def test_fixate_switches_target_when_the_chased_player_dies(realm):
    out, ps, w = in_arena(realm, 5)
    fight = pull(realm, w, ps)
    aim(fight, ps[0])
    fight.mech._start(FIXATE, fight.mech._alive(), w.tick_no)
    ps[0].state = "dead"
    tick(realm, 2)
    [fx] = fight.mech.fixates
    assert fx["target"] != ps[0].id


def test_scheduled_mechanics_fire_in_their_phase(realm):
    out, ps, w = in_arena(realm, 6)
    fight = pull(realm, w, ps)
    tick(realm, round(SPEC["phases"][0]["mechanics"][0]["first_s"] * 20) + 2)
    marks = evs(out[0][0], "mark")
    assert [m["kind"] for m in marks] == ["spread"]
    fight.boss.hp = round(fight.boss.hp_max * 0.6)
    tick(realm, 2)
    assert fight.phase == 2 and fight.mech.next
    tick(realm, round(SPEC["phases"][1]["mechanics"][1]["first_s"] * 20) + 2)
    assert {"stack", "fixate"} <= {m["kind"] for m in evs(out[0][0], "mark")}


def test_wipe_clears_pending_marks_and_fixate_adds(realm):
    out, ps, w = in_arena(realm, 5)
    fight = pull(realm, w, ps)
    aim(fight, ps[0])
    fight.mech._start(FIXATE, fight.mech._alive(), w.tick_no)
    fight.mech._start(STACK, fight.mech._alive(), w.tick_no)
    for p in ps:
        p.state = "dead"
    tick(realm, 2)
    assert fight.phase == 0 and not fight.mech.pending and not fight.mech.fixates
    assert not adds_of(w, FIXATE["mob"])


@pytest.mark.parametrize("n", [5, 10])
def test_boss_scales_with_the_player_count(realm, n):
    out, ps, w = in_arena(realm, n)
    fight = pull(realm, w, ps)
    sc = SPEC["scaling"]
    assert fight.boss.hp_max == round(DATA.mobs[BOSS]["hp"] * (1 + sc["hp_per_extra_player"] * (n - 1)))
    assert fight.base_atk == pytest.approx(DATA.mobs[BOSS]["attack"] * (1 + sc["dmg_per_extra_player"] * (n - 1)))


def kill(w, ps):
    b = w.boss_fight.boss
    b.threat = {p.id: 1.0 for p in ps}
    w.combat._die(b)


def loot_of(p):
    return [e for e in p.loot.values() if e.item is not None or e.gold]


def test_next_reset_is_the_following_wednesday_midnight_utc():
    tue = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc).timestamp()
    wed0 = datetime(2026, 12, 2, tzinfo=timezone.utc).timestamp()
    assert next_reset(tue) == wed0
    assert next_reset(wed0 - 1) == wed0
    assert next_reset(wed0) == wed0 + 7 * 86400
    assert next_reset(wed0 + 10 * 3600) == wed0 + 7 * 86400
    thu = datetime(2026, 12, 3, 1, 0, tzinfo=timezone.utc).timestamp()
    assert next_reset(thu) == wed0 + 7 * 86400


def test_boss_kill_locks_out_and_a_locked_character_gets_no_boss_loot(realm):
    realm.utc = lambda: T0
    out = make_raid(realm, 5)
    ps = [p for _, p in out]
    ps[0].lockouts[A] = int(T0) + 1000  # killed it earlier this week
    for p in ps:
        realm.dungeon_enter(p, A)
    w = realm.of(ps[0])
    for p, (x, z) in zip(ps, spots(5)):
        place(w, p, x, z)
    w.item_rng = random.Random(5)
    kill(w, ps)
    tick(realm)
    until = next_reset(T0)
    assert not loot_of(ps[0]) and ps[0].lockouts[A] == int(T0) + 1000 and not evs(out[0][0], "lockout")
    for s, p in out[1:]:
        assert loot_of(p) and p.lockouts == {A: until} and p.lockout_dirty == {A}
        assert evs(s, "lockout") == [{"k": "lockout", "raid": A, "until": until}]
        assert any(e["status"] == "cleared" for e in evs(s, "dungeon"))
    assert any(e["status"] == "cleared" for e in evs(out[0][0], "dungeon"))


def test_locked_character_may_still_enter_and_the_lockout_expires_at_reset(realm):
    realm.utc = lambda: T0
    until = next_reset(T0)
    s, p, st = enter(realm, 1, lockouts=[{"raid": A, "until": until}, {"raid": "old", "until": int(T0) - 5}])
    assert st["lockouts"] == [{"raid": A, "until": until}]
    realm.utc = lambda: until + 1
    s2, p2, st2 = enter(realm, 2, lockouts=[{"raid": A, "until": until}])
    assert st2["lockouts"] == [] and p2.lockouts == {}
    r = Realm(DATA)
    r.utc = lambda: T0
    out = make_raid(r, 5)
    for _, q in out:
        q.lockouts[A] = until
        r.dungeon_enter(q, A)
    assert len(r.of(out[0][1]).players) == 5


def test_second_week_kill_after_reset_locks_until_the_next_one(realm):
    first = next_reset(T0)
    realm.utc = lambda: first + 60
    out = make_raid(realm, 5)
    ps = [p for _, p in out]
    for p in ps:
        p.lockouts[A] = first  # stale: ended at the reset
        realm.dungeon_enter(p, A)
    w = realm.of(ps[0])
    w.item_rng = random.Random(3)
    kill(w, ps)
    assert all(p.lockouts == {A: first + 7 * 86400} and loot_of(p) for p in ps)


async def test_lockout_persists(db):  # noqa: F811
    r = Realm(DATA)
    r.utc = lambda: T0
    c = await make_char(db, 1)
    p, _ = r.enter(type(at_portal(r, 99)[0])(), c)
    p.lockouts[A] = next_reset(T0)
    p.lockout_dirty.add(A)
    await Persistence(db, r).save([p])
    assert await db.run(repo.load_lockouts, c["id"]) == [{"raid": A, "until": next_reset(T0)}]
    assert not p.lockout_dirty
    p.lockouts[A] = next_reset(T0) + 7 * 86400
    p.lockout_dirty.add(A)
    await Persistence(db, r).save([p])
    assert await db.run(repo.load_lockouts, c["id"]) == [{"raid": A, "until": next_reset(T0) + 7 * 86400}]


def test_perf_two_raids_of_ten_bots(realm):
    rng = random.Random(4)
    r = Realm(DATA, rng=random.Random(1))
    bots = []
    for k in range(2):
        out, ps, w = in_arena(r, 10, first=1 + 10 * k)
        pull(r, w, ps)
        w.boss_fight.boss.stun_until = 0
        for p in ps:
            p.hp = p.hp_max = 1500
        bots += [(w, p) for p in ps]
    assert len(r.instances) == 2
    acts = (None, None, "attack", "ab1", "dodge")
    start = time.perf_counter()
    n = 300
    for t in range(n):
        for w, p in bots:
            if p.state != "dead":
                w.queue_input(p, t + 1, (rng.uniform(-1, 1), rng.uniform(-1, 1)), rng.uniform(-3, 3),
                              rng.choice(acts), (rng.uniform(-9, 9), rng.uniform(-9, 9)))
        r.tick(r.tick_no + 1)
    per_tick_ms = (time.perf_counter() - start) / n * 1000
    print(f"\nperf: 2 raids x 10 bots, bosses active: {per_tick_ms:.2f} ms/tick")
    assert per_tick_ms < 50
