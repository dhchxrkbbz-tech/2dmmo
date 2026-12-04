import pytest

from conftest import DATA, poi
from haelion_server.world.realm import Realm, TravelError
from haelion_server.world.region import Region
from test_combat import place
from test_dungeon import D as CRYPT
from test_dungeon import evs
from test_realm import enter, entered, msgs, tick

B = "sunken_bastion"
DEF = DATA.dungeons[B]
ENT = DEF["entrance"]
TPL = DATA.regions[B]
BOSS = DEF["boss"]
SPEC = DATA.bosses[BOSS]
EXPEL = DATA.balance["party"]["dungeon_expel_s"]


@pytest.fixture
def now(realm):
    t = [1000.0]
    realm.clock = lambda: t[0]
    return t


def at_portal(realm, cid, level=DEF["min_level"], did=B):
    ent = DATA.dungeons[did]["entrance"]
    return entered(realm, ent["region"], cid, level=level, name=f"c{cid}", pos_x=ent["pos"][0], pos_z=ent["pos"][1] + 2.0)[:2]


def party(realm, *ps):
    for q in ps[1:]:
        realm.parties.invite(ps[0], q.name)
        realm.parties.accept(q, realm.parties.of(ps[0]).id)


def code(realm, p, did=B):
    with pytest.raises(TravelError) as e:
        realm.dungeon_enter(p, did)
    return e.value.code


def trio(realm):
    out = [at_portal(realm, i) for i in (1, 2, 3)]
    party(realm, *(p for _, p in out))
    return out


def test_data_group_dungeon():
    assert DEF["max_players"] == 3 and DEF["min_level"] == 15 and TPL["instance"]
    mobs = [sp["mob"] for sp in TPL["mob_spawns"] for _ in range(sp["count"])]
    assert len(mobs) == 16 and sum(DATA.mobs[m]["rank"] == "elite" for m in mobs) == 2
    assert all(14 <= DATA.mobs[m]["level"] <= 20 for m in mobs)
    region = Region.from_data(TPL)
    assert not region.blocked(*TPL["spawn"], 0.4) and not region.blocked(*TPL["exits"][0]["pos"], 0.4)
    for sp in TPL["mob_spawns"]:
        assert not region.blocked(*sp["pos"], 0.5), sp
    g = Region.from_data(DATA.regions[ENT["region"]], DATA.terrains["haelion"])
    assert not g.blocked(*ENT["arrive"], 0.4) and not g.blocked(ENT["pos"][0], ENT["pos"][1] + 2.0, 0.4)
    assert tuple(ENT["pos"]) == poi("sunken_bastion_entrance") and ENT["region"] == "haelion"
    assert any(o["id"] == "bastion_portal" and tuple(o["pos"]) == tuple(ENT["pos"]) for o in DATA.terrains["haelion"].objects)
    assert {o["prop"] for o in TPL["obstacles"]} == {"bastion_wall", "bastion_pillar", "bastion_gate", "bastion_water"}
    mob = DATA.mobs[BOSS]
    assert mob["rank"] == "boss" and mob["model"] == "boss_drowned_warlord" and 15 <= mob["level"] <= 20
    assert [ph["hp_pct"] for ph in SPEC["phases"]] == [100, 65, 30] and SPEC["enrage_s"] > 0
    assert all(k in SPEC["scaling"] for k in ("hp_per_extra_player", "dmg_per_extra_player"))
    assert any("adds" in ph for ph in SPEC["phases"]) and SPEC["phases"][2]["cooldown_mult"] < 1
    uniques = DATA.loot[mob["loot_table"]]["unique"]["bases"]
    assert 2 <= len(uniques) <= 3
    for u in uniques:
        b = DATA.items["bases"][u]
        assert b["unique"] and b["model"] == u and b["req_level"] >= 15
    q = DATA.quests["side_sunken_bastion"]
    assert len(q["objectives"]) == 1 and q["objectives"][0]["type"] == "clear_dungeon" and q["objectives"][0]["dungeon"] == B and q["min_level"] >= DEF["min_level"]


def test_template_is_reachable_from_spawn_to_the_boss_arena():
    region = Region.from_data(TPL)
    x, z = TPL["spawn"]
    while z < 85:
        nx, nz = region.resolve(x, z + 0.2, 0.4)
        assert nz > z + 0.1, (x, z)
        x, z = nx, nz


def test_party_members_share_one_instance(realm):
    [(_, a), (_, b), (_, c)] = trio(realm)
    realm.dungeon_enter(a, B)
    realm.dungeon_enter(b, B)
    realm.dungeon_enter(c, B)
    assert a.instance == b.instance == c.instance and len(realm.instances) == 1
    assert len(realm.of(a).players) == 3
    s4, d = at_portal(realm, 4)
    other_s, e = at_portal(realm, 5)
    party(realm, d, e)
    realm.dungeon_enter(d, B)
    assert d.instance != a.instance and len(realm.instances) == 2


def test_non_members_and_partyless_are_blocked(realm):
    [(_, a), (_, b), _] = trio(realm)
    realm.dungeon_enter(a, B)
    _, solo = at_portal(realm, 4)
    assert code(realm, solo) == "NOT_IN_PARTY"
    _, x = at_portal(realm, 5)
    _, y = at_portal(realm, 6)
    party(realm, x, y)
    realm.dungeon_enter(x, B)
    assert x.instance != a.instance
    assert len(realm.of(a).players) == 1


def test_leaving_the_party_expels_after_the_grace(realm, now):
    [(sa, a), (sb, b), (sc, c)] = trio(realm)
    for p in (a, b, c):
        realm.dungeon_enter(p, B)
    realm.parties.leave(c)
    tick(realm)
    tick(realm)
    ev = [e for e in evs(sc, "dungeon") if e["status"] == "expelled"]
    assert ev == [{"k": "dungeon", "id": B, "status": "expelled", "in_s": EXPEL}]
    assert c.instance == a.instance
    now[0] += EXPEL - 1
    tick(realm)
    assert c.instance == a.instance
    now[0] += 2
    tick(realm)
    assert c.instance is None and c.region == "haelion" and (c.x, c.z) == tuple(ENT["arrive"])
    assert a.instance is not None and b.instance is not None
    assert [e for e in evs(sa, "dungeon") if e["status"] == "expelled"] == []


def test_boss_scales_with_player_count(realm):
    base = DATA.mobs[BOSS]
    sc = SPEC["scaling"]
    sizes = {}
    for n in (1, 2, 3):
        r = Realm(DATA)
        ps = [at_portal(r, i)[1] for i in range(1, 4)]
        party(r, *ps)
        for p in ps[:n]:
            r.dungeon_enter(p, B)
        w = r.of(ps[0])
        place(w, ps[0], 0.0, 67.0)
        fight = w.boss_fight
        fight.boss.threat[ps[0].id] = 1.0
        tick(r, 2)
        assert fight.phase >= 1
        sizes[n] = (fight.boss.hp_max, fight.boss.hp, fight.base_atk)
    assert sizes[1][0] == base["hp"] and sizes[1][1] == base["hp"]
    for n in (2, 3):
        assert sizes[n][0] == round(base["hp"] * (1 + sc["hp_per_extra_player"] * (n - 1)))
        assert sizes[n][2] == pytest.approx(base["attack"] * (1 + sc["dmg_per_extra_player"] * (n - 1)))
    assert sizes[1][0] < sizes[2][0] < sizes[3][0]


def test_wipe_resets_scaled_boss(realm):
    [(_, a), (_, b), _] = trio(realm)
    for p in (a, b):
        realm.dungeon_enter(p, B)
    w = realm.of(a)
    fight = w.boss_fight
    fight.boss.threat[a.id] = 1.0
    tick(realm, 2)
    assert fight.boss.hp_max > DATA.mobs[BOSS]["hp"]
    for p in (a, b):
        p.state = "dead"
    assert fight.check_wipe()
    assert fight.boss.hp_max == fight.boss.hp == DATA.mobs[BOSS]["hp"] and fight.base_atk == DATA.mobs[BOSS]["attack"]


def test_shared_credit_inside_the_instance(realm):
    [(sa, a), (sb, b), (sc, c)] = trio(realm)
    for p in (a, b, c):
        realm.dungeon_enter(p, B)
    w = realm.of(a)
    w.ai.tick = lambda t: None
    for p in (a, b, c):
        place(w, p, 0.0, 10.0)
        p.quests["side_sunken_bastion"] = {"status": "active", "progress": [0], "completed_at": 0}
    place(w, c, 0.0, 70.0)  # beyond the share range
    m = next(x for x in w.mobs if x.proto == "bandit_marauder")
    m.threat = {a.id: 1.0}
    w.combat._die(m)
    assert a.xp > 0 and a.xp == b.xp and c.xp == 0
    assert a.loot and b.loot and not c.loot
    boss = w.boss_fight.boss
    boss.threat = {a.id: 1.0}
    w.combat._die(boss)
    assert w.cleared
    assert [p.quests["side_sunken_bastion"]["progress"] for p in (a, b, c)] == [[1], [1], [1]]
    assert a.loot and b.loot  # personal boss drops, one roll each


def test_solo_crypt_unchanged(realm):
    s, p = at_portal(realm, 1, level=8, did=CRYPT)
    realm.dungeon_enter(p, CRYPT)
    assert p.instance is not None and realm.owned[p.char_id].party is None
    _, q = at_portal(realm, 2, level=8, did=CRYPT)
    party(realm, p, q)
    realm.dungeon_enter(q, CRYPT)
    assert q.instance != p.instance and len(realm.of(p).players) == 1
    realm.parties.leave(q)
    tick(realm, 3)
    assert p.instance is not None and not realm.expel


def test_rejoin_party_instance_on_login(realm):
    [(sa, a), (sb, b), _] = trio(realm)
    for p in (a, b):
        realm.dungeon_enter(p, B)
    iid = a.instance
    realm.leave(sa)
    s2, a2, _ = enter(realm, 1, name="c1", entered=1, region=B, pos_x=0.0, pos_z=4.0, yaw=0.0, hp=100,
                      last_city="haelion", level=15)
    assert a2.instance == iid and a2.region == B
    assert msgs(s2, "party")
