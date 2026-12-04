import json

import pytest
from websockets.asyncio.client import connect

from conftest import DATA, WILD, join, move_to, recv_until
from haelion_server.world import social
from test_combat import HIT, mob, place
from test_world import FakeSession, char

BONES = "main_bones_in_the_grass"
CFG = DATA.balance["party"]


def enter(realm, cid, name=None):
    s = FakeSession()
    p, _ = realm.enter(s, {**char(cid), "name": name or f"c{cid}"})
    return s, p


def msgs(s, t):
    return [d for tt, d in s.sent if tt == t]


def code(fn, *a):
    with pytest.raises(social.SocialError) as e:
        fn(*a)
    return e.value.code


@pytest.fixture
def now(realm):
    t = [1000.0]
    realm.clock = lambda: t[0]
    return t


def party_of(realm, *ps, cid=None):
    """Leader ps[0] invites the rest."""
    for q in ps[1:]:
        realm.parties.invite(ps[0], q.name)
        realm.parties.accept(q, realm.parties.of(ps[0]).id)
    return realm.parties.of(ps[0])


def test_invite_accept_flow_and_errors(realm, now):
    sa, a = enter(realm, 1, "Alice")
    sb, b = enter(realm, 2, "Bob")
    sc, c = enter(realm, 3, "Cara")
    sd, d = enter(realm, 4, "Dan")
    P = realm.parties
    assert code(P.invite, a, "ghost") == "PLAYER_OFFLINE"
    assert code(P.invite, a, "alice") == "INVALID_INPUT"
    P.invite(a, "bob")
    pid = msgs(sb, "party_invite")[0]["party"]
    assert msgs(sb, "party_invite") == [{"party": pid, "from": "Alice"}]
    assert msgs(sa, "party")[-1]["members"][0]["char_id"] == 1
    P.accept(b, pid)
    for s in (sa, sb):
        d_ = msgs(s, "party")[-1]
        assert d_["id"] == pid and d_["leader"] == 1 and [m["name"] for m in d_["members"]] == ["Alice", "Bob"]
        assert {"char_id", "name", "class", "level", "online", "hp", "hp_max", "region", "pos"} <= set(d_["members"][0])
    assert code(P.invite, b, "cara") == "NOT_LEADER"
    P.invite(a, "cara")
    assert code(P.invite, a, "bob") == "ALREADY_IN_PARTY"
    P.accept(c, pid)
    assert code(P.invite, a, "dan") == "PARTY_FULL"
    assert code(P.accept, d, pid) == "INVITE_EXPIRED"
    assert code(P.accept, d, "x") == "INVALID_INPUT"
    assert len(P.of(a).members) == 3 == CFG["size"]


def test_accept_when_party_filled_meanwhile(realm, now):
    _, a = enter(realm, 1, "Alice")
    _, b = enter(realm, 2, "Bob")
    _, c = enter(realm, 3, "Cara")
    _, d = enter(realm, 4, "Dan")
    P = realm.parties
    for q in (b, c, d):
        P.invite(a, q.name)
    pid = P.of(a).id
    P.accept(b, pid)
    P.accept(c, pid)
    assert code(P.accept, d, pid) == "PARTY_FULL"


def test_invite_expires_and_empty_party_is_removed(realm, now):
    sa, a = enter(realm, 1, "Alice")
    sb, b = enter(realm, 2, "Bob")
    realm.parties.invite(a, "bob")
    pid = realm.parties.of(a).id
    now[0] += 61
    assert code(realm.parties.accept, b, pid) == "INVITE_EXPIRED"
    assert realm.parties.of(a) is None and msgs(sa, "party")[-1] == {"id": None}


def test_decline(realm, now):
    sa, a = enter(realm, 1, "Alice")
    sb, b = enter(realm, 2, "Bob")
    realm.parties.invite(a, "bob")
    pid = realm.parties.of(a).id
    realm.parties.decline(b, pid)
    assert msgs(sa, "chat")[-1]["text"] == "Bob declined the party invitation"
    assert realm.parties.of(a) is None
    assert code(realm.parties.decline, b, pid) == "INVITE_EXPIRED"


def test_expired_invite_by_tick(realm, now):
    sa, a = enter(realm, 1, "Alice")
    enter(realm, 2, "Bob")
    realm.parties.invite(a, "bob")
    now[0] += 61
    realm.tick(1)
    assert realm.parties.of(a) is None and not realm.parties.invites


def test_kick_promote_leave(realm, now):
    sa, a = enter(realm, 1, "Alice")
    sb, b = enter(realm, 2, "Bob")
    sc, c = enter(realm, 3, "Cara")
    P = realm.parties
    party = party_of(realm, a, b, c)
    assert code(P.kick, b, 3) == "NOT_LEADER"
    assert code(P.promote, b, 1) == "NOT_LEADER"
    assert code(P.kick, a, 99) == "INVALID_INPUT"
    assert code(P.kick, a, 1) == "INVALID_INPUT"
    P.promote(a, 2)
    assert msgs(sc, "party")[-1]["leader"] == 2
    P.kick(b, 3)
    assert msgs(sc, "party")[-1] == {"id": None} and P.of(c) is None
    assert [m.char_id for m in party.members] == [1, 2]
    P.invite(b, "cara")
    P.accept(c, party.id)
    P.leave(b)
    assert [m.char_id for m in party.members] == [1, 3] and party.leader == 1
    P.leave(a)
    assert P.of(c) is None and msgs(sc, "party")[-1] == {"id": None} and not P.by_id
    assert code(P.leave, a) == "NOT_IN_PARTY"


def test_leader_leaves_promotes_next(realm, now):
    _, a = enter(realm, 1, "Alice")
    _, b = enter(realm, 2, "Bob")
    sc, c = enter(realm, 3, "Cara")
    party = party_of(realm, a, b, c)
    realm.parties.leave(a)
    assert party.leader == 2 and msgs(sc, "party")[-1]["leader"] == 2


def test_offline_grace_and_rejoin(realm, now):
    sa, a = enter(realm, 1, "Alice")
    sb, b = enter(realm, 2, "Bob")
    sc, c = enter(realm, 3, "Cara")
    P = realm.parties
    party = party_of(realm, a, b, c)
    realm.leave(sb)
    assert [m["online"] for m in msgs(sa, "party")[-1]["members"]] == [True, False, True]
    now[0] += CFG["offline_grace_s"] - 1
    realm.tick(1)
    assert P.of(b) is party
    sb2 = FakeSession()
    realm.enter(sb2, {**char(2), "name": "Bob"})
    assert msgs(sb2, "party")[-1]["members"][1]["online"] is True
    realm.leave(sc)
    now[0] += CFG["offline_grace_s"]
    realm.tick(2)
    assert [m.char_id for m in party.members] == [1, 2]
    assert msgs(sa, "party")[-1]["members"][0]["online"] is True


def test_offline_leader_timeout_promotes_and_disbands(realm, now):
    sa, a = enter(realm, 1, "Alice")
    sb, b = enter(realm, 2, "Bob")
    sc, c = enter(realm, 3, "Cara")
    party = party_of(realm, a, b, c)
    realm.leave(sa)
    now[0] += CFG["offline_grace_s"]
    realm.tick(1)
    assert party.leader in (2, 3) and [m.char_id for m in party.members] == [2, 3]
    realm.leave(sb)
    now[0] += CFG["offline_grace_s"]
    realm.tick(2)
    assert realm.parties.of(c) is None and msgs(sc, "party")[-1] == {"id": None}


def test_party_chat(realm, now):
    sa, a = enter(realm, 1, "Alice")
    sb, b = enter(realm, 2, "Bob")
    sc, c = enter(realm, 3, "Cara")
    party_of(realm, a, b)
    move_to(realm, b, "haelion", 500.0, 0.0)
    social.chat(realm, a, "party", "hello team")
    assert msgs(sb, "chat")[-1]["ch"] == "party" and msgs(sa, "chat")[-1]["text"] == "hello team"
    assert all(m["ch"] != "party" for m in msgs(sc, "chat"))
    with pytest.raises(social.SocialError):
        social.chat(realm, c, "party", "hi")


def test_two_hz_updates_and_pos_only_in_same_region(realm, now):
    sa, a = enter(realm, 1, "Alice")
    sb, b = enter(realm, 2, "Bob")
    party_of(realm, a, b)
    n = len(msgs(sa, "party_update"))
    realm.tick(1)
    realm.tick(2)
    assert len(msgs(sa, "party_update")) == n + 1
    now[0] += 0.5
    realm.tick(3)
    ups = msgs(sa, "party_update")
    assert len(ups) == n + 2 and all("pos" in m for m in ups[-1]["members"])
    move_to(realm, b, "sample", 0.0, 0.0)
    now[0] += 0.5
    realm.tick(4)
    by = {m["char_id"]: m for m in msgs(sa, "party_update")[-1]["members"]}
    assert "pos" in by[1] and "pos" not in by[2] and by[2]["region"] == "sample"
    assert msgs(sb, "party_update")[-1]["id"] == ups[-1]["id"]


def test_party_members_cannot_damage_each_other(realm, now):
    _, a = enter(realm, 1, "Alice")
    _, b = enter(realm, 2, "Bob")
    _, c = enter(realm, 3, "Cara")
    party_of(realm, a, b)
    w = realm.worlds["haelion"]
    for p in (a, b, c):
        place(w, p, *WILD)
    hp = b.hp
    w.combat._apply(a, b, HIT)
    assert b.hp == hp
    w.combat._apply(a, c, HIT)
    assert c.hp < c.hp_max


def gv_party(realm, *ids):
    out = []
    for i in ids:
        s, p = enter(realm, i, f"P{i}")
        move_to(realm, p, "haelion", *WILD)
        out.append((s, p))
    return realm.worlds["haelion"], out


def kill(w, *threat):
    m = mob(w, threat[0].x + 1, threat[0].z)
    m.proto, m.threat = "skeleton_warrior", {p.id: 1.0 for p in threat}
    w.combat._die(m)
    return m


def test_shared_xp_quest_and_loot_by_range(realm, now):
    w, ((s1, p1), (s2, p2), (s3, p3), (s4, p4)) = gv_party(realm, 1, 2, 3, 4)
    w.ai.tick = lambda t: None
    party_of(realm, p1, p2, p3)
    place(w, p1, 0.0, 0.0)
    place(w, p2, 49.0, 0.0)
    place(w, p3, 51.5, 0.0)
    place(w, p4, 2.0, 0.0)
    for p in (p1, p2, p3, p4):
        p.quests[BONES] = {"status": "active", "progress": [0], "completed_at": 0}
    reward = DATA.mobs["skeleton_warrior"]["xp_reward"]
    kill(w, p1)
    each = round(reward * (1 + CFG["xp_bonus_per_member"]) / 2)
    assert (p1.xp, p2.xp, p3.xp, p4.xp) == (each, each, 0, 0)
    assert [p.quests[BONES]["progress"] for p in (p1, p2, p3, p4)] == [[1], [1], [0], [0]]
    assert p1.loot and p2.loot and not p3.loot and not p4.loot
    assert {e.id for e in p1.loot.values()}.isdisjoint({e.id for e in p2.loot.values()})


def test_xp_share_three_members_and_solo_unchanged(realm, now):
    w, ((s1, p1), (s2, p2), (s3, p3), (s4, p4)) = gv_party(realm, 1, 2, 3, 4)
    w.ai.tick = lambda t: None
    party_of(realm, p1, p2, p3)
    for p in (p1, p2, p3, p4):
        place(w, p, 0.0, 0.0)
    reward = DATA.mobs["skeleton_warrior"]["xp_reward"]
    kill(w, p1)
    assert p1.xp == p2.xp == p3.xp == round(reward * 1.2 / 3) and p4.xp == 0
    kill(w, p4)
    assert p4.xp == reward


def test_dead_member_gets_no_share(realm, now):
    w, ((s1, p1), (s2, p2)) = gv_party(realm, 1, 2)
    w.ai.tick = lambda t: None
    party_of(realm, p1, p2)
    p2.state = "dead"
    kill(w, p1)
    assert p1.xp == DATA.mobs["skeleton_warrior"]["xp_reward"] and p2.xp == 0


def test_threat_members_of_two_parties_split_separately(realm, now):
    w, ((s1, p1), (s2, p2), (s3, p3), (s4, p4)) = gv_party(realm, 1, 2, 3, 4)
    w.ai.tick = lambda t: None
    party_of(realm, p1, p2)
    party_of(realm, p3, p4)
    for p in (p1, p2, p3, p4):
        place(w, p, 0.0, 0.0)
    kill(w, p1, p3)
    reward = DATA.mobs["skeleton_warrior"]["xp_reward"]
    assert {p.xp for p in (p1, p2, p3, p4)} == {round(reward * 1.1 / 2)}


async def test_ws_party_flow(url):
    async with connect(url) as a, connect(url) as b:
        await join(a, "alice", "Alice")
        await join(b, "bobby", "Bobby")
        await a.send(json.dumps({"t": "party_invite", "d": {"name": "bobby"}}))
        inv = await recv_until(b, lambda m: m["t"] == "party_invite")
        assert inv["d"]["from"] == "Alice"
        await b.send(json.dumps({"t": "party_accept", "d": {"party": inv["d"]["party"]}}))
        pm = await recv_until(a, lambda m: m["t"] == "party" and len(m["d"]["members"]) == 2)
        assert pm["d"]["members"][1]["name"] == "Bobby"
        await a.send(json.dumps({"t": "chat", "d": {"ch": "party", "text": "go"}}))
        assert (await recv_until(b, lambda m: m["t"] == "chat" and m["d"]["ch"] == "party"))["d"]["text"] == "go"
        await b.send(json.dumps({"t": "party_kick", "d": {"char_id": pm["d"]["members"][0]["char_id"]}}))
        assert (await recv_until(b, lambda m: m["t"] == "error"))["d"]["code"] == "NOT_LEADER"
        await a.send(json.dumps({"t": "party_leave", "d": {}}))
        assert (await recv_until(b, lambda m: m["t"] == "party" and m["d"]["id"] is None))["d"] == {"id": None}
