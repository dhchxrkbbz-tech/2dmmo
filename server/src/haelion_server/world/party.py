import itertools
import math
from dataclasses import dataclass, field
from typing import Any

from .entities import Entity, Player
from .social import SocialError, find_online, system


@dataclass
class Member:
    char_id: int
    name: str
    cls: str
    level: int
    offline_since: float | None = None
    hp: int = 0
    hp_max: int = 0
    region: str = ""


@dataclass
class Party:
    id: int
    leader: int
    members: list[Member] = field(default_factory=list)
    raid: bool = False

    def member(self, char_id: int) -> Member | None:
        return next((m for m in self.members if m.char_id == char_id), None)


class Parties:
    """In-memory parties (never persisted). Invites live here too; a one-member party exists only while it has one."""

    def __init__(self, realm: Any) -> None:
        self.realm = realm
        self.cfg = realm.data.balance["party"]
        self.raid_cfg = realm.data.balance["raid"]
        self._ids = itertools.count(1)
        self.by_id: dict[int, Party] = {}
        self.of_char: dict[int, Party] = {}
        self.invites: dict[tuple[int, int], float] = {}  # (party, invitee char) -> expiry
        self._next_update = 0.0

    def of(self, p: Player) -> Party | None:
        return self.of_char.get(p.char_id)

    def same(self, a: Entity, b: Entity) -> bool:
        pa = self.of_char.get(getattr(a, "char_id", 0))
        return pa is not None and pa is self.of_char.get(getattr(b, "char_id", -1))

    def capacity(self, party: Party) -> int:
        return self.raid_cfg["size"] if party.raid else self.cfg["size"]

    def online(self, party: Party) -> list[Player]:
        by_char = {p.char_id: p for p in self.realm.all_players()}
        return [q for m in party.members if (q := by_char.get(m.char_id)) is not None]

    def _view(self, party: Party, to: Player, by_char: dict[int, Player]) -> dict[str, Any]:
        world, out = self.realm.of(to), []
        gs = self.raid_cfg["group_size"]
        for i, m in enumerate(party.members):
            q = by_char.get(m.char_id)
            e: dict[str, Any] = {"char_id": m.char_id, "name": m.name, "class": m.cls, "online": q is not None}
            if party.raid:
                e["group"] = i // gs + 1
            if q is not None:
                m.level, m.hp, m.hp_max, m.region = q.level, q.hp, q.hp_max, q.region
                if self.realm.of(q) is world:
                    e["pos"] = [round(q.x, 2), round(q.z, 2)]
            e.update(level=m.level, hp=m.hp, hp_max=m.hp_max, region=m.region)
            out.append(e)
        view = {"id": party.id, "leader": party.leader, "members": out}
        if party.raid:
            view["raid"] = True
        return view

    def _push(self, party: Party) -> None:
        by_char = {p.char_id: p for p in self.realm.all_players()}
        for m in party.members:
            if (q := by_char.get(m.char_id)) is not None:
                q.session.send_nowait("party", self._view(party, q, by_char))

    def _notify(self, party: Party, text: str, skip: int = 0) -> None:
        for q in self.online(party):
            if q.char_id != skip:
                system(q, text)

    def _drop(self, party: Party) -> None:
        for m in party.members:
            self.of_char.pop(m.char_id, None)
        self.by_id.pop(party.id, None)
        for k in [k for k in self.invites if k[0] == party.id]:
            del self.invites[k]

    def _tidy(self, party: Party) -> None:
        """Disband a party that fell below two members and has no invite pending."""
        if party.id in self.by_id and len(party.members) < 2 and not any(k[0] == party.id for k in self.invites):
            by_char = {p.char_id: p for p in self.realm.all_players()}
            left = [by_char[m.char_id] for m in party.members if m.char_id in by_char]
            self._drop(party)
            for q in left:
                q.session.send_nowait("party", {"id": None})

    def _remove(self, party: Party, char_id: int, why: str) -> None:
        m = party.member(char_id)
        party.members.remove(m)
        self.of_char.pop(char_id, None)
        gone = {p.char_id: p for p in self.realm.all_players()}.get(char_id)
        if gone is not None:
            gone.session.send_nowait("party", {"id": None})
        if len(party.members) < 2 and not any(k[0] == party.id for k in self.invites):
            self._notify(party, f"{m.name} {why}; the party was disbanded")
            self._tidy(party)
            return
        if party.leader == char_id and party.members:
            online = {q.char_id for q in self.online(party)}
            nxt = next((x for x in party.members if x.char_id in online), party.members[0])
            party.leader = nxt.char_id
            self._notify(party, f"{nxt.name} is now the party leader")
        self._notify(party, f"{m.name} {why}")
        self._push(party)

    def invite(self, p: Player, name: Any) -> None:
        target = find_online(self.realm, name)
        if target is None:
            raise SocialError("PLAYER_OFFLINE", "no such player online")
        if target is p:
            raise SocialError("INVALID_INPUT", "cannot invite yourself")
        party = self.of(p)
        if party is not None and party.leader != p.char_id:
            raise SocialError("NOT_LEADER", "only the party leader can invite")
        if self.of(target) is not None:
            raise SocialError("ALREADY_IN_PARTY", "that player is already in a party")
        if party is not None and len(party.members) >= self.capacity(party):
            raise SocialError("PARTY_FULL", "the party is full")
        if party is None:
            party = Party(next(self._ids), p.char_id, [Member(p.char_id, p.name, p.proto, p.level)])
            self.by_id[party.id] = party
            self.of_char[p.char_id] = party
            self._push(party)
        self.invites[(party.id, target.char_id)] = self.realm.clock() + self.cfg["invite_ttl_s"]
        target.session.send_nowait("party_invite", {"party": party.id, "from": p.name})
        system(p, f"Invited {target.name} to the party")

    def _take_invite(self, p: Player, pid: Any) -> Party:
        if isinstance(pid, bool) or not isinstance(pid, int):
            raise SocialError("INVALID_INPUT", "party must be an integer")
        exp = self.invites.pop((pid, p.char_id), None)
        party = self.by_id.get(pid)
        if exp is None or party is None or exp <= self.realm.clock():
            if party is not None:
                self._tidy(party)
            raise SocialError("INVITE_EXPIRED", "the invitation is no longer valid")
        return party

    def accept(self, p: Player, pid: Any) -> None:
        party = self._take_invite(p, pid)
        if self.of(p) is not None:
            raise SocialError("ALREADY_IN_PARTY", "leave your current party first")
        if len(party.members) >= self.capacity(party):
            raise SocialError("PARTY_FULL", "the party is full")
        party.members.append(Member(p.char_id, p.name, p.proto, p.level))
        self.of_char[p.char_id] = party
        for k in [k for k in self.invites if k[1] == p.char_id]:
            other = self.by_id.get(k[0])
            del self.invites[k]
            if other is not None:
                self._tidy(other)
        self._notify(party, f"{p.name} joined the party", skip=p.char_id)
        self._push(party)

    def decline(self, p: Player, pid: Any) -> None:
        party = self._take_invite(p, pid)
        leader = next((q for q in self.online(party) if q.char_id == party.leader), None)
        if leader is not None:
            system(leader, f"{p.name} declined the party invitation")
        self._tidy(party)

    def _leader_of(self, p: Player, target: Any) -> tuple[Party, Member]:
        party = self.of(p)
        if party is None:
            raise SocialError("NOT_IN_PARTY", "you are not in a party")
        if party.leader != p.char_id:
            raise SocialError("NOT_LEADER", "only the party leader can do that")
        m = None if isinstance(target, bool) or not isinstance(target, int) else party.member(target)
        if m is None or m.char_id == p.char_id:
            raise SocialError("INVALID_INPUT", "no such party member")
        return party, m

    def convert_to_raid(self, p: Player) -> None:
        party = self.of(p)
        if party is None:
            raise SocialError("NOT_IN_PARTY", "you are not in a party")
        if party.leader != p.char_id:
            raise SocialError("NOT_LEADER", "only the party leader can do that")
        if party.raid:
            raise SocialError("ALREADY_RAID", "the party is already a raid")
        party.raid = True
        self._notify(party, "The party was converted to a raid")
        self._push(party)

    def leave(self, p: Player) -> None:
        party = self.of(p)
        if party is None:
            raise SocialError("NOT_IN_PARTY", "you are not in a party")
        self._remove(party, p.char_id, "left the party")

    def kick(self, p: Player, target: Any) -> None:
        party, m = self._leader_of(p, target)
        self._remove(party, m.char_id, "was removed from the party")

    def promote(self, p: Player, target: Any) -> None:
        party, m = self._leader_of(p, target)
        party.leader = m.char_id
        self._notify(party, f"{m.name} is now the party leader")
        self._push(party)

    def on_enter(self, p: Player) -> None:
        party = self.of(p)
        if party is not None:
            party.member(p.char_id).offline_since = None
            self._push(party)

    def on_leave(self, p: Player) -> None:
        party = self.of(p)
        if party is not None:
            m = party.member(p.char_id)
            m.offline_since, m.hp, m.hp_max, m.region, m.level = self.realm.clock(), p.hp, p.hp_max, p.region, p.level
            self._push(party)

    def tick(self) -> None:
        if not self.by_id:
            return
        now = self.realm.clock()
        for k in [k for k, exp in self.invites.items() if exp <= now]:
            del self.invites[k]
            if (party := self.by_id.get(k[0])) is not None:
                self._tidy(party)
        grace = self.cfg["offline_grace_s"]
        for party in list(self.by_id.values()):
            for m in list(party.members):
                if m.offline_since is not None and now - m.offline_since >= grace and party.id in self.by_id:
                    self._remove(party, m.char_id, "timed out")
        if now >= self._next_update:
            self._next_update = now + 1.0 / self.cfg["update_hz"]
            by_char = {p.char_id: p for p in self.realm.all_players()}
            for party in self.by_id.values():
                for m in party.members:
                    q = by_char.get(m.char_id)
                    if q is not None:
                        full = self._view(party, q, by_char)
                        keep = ("char_id", "hp", "hp_max", "region", "pos")
                        q.session.send_nowait("party_update", {"id": party.id, "members": [
                            {k: e[k] for k in keep if k in e} for e in full["members"] if e["online"]]})

    def credit(self, world: Any, mob: Entity) -> dict[int, float]:
        """Entity id -> XP share for everyone credited with a kill: the threat players, plus the nearby members of
        their parties (outdoors and in group instances). A party of n eligible members splits mob XP, with a per-member group bonus."""
        threat = [p for pid in mob.threat if (p := world.players.get(pid)) is not None]
        out = {p.id: 1.0 for p in threat}
        if world.realm is None:
            return out
        rng, bonus = self.cfg["share_range_m"], self.cfg["xp_bonus_per_member"]
        groups: dict[int, tuple[Party, list[Player]]] = {}
        for p in threat:
            if (party := self.of(p)) is not None:
                groups.setdefault(party.id, (party, []))[1].append(p)
        for party, core in groups.values():
            elig = {p.id: p for p in core}
            for q in world.players.values():
                if (q.id not in elig and q.state != "dead" and self.of(q) is party
                        and any(math.hypot(q.x - c.x, q.z - c.z) <= rng for c in core)):
                    elig[q.id] = q
            share = (1 + bonus * (len(elig) - 1)) / len(elig)
            for pid in elig:
                out[pid] = share
        return out
