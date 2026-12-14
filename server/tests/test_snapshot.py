import copy
import random

from conftest import DATA
from haelion_server.world import loot
from haelion_server.world.snapshot import FIELDS, build_snapshot
from haelion_server.world.world import World
from test_world import FakeSession, char


def reference(player, grid, entities, aoi, tick):
    """The straightforward per-recipient delta (what build_snapshot did before the shared cache and the identity skips)."""
    r2 = aoi * aoi
    visible = {}
    for eid in grid.candidates(player.x, player.z, aoi):
        e = entities[eid]
        if (e.x - player.x) ** 2 + (e.z - player.z) ** 2 <= r2:
            visible[eid] = e
    for eid, e in player.loot.items():
        if (e.x - player.x) ** 2 + (e.z - player.z) ** 2 <= r2:
            visible[eid] = e
    ents = []
    for eid, e in visible.items():
        old = player.known.get(eid)
        val = lambda f, v: dict(v) if f == "eq" else v  # noqa: E731
        if old is None:
            ents.append({"id": eid, "kind": e.kind, "proto": e.proto, **{f: val(f, v) for f, v in zip(FIELDS[:-4], e.sig)}})
            if e.sig[7]:
                ents[-1]["jy"] = e.sig[7]
            if e.sig[8] is not None:
                ents[-1]["fy"] = e.sig[8]
            if e.kind == "player":
                ents[-1]["name"], ents[-1]["char_id"], ents[-1]["level"] = e.name, e.char_id, e.sig[9]
            if e.kind == "loot":
                ents[-1]["rarity"] = e.rarity
            elif e.boss:
                ents[-1]["boss"] = True
        elif old != e.sig:
            ents.append({"id": eid, **{f: val(f, n) for f, o, n in zip(FIELDS, old, e.sig) if o != n}})
        else:
            continue
        player.known[eid] = e.sig
    gone = [eid for eid in player.known if eid not in visible]
    for eid in gone:
        del player.known[eid]
    if not ents and not gone and player.sent_ack == player.ack:
        return None
    player.sent_ack = player.ack
    return {"tick": tick, "ack": player.ack, "ents": ents, "gone": gone}


def test_shared_cache_snapshots_equal_the_reference_over_a_busy_scene():
    rng = random.Random(5)
    w = World(DATA, "haelion")
    w.item_rng = random.Random(9)
    players = []
    for i in range(8):
        p, _ = w.enter(FakeSession(), char(i + 1, ("warrior", "ranger", "mage")[i % 3]))
        p.x, p.z = rng.uniform(-30, 30), rng.uniform(30, 60)
        w.grid.update(p.id, p.x, p.z)
        p.refresh_sig()
        p.stamina_sent = round(p.stamina)  # the reference covers the entity part; stamina and combat have their own tests
        p.combat_sent = (p.sel, p.auto, p.pause)
        players.append(p)
    twins = []
    for p in players:  # the same recipients, served by the reference
        q = copy.copy(p)
        q.known, q.loot = {}, p.loot
        twins.append(q)
    for t in range(1, 80):
        for p in players:
            p.x += rng.uniform(-2, 2) * (t % 7 == 0)
            p.z += rng.uniform(-2, 2) * (t % 5 == 0)
            w.grid.update(p.id, p.x, p.z)
            p.hp = max(1, p.hp - (t % 3 == 0))
            p.ack = t if t % 4 else p.ack
            p.refresh_sig()
        for q, p in zip(twins, players):
            q.x, q.z, q.ack = p.x, p.z, p.ack
        if t % 10 == 0:
            for m in w.mobs[:6]:
                m.threat = {p.id: 1.0 for p in players[:3]}
                loot.drop(w, m)
            w.mobs[t % len(w.mobs)].state = "dead"
            w.grid.remove(w.mobs[t % len(w.mobs)].id)
        w.tick_no = t
        for m in w.mobs[:40]:
            m.x += rng.uniform(-1, 1)
            w.grid.update(m.id, m.x, m.z)
            m.refresh_sig()
        shared: dict = {}
        for p, q in zip(players, twins):
            got = build_snapshot(p, w.grid, w.entities, w.aoi, t, shared)
            assert got == reference(q, w.grid, w.entities, w.aoi, t), (t, p.id)
            assert p.known == q.known


def test_refresh_sig_keeps_the_identity_of_an_unchanged_signature():
    w = World(DATA, "haelion")
    p, _ = w.enter(FakeSession(), char())
    sig = p.sig
    p.refresh_sig()
    assert p.sig is sig
    p.hp -= 1
    p.refresh_sig()
    assert p.sig is not sig and p.sig[2] == p.hp


def test_a_player_entry_carries_the_level_and_a_level_up_sends_a_delta():
    from haelion_server.world import progression
    w = World(DATA, "haelion")
    p, _ = w.enter(FakeSession(), char(1))
    q, _ = w.enter(FakeSession(), char(2))
    w.tick(w.tick_no + 1)
    q.known = {}
    first = {e["id"]: e for e in build_snapshot(q, w.grid, w.entities, w.aoi, w.tick_no)["ents"]}
    assert first[p.id]["level"] == p.level
    progression.grant_xp(w, w.combat, p, 10 ** 9)
    w.combat.tick(w.tick_no + 1)  # refreshes the touched signatures without sending the snapshots
    delta = {e["id"]: e for e in build_snapshot(q, w.grid, w.entities, w.aoi, w.tick_no)["ents"]}
    assert p.level > 1 and delta[p.id]["level"] == p.level and "kind" not in delta[p.id]


def test_ground_loot_is_capped_per_player_and_expires_in_order():
    w = World(DATA, "haelion")
    w.item_rng = random.Random(3)
    w.ai.tick = lambda t: None
    p, _ = w.enter(FakeSession(), char())
    cap = DATA.balance["loot"]["max_piles"]
    m = w.mobs[0]
    for i in range(cap + 30):
        w.tick_no = i
        m.threat = {p.id: 1.0}
        loot.drop(w, m)
        assert len(p.loot) <= cap
    ids = list(p.loot)
    assert ids == sorted(ids) and len(ids) == cap  # the oldest piles were the ones dropped
    w.tick_no = p.loot[ids[10]].expires
    loot.expire(w, p)
    assert list(p.loot) == ids[11:] or list(p.loot) == [i for i in ids if p.loot.get(i) and p.loot[i].expires > w.tick_no]
    w.tick_no += 10 ** 6
    loot.expire(w, p)
    assert not p.loot
