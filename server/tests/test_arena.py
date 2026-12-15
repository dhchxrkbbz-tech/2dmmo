import math
import random

import pytest

from conftest import DATA, HAELION, FEATURES, WILD, move_to, poi
from haelion_server.combat.damage import roll_damage
from haelion_server.db import repository as repo
from haelion_server.persist import Persistence
from haelion_server.world.arena import elo_new
from haelion_server.world.realm import Realm, TravelError
from haelion_server.world.social import SocialError
from haelion_server.world.stats import arena_stats
from test_combat import HIT, place
from test_dungeon import evs
from test_persist import db, make_char  # noqa: F401 (db is a fixture)
from test_realm import enter, msgs, tick

CFG = DATA.balance["arena"]
PVP = DATA.balance["pvp"]
ENDED = CFG["return_s"] * 20


def new_realm(seed=7):
    realm = Realm(HAELION, rng=random.Random(seed))
    realm.now = [1000.0]
    realm.clock = lambda: realm.now[0]
    return realm


def code(fn, *a):
    with pytest.raises(SocialError) as e:
        fn(*a)
    return e.value.code


def players(realm, n, **kw):
    out = [enter(realm, i + 1, **kw) for i in range(n)]
    for _, p, _ in out:
        place(realm.of(p), p, 5.0 + p.char_id, 5.0)
    return out


def start(realm, ps, mode="1v1"):
    for p in ps:
        realm.arena.join(p, mode)
    tick(realm)
    for p in ps:
        realm.arena.accept(p, realm.arena.pending_of[p.char_id].id)
    return realm.arena.duels[-1]


def fight(realm, duel):
    tick(realm, CFG["countdown_s"] * 20 + 1)
    assert duel.phase == "fight"


def two(realm=None):
    realm = realm or new_realm()
    (sa, a, _), (sb, b, _) = players(realm, 2)
    return realm, sa, a, sb, b, start(realm, [a, b])


def test_data_arena_and_wastes():
    ring = DATA.regions["arena_ring"]
    assert ring["instance"] and not ring["mob_spawns"]
    assert len(ring["arena"]["team_starts"][0]) == len(ring["arena"]["team_starts"][1]) == 3
    zones = {(z["type"], z.get("id")) for z in FEATURES["zones"]}
    assert ("pvp", "ember_wastes") in zones and ("safe", "wastes_arrival") in zones
    assert "ember_wastes" in DATA.regions["haelion"]["zone_names"]


def test_elo_math():
    assert elo_new(1500, 1500, 1500, 1, 32) == 1516
    assert elo_new(1500, 1500, 1500, 0, 32) == 1484
    assert elo_new(1500, 1500, 1500, 0.5, 32) == 1500
    assert elo_new(1500, 1500, 1700, 1, 32) == 1500 + round(32 * (1 - 1 / (1 + 10 ** 0.5)))
    assert elo_new(1500, 1700, 1500, 1, 32) < elo_new(1500, 1500, 1500, 1, 32)


def test_queue_errors():
    realm = new_realm()
    (sa, a, st), (_, b, _) = players(realm, 2)
    assert st["arena"] == {"1v1": 1500, "3v3": 1500}
    assert code(realm.arena.join, a, "2v2") == "INVALID_INPUT" and code(realm.arena.join, a, None) == "INVALID_INPUT"
    realm.arena.join(a, "1v1")
    assert msgs(sa, "arena_queue")[-1] == {"mode": "1v1", "state": "queued", "rating": 1500}
    assert code(realm.arena.join, a, "1v1") == "ALREADY_QUEUED" and code(realm.arena.join, a, "3v3") == "ALREADY_QUEUED"
    realm.arena.leave_queue(a)
    assert msgs(sa, "arena_queue")[-1]["state"] == "left" and code(realm.arena.leave_queue, a) == "NOT_QUEUED"
    b.state = "dead"
    assert code(realm.arena.join, b, "1v1") == "INVALID_INPUT"
    b.state = "idle"
    b.instance = "x"
    assert code(realm.arena.join, b, "1v1") == "IN_INSTANCE"


def test_party_queue_rules():
    realm = new_realm()
    ps = [p for _, p, _ in players(realm, 4)]
    realm.parties.invite(ps[0], ps[1].name)
    realm.parties.accept(ps[1], realm.parties.of(ps[0]).id)
    assert code(realm.arena.join, ps[0], "3v3") == "PARTY_SIZE"
    realm.parties.invite(ps[0], ps[2].name)
    realm.parties.accept(ps[2], realm.parties.of(ps[0]).id)
    assert code(realm.arena.join, ps[1], "3v3") == "NOT_LEADER"
    realm.arena.join(ps[0], "3v3")
    assert [e.chars for e in realm.arena.waiting] == [[p.char_id for p in ps[:3]]] and realm.arena.waiting[0].party
    assert all(p.char_id in realm.arena.queued for p in ps[:3])
    assert code(realm.arena.join, ps[0], "3v3") == "ALREADY_QUEUED"
    realm.arena.leave_queue(ps[2])
    assert not realm.arena.waiting and not realm.arena.queued


def test_matchmaking_window_widens():
    realm = new_realm()
    (sa, a, _), (sb, b, _) = players(realm, 2)
    a.arena_rating["1v1"], b.arena_rating["1v1"] = 1500, 1750
    realm.arena.join(a, "1v1")
    realm.arena.join(b, "1v1")
    tick(realm)
    assert not realm.arena.pending
    realm.now[0] += 20  # window 100 + 300 * 20 / 60 = 200 > 150
    tick(realm)
    assert not realm.arena.pending
    realm.now[0] += 10  # 250
    tick(realm)
    m = realm.arena.pending_of[a.char_id]
    assert msgs(sa, "arena_found") == [{"match": m.id, "mode": "1v1", "accept_s": 20}] and msgs(sb, "arena_found")
    assert realm.arena._window(0) == 100 and realm.arena._window(60) == 400 and realm.arena._window(600) == 400


def test_far_ratings_never_match_inside_the_cap():
    realm = new_realm()
    (_, a, _), (_, b, _) = players(realm, 2)
    a.arena_rating["1v1"], b.arena_rating["1v1"] = 1000, 1500
    realm.arena.join(a, "1v1")
    realm.arena.join(b, "1v1")
    realm.now[0] += 600
    tick(realm)
    assert not realm.arena.pending


def test_decline_requeues_the_others():
    realm = new_realm()
    (sa, a, _), (sb, b, _) = players(realm, 2)
    realm.arena.join(a, "1v1")
    realm.arena.join(b, "1v1")
    tick(realm)
    mid = realm.arena.pending_of[a.char_id].id
    assert code(realm.arena.accept, a, mid + 1) == "INVALID_INPUT"
    realm.arena.decline(b, mid)
    assert msgs(sa, "arena_cancelled")[-1] == {"match": mid, "reason": "declined"}
    assert [e.chars for e in realm.arena.waiting] == [[a.char_id]] and a.char_id in realm.arena.queued
    assert b.char_id not in realm.arena.queued and msgs(sb, "arena_queue")[-1]["state"] == "left"
    assert msgs(sa, "arena_queue")[-1]["state"] == "queued"


def test_accept_timeout_requeues_acceptors_only():
    realm = new_realm()
    (sa, a, _), (sb, b, _) = players(realm, 2)
    realm.arena.join(a, "1v1")
    realm.arena.join(b, "1v1")
    tick(realm)
    realm.arena.accept(a, realm.arena.pending_of[a.char_id].id)
    realm.now[0] += 19
    tick(realm)
    assert realm.arena.pending
    realm.now[0] += 2
    tick(realm)
    assert not realm.arena.pending and [e.chars for e in realm.arena.waiting] == [[a.char_id]]
    assert msgs(sb, "arena_cancelled")[-1]["reason"] == "timeout" and b.char_id not in realm.arena.queued


def test_party_member_declining_splits_the_party():
    realm = new_realm()
    ps = [p for _, p, _ in players(realm, 6)]
    realm.parties.invite(ps[0], ps[1].name)
    realm.parties.accept(ps[1], realm.parties.of(ps[0]).id)
    realm.parties.invite(ps[0], ps[2].name)
    realm.parties.accept(ps[2], realm.parties.of(ps[0]).id)
    realm.arena.join(ps[0], "3v3")
    for p in ps[3:]:
        realm.arena.join(p, "3v3")
    tick(realm)
    m = realm.arena.pending_of[ps[0].char_id]
    realm.arena.decline(ps[2], m.id)
    left = sorted(e.chars[0] for e in realm.arena.waiting if not e.party)
    assert left == sorted(p.char_id for p in (ps[0], ps[1], *ps[3:]))
    assert ps[2].char_id not in realm.arena.queued


def test_match_start_normalizes_stats_and_places_teams():
    realm = new_realm()
    (sa, a, _), (sb, b, _) = players(realm, 2)
    real = (a.atk, a.defense, a.hp_max)
    duel = start(realm, [a, b])
    arena_attrs, st = arena_stats(DATA, "warrior")
    assert st["hp"] == a.hp == a.hp_max == b.hp_max and a.atk == st["attack"] == b.atk and a.defense == st["defense"]
    assert (a.atk, a.defense, a.hp_max) != real and a.duel_level == CFG["level"] and a.pvp and b.pvp
    assert a.instance == b.instance == duel.inst.id and a.region == "arena_ring" and a.id != b.id
    rc = msgs(sa, "region_change")[-1]
    assert rc["instance"] == duel.inst.id and rc["arena"] == {"mode": "1v1", "team": 0} and rc["self"]["derived"] == st
    assert msgs(sb, "region_change")[-1]["arena"]["team"] == 1
    starts = DATA.regions["arena_ring"]["arena"]["team_starts"]
    assert (a.x, a.z) == tuple(starts[0][0]) and (b.x, b.z) == tuple(starts[1][0])
    assert a.arena.origin[0] == "haelion" and a.char_id in duel.players
    tick(realm)
    assert {"k": "arena", "state": "countdown", "until_tick": duel.phase_end, "team": 0} in evs(sa, "arena")
    snap = [e for s in msgs(sa, "snap") for e in s["ents"] if e["id"] == b.id][0]
    assert snap["pvp"] is True and snap["team"] == 1
    with pytest.raises(TravelError):
        realm.dungeon_leave(a)
    assert code(realm.arena.join, a, "1v1") == "IN_INSTANCE"


def test_countdown_blocks_inputs_then_fight_starts():
    realm, sa, a, sb, b, duel = two()
    x0 = a.x
    for seq in range(1, 6):
        realm.of(a).queue_input(a, seq, (1.0, 0.0), 0.0)
        tick(realm)
    assert a.x == x0 and duel.phase == "countdown"
    assert not realm.of(a).combat._valid(a, b, False)
    tick(realm, CFG["countdown_s"] * 20)
    assert duel.phase == "fight" and any(e["state"] == "fight" for e in evs(sa, "arena"))
    realm.of(a).queue_input(a, 100, (1.0, 0.0), 0.0)
    tick(realm)
    assert a.x > x0


def test_pvp_damage_mult_and_heal_rules_in_the_fight():
    realm, sa, a, sb, b, duel = two()
    fight(realm, duel)
    w = duel.world
    assert w.combat._valid(a, b, False) and not w.combat._valid(a, b, True) and w.combat._valid(a, a, True)
    place(w, a, *PVP_AT)
    place(w, b, PVP_AT[0] + 1.0, PVP_AT[1])
    rng = random.Random(3)
    w.combat.rng = random.Random(3)
    exp, _ = roll_damage(a.atk, 1.0, b.defense, CFG["level"], a.crit, DATA.balance["damage"], rng)
    hp, b.dodge = b.hp, 0.0
    w.combat._apply(a, b, HIT)
    assert hp - b.hp == max(1, round(exp * PVP["damage_mult"]))


def test_teammates_are_friendly_in_3v3():
    realm = new_realm()
    ps = [p for _, p, _ in players(realm, 6)]
    duel = start(realm, ps, "3v3")
    fight(realm, duel)
    t0 = [duel.players[c] for c in duel.teams[0]]
    t1 = [duel.players[c] for c in duel.teams[1]]
    w = duel.world
    assert len({p.id for p in t0 + t1}) == 6 and {p.arena.team for p in t0} == {0}
    assert not w.combat._valid(t0[0], t0[1], False) and w.combat._valid(t0[0], t1[0], False)
    assert w.combat._valid(t0[0], t0[1], True) and not w.combat._valid(t0[0], t1[0], True)
    starts = DATA.regions["arena_ring"]["arena"]["team_starts"]
    assert [(p.x, p.z) for p in t0] == [tuple(s) for s in starts[0]]
    assert abs(duel.avg[0] - 1500) < 1e-9 and all(p.arena_rating["3v3"] == 1500 for p in ps)


def test_party_of_three_is_one_team():
    realm = new_realm()
    ps = [p for _, p, _ in players(realm, 6)]
    realm.parties.invite(ps[0], ps[1].name)
    realm.parties.accept(ps[1], realm.parties.of(ps[0]).id)
    realm.parties.invite(ps[0], ps[2].name)
    realm.parties.accept(ps[2], realm.parties.of(ps[0]).id)
    realm.arena.join(ps[0], "3v3")
    for p in ps[3:]:
        realm.arena.join(p, "3v3")
    tick(realm)
    for p in ps:
        realm.arena.accept(p, realm.arena.pending_of[p.char_id].id)
    duel = realm.arena.duels[0]
    assert sorted(duel.teams[0]) == sorted(p.char_id for p in ps[:3]) or sorted(duel.teams[1]) == sorted(
        p.char_id for p in ps[:3])


def test_win_updates_rating_and_returns_everyone():
    realm, sa, a, sb, b, duel = two()
    place(realm.of(a), a, 5.0, 5.0)
    origin = a.arena.origin
    fight(realm, duel)
    w = duel.world
    w.combat._apply(a, b, {"skill_pct": 1000.0, "effects": []})
    assert b.state == "dead"
    tick(realm)
    assert duel.phase == "ended"
    assert {"k": "arena", "state": "ended", "winner": 0, "rating": {"old": 1500, "new": 1516}} in evs(sa, "arena")
    assert {"k": "arena", "state": "ended", "winner": 0, "rating": {"old": 1500, "new": 1484}} in evs(sb, "arena")
    assert a.arena_rating["1v1"] == 1516 and b.arena_rating["1v1"] == 1484 and a.arena_rating["3v3"] == 1500
    assert not w.combat._valid(a, b, False)
    tick(realm, ENDED - 20)
    assert b.state == "dead" and b.region == "arena_ring"
    tick(realm, 30)
    assert a.arena is None and a.instance is None and a.region == origin[0] == "haelion"
    assert (a.x, a.z) == (origin[1], origin[2]) and a.hp == origin[4] and a.duel_level == 0 and not a.pvp
    assert b.state == "idle" and b.hp > 0 and b.region == "haelion" and b.atk != arena_stats(DATA, "warrior")[1]["attack"]
    assert not realm.instances and not realm.arena.duels
    assert msgs(sa, "region_change")[-1]["self"]["arena"] == {"1v1": 1516, "3v3": 1500}


def test_timeout_higher_hp_percent_wins():
    realm, sa, a, sb, b, duel = two()
    fight(realm, duel)
    b.hp = b.hp_max // 2
    tick(realm, CFG["round_s"] * 20)
    assert duel.phase == "ended" and a.arena_rating["1v1"] == 1516
    assert any(e["state"] == "ended" and e["winner"] == 0 for e in evs(sa, "arena"))


def test_timeout_equal_hp_is_a_draw():
    realm, sa, a, sb, b, duel = two()
    fight(realm, duel)
    tick(realm, CFG["round_s"] * 20)
    assert a.arena_rating["1v1"] == b.arena_rating["1v1"] == 1500
    assert any(e["state"] == "ended" and e["winner"] is None for e in evs(sa, "arena"))


def test_dead_do_not_respawn_in_the_arena():
    realm, sa, a, sb, b, duel = two()
    fight(realm, duel)
    duel.world.combat._apply(a, b, {"skill_pct": 1000.0, "effects": []})
    tick(realm, 90)
    assert b.state == "dead" and b.region == "arena_ring"


def test_disconnect_mid_match_is_a_loss():
    realm, sa, a, sb, b, duel = two()
    fight(realm, duel)
    origin = b.arena.origin
    realm.leave(sb)
    assert b.arena is None and b.arena_rating["1v1"] == 1484 and (b.region, b.x, b.z) == origin[:3]
    assert b.hp_max != arena_stats(DATA, "warrior")[1]["hp"] and b.hp == origin[4]
    tick(realm)
    assert duel.phase == "ended" and a.arena_rating["1v1"] == 1516
    assert any(e["state"] == "ended" and e["winner"] == 0 for e in evs(sa, "arena"))
    tick(realm, ENDED)
    assert not realm.instances and a.region == "haelion"


def test_disconnect_while_queued_or_pending():
    realm = new_realm()
    (sa, a, _), (sb, b, _) = players(realm, 2)
    realm.arena.join(a, "1v1")
    realm.leave(sa)
    assert not realm.arena.waiting and not realm.arena.queued
    realm.arena.join(b, "1v1")
    (sc, c, _) = enter(realm, 3)
    realm.arena.join(c, "1v1")
    tick(realm)
    assert realm.arena.pending
    realm.leave(sc)
    assert not realm.arena.pending and [e.chars for e in realm.arena.waiting] == [[b.char_id]]


def test_everyone_gone_closes_the_arena():
    realm, sa, a, sb, b, duel = two()
    realm.leave(sa)
    realm.leave(sb)
    tick(realm)
    assert not realm.instances and not realm.arena.duels


async def test_rating_and_pvp_kills_persist(db):
    realm = new_realm()
    chars = [await make_char(db, i) for i in (1, 2)]
    out = []
    for c in chars:
        s, p, _ = enter(realm, c["id"], **{k: v for k, v in c.items() if k not in ("id",)})
        out.append((s, p))
    (sa, a), (sb, b) = out
    duel = start(realm, [a, b])
    fight(realm, duel)
    realm.leave(sb)
    tick(realm)
    per = Persistence(db, realm)
    await per.save([a, b])
    rows = [await db.run(repo.get_character, c["id"]) for c in chars]
    assert (rows[0]["arena_1v1"], rows[1]["arena_1v1"], rows[0]["arena_3v3"]) == (1516, 1484, 1500)
    assert rows[0]["region"] == "haelion"
    realm2 = new_realm()
    _, p2, st = enter(realm2, chars[0]["id"], **{**rows[0]})
    assert st["arena"] == {"1v1": 1516, "3v3": 1500} and p2.pvp_kills == 0


# --- S-033: open PvP zone ---------------------------------------------------------------------------------------

PVP_AT = (1330.0, 300.0)  # inside the Ember Wastes pvp zone, clear of mobs and of the safe arrival circle
ARRIVAL = poi("wastes_arrival")


def wastes(n=2, level=20):
    realm = new_realm()
    out = []
    for i in range(n):
        s, p, _ = enter(realm, i + 1, level=level)
        p.level = level
        move_to(realm, p, "haelion", *PVP_AT)
        out.append((s, p))
    tick(realm)
    return realm, out


def test_pvp_zone_flag_events_and_entstate():
    realm = new_realm()
    s, p, _ = enter(realm, 1)
    q_s, q, _ = enter(realm, 2)
    move_to(realm, q, "haelion", *PVP_AT)
    move_to(realm, p, "haelion", PVP_AT[0] + 2.0, PVP_AT[1])
    assert not p.pvp
    tick(realm)
    assert p.pvp and q.pvp
    assert {"k": "pvp_zone", "on": True} in evs(s, "pvp_zone")
    ents = [e for sn in msgs(s, "snap") for e in sn["ents"] if e["id"] == q.id]
    assert ents[0]["pvp"] is True
    place(realm.of(p), p, *WILD)
    tick(realm)
    assert not p.pvp and {"k": "pvp_zone", "on": False} in evs(s, "pvp_zone")
    place(realm.of(p), p, *PVP_AT)
    tick(realm)
    assert p.pvp
    move_to(realm, p, "sample", *DATA.regions["sample"]["spawn"])
    rc = max(i for i, m in enumerate(s.sent) if m[0] == "region_change")  # world_time/weather follow it (W-005)
    assert not p.pvp and s.sent[rc - 1] == ("ev", {"tick": realm.tick_no, "list": [{"k": "pvp_zone", "on": False}]})
    assert {m[0] for m in s.sent[rc + 1:]} <= {"world_time", "weather"}


def test_wastes_arrival_is_safe_and_leaving_it_is_not():
    realm = new_realm()
    s, p, _ = enter(realm, 1, level=20)
    p.waypoints.add("wastes_arrival")
    realm.teleport(p, "wastes_arrival")
    tick(realm)
    assert (p.x, p.z) == ARRIVAL and not p.pvp
    zone = [e for e in evs(s, "zone")][-1]
    assert zone["id"] == "ember_wastes" and zone["kind"] == "safe"
    place(realm.of(p), p, ARRIVAL[0], ARRIVAL[1] - 60)
    tick(realm)
    assert p.pvp and [e for e in evs(s, "zone")][-1]["kind"] == "pvp"


def test_pvp_damage_rules_in_the_zone():
    realm, ((sa, a), (sb, b)) = wastes()
    w = realm.of(a)
    place(w, a, *PVP_AT)
    place(w, b, PVP_AT[0] + 1.5, PVP_AT[1])
    assert w.combat._valid(a, b, False) and w.combat._valid(b, a, False) and not w.combat._valid(a, a, False)
    realm.parties.invite(a, b.name)
    realm.parties.accept(b, realm.parties.of(a).id)
    assert not w.combat._valid(a, b, False) and w.combat._valid(a, b, True)
    hp = b.hp
    w.combat._apply(a, b, HIT)
    assert b.hp == hp


def test_zone_hit_with_own_gear_and_mult():
    realm, ((sa, a), (sb, b)) = wastes()
    w = realm.of(a)
    place(w, a, *PVP_AT)
    place(w, b, PVP_AT[0] + 1.5, PVP_AT[1])
    w.combat.rng = random.Random(9)
    exp, _ = roll_damage(a.atk, 1.0, b.defense, a.level, a.crit, DATA.balance["damage"], random.Random(9))
    hp, b.dodge = b.hp, 0.0
    w.combat._apply(a, b, HIT)
    assert hp - b.hp == max(1, round(exp * PVP["damage_mult"]))
    w.combat.rng = random.Random(1)
    place(w, a, *PVP_AT)
    place(w, b, PVP_AT[0] + 1.5, PVP_AT[1])
    b.hp = b.hp_max
    w.combat.select(a, b.id)
    a.yaw = math.pi / 2
    for _ in range(40):
        w.tick(w.tick_no + 1)
    assert b.hp < b.hp_max


def test_safe_zone_blocks_damage_both_ways():
    realm, ((sa, a), (sb, b)) = wastes()
    w = realm.of(a)
    place(w, a, *ARRIVAL)
    place(w, b, *PVP_AT)
    assert not w.combat._valid(a, b, False) and not w.combat._valid(b, a, False)
    hp = a.hp
    w.combat._apply(b, a, HIT)
    w.combat._apply(a, b, HIT)
    assert a.hp == hp and b.hp == b.hp_max
    place(w, a, PVP_AT[0] + 1.0, PVP_AT[1])
    assert w.combat._valid(b, a, False)


def test_no_pvp_outside_the_zone():
    realm = new_realm()
    (sa, a, _), (sb, b, _) = enter(realm, 1), enter(realm, 2)
    for p in (a, b):
        move_to(realm, p, "haelion", *WILD)
    place(realm.of(a), a, *WILD)
    place(realm.of(b), b, WILD[0] + 1.0, WILD[1])
    tick(realm)
    assert not realm.of(a).combat._valid(a, b, False)
    for p in (a, b):
        move_to(realm, p, "haelion", *poi("player_spawn"))
    tick(realm)
    assert not realm.of(a).combat._valid(a, b, False)


def kill(w, a, b):
    b.dodge = 0.0
    w.combat._apply(a, b, {"skill_pct": 1000.0, "effects": []})
    assert b.state == "dead"


def test_pvp_kill_rewards_and_d18_respawn():
    realm, ((sa, a), (sb, b)) = wastes()
    w = realm.of(a)
    place(w, a, *PVP_AT)
    place(w, b, PVP_AT[0] + 1.0, PVP_AT[1])
    gold = a.gold
    kill(w, a, b)
    assert a.pvp_kills == 1 and a.gold == gold + PVP["kill_gold"] and b.pvp_kills == 0
    tick(realm)
    assert {"k": "pvp_kill", "id": b.id, "gold": PVP["kill_gold"], "kills": 1} in evs(sa, "pvp_kill")
    assert not [e for e in realm.of(b).entities.values() if e.kind == "loot"] and not b.loot
    tick(realm, 110)
    assert (b.x, b.z) == tuple(w.region.respawn) and b.state != "dead" and b.hp == b.hp_max


def test_pvp_kill_same_victim_cooldown():
    realm, ((sa, a), (sb, b)) = wastes()
    w = realm.of(a)
    place(w, a, *PVP_AT)
    place(w, b, PVP_AT[0] + 1.0, PVP_AT[1])
    kill(w, a, b)
    assert a.pvp_kills == 1
    for _ in range(2):
        b.state, b.hp = "idle", b.hp_max
        kill(w, a, b)
    assert a.pvp_kills == 1 and a.gold == PVP["kill_gold"]
    realm.utc = lambda: 10 ** 9 + PVP["same_victim_cooldown_s"] + 1
    a.pvp_recent = {b.char_id: 10 ** 9}
    b.state, b.hp = "idle", b.hp_max
    kill(w, a, b)
    assert a.pvp_kills == 2


def test_pvp_kill_level_difference_gives_nothing():
    realm, ((sa, a), (sb, b)) = wastes()
    w = realm.of(a)
    b.level = a.level - PVP["max_level_diff"] - 1
    place(w, a, *PVP_AT)
    place(w, b, PVP_AT[0] + 1.0, PVP_AT[1])
    kill(w, a, b)
    assert a.pvp_kills == 0 and a.gold == 0
    b.state, b.hp = "idle", b.hp_max
    b.level = a.level - PVP["max_level_diff"]
    kill(w, a, b)
    assert a.pvp_kills == 1


def test_pvp_kill_quest_objective():
    realm, ((sa, a), (sb, b), *_) = wastes(2)
    q = DATA.quests["daily_ember_hunt"]
    assert q["objectives"][0] == {"type": "pvp_kill", "zone": "ember_wastes", "count": 3}
    w = realm.of(a)
    a.quests = {"daily_ember_hunt": {"status": "active", "progress": [0], "completed_at": 0}}
    place(w, a, *PVP_AT)
    place(w, b, PVP_AT[0] + 1.0, PVP_AT[1])
    for n in range(1, 4):
        b.state, b.hp = "idle", b.hp_max
        a.pvp_recent.clear()
        kill(w, a, b)
        assert a.quests["daily_ember_hunt"]["progress"] == [n]
    tick(realm)
    assert evs(sa, "quest")[-1] == {"k": "quest", "id": "daily_ember_hunt", "status": "ready", "progress": [3]}
    assert "daily_ember_hunt" in a.quest_dirty


def test_arena_kills_give_no_pvp_rewards():
    realm, sa, a, sb, b, duel = two()
    fight(realm, duel)
    duel.world.combat._apply(a, b, {"skill_pct": 1000.0, "effects": []})
    assert a.pvp_kills == 0 and a.gold == 0


def test_mobs_still_hurt_and_heal_rules_unchanged():
    realm, ((sa, a), (sb, b)) = wastes()
    w = realm.of(a)
    mob = w.mobs[0]
    assert w.combat._valid(a, mob, False) and w.combat._valid(mob, a, False) and not w.combat._valid(a, mob, True)
    assert math.isclose(PVP["damage_mult"], 0.6)
