import itertools
import math
from dataclasses import dataclass, field
from typing import Any

from . import progression
from .entities import Player
from .social import SocialError


@dataclass
class Entry:
    """One waiting unit: a solo player or a whole party (3v3 only)."""
    chars: list[int]
    mode: str
    since: float
    rating: float
    party: bool = False


@dataclass
class Match:
    """A found match waiting for every player to accept."""
    id: int
    mode: str
    teams: list[list[Entry]]
    deadline: float
    accepted: set[int] = field(default_factory=set)

    def chars(self) -> list[int]:
        return [c for team in self.teams for e in team for c in e.chars]


@dataclass
class Duel:
    """A running arena match. Phases: countdown -> fight -> ended (players are sent back after `return_s`)."""
    id: int
    mode: str
    teams: list[list[int]]
    ratings: dict[int, int]
    avg: list[float]
    inst: Any = None
    phase: str = "countdown"
    phase_end: int = 0
    players: dict[int, Player] = field(default_factory=dict)

    @property
    def world(self) -> Any:
        return self.inst.world


@dataclass
class PlayerArena:
    duel: Duel
    team: int
    origin: tuple  # (region, x, z, yaw, hp) to return to; what a save writes while the match runs


def elo_new(old: int, own_avg: float, opp_avg: float, score: float, k: float) -> int:
    expected = 1 / (1 + 10 ** ((opp_avg - own_avg) / 400))
    return old + round(k * (score - expected))


class Arena:
    """PvP arena (S-032, D-22): rating-based queue, matchmaking, accept step, match rounds and Elo. Driven by Realm.tick."""

    def __init__(self, realm: Any) -> None:
        self.realm = realm
        self.cfg = realm.data.balance["arena"]
        self._ids = itertools.count(1)
        self.waiting: list[Entry] = []
        self.queued: dict[int, Entry] = {}
        self.pending: dict[int, Match] = {}
        self.pending_of: dict[int, Match] = {}
        self.duels: list[Duel] = []

    def _ticks(self, seconds: float) -> int:
        return round(seconds * self.realm.tick_rate)

    def _by_char(self) -> dict[int, Player]:
        return {p.char_id: p for p in self.realm.all_players()}

    def _window(self, wait: float) -> float:
        c = self.cfg
        return min(c["window_max"], c["window_start"] + (c["window_max"] - c["window_start"]) * wait / c["window_grow_s"])

    @staticmethod
    def _send(p: Player, t: str, d: dict[str, Any]) -> None:
        p.session.send_nowait(t, d)

    def join(self, p: Player, mode: Any) -> None:
        size = self.cfg["modes"].get(mode) if isinstance(mode, str) else None
        if size is None:
            raise SocialError("INVALID_INPUT", "unknown arena mode")
        members = [p]
        party = self.realm.parties.of(p)
        if size > 1 and party is not None and len(party.members) > 1:
            if party.leader != p.char_id:
                raise SocialError("NOT_LEADER", "only the party leader can queue the party")
            members = self.realm.parties.online(party)
            if len(party.members) != size or len(members) != size:
                raise SocialError("PARTY_SIZE", f"the party must be exactly {size} players, all online")
        for q in members:
            self._eligible(q)
        entry = Entry([q.char_id for q in members], mode, self.realm.clock(),
                      sum(q.arena_rating[mode] for q in members) / len(members), len(members) > 1)
        self._enqueue(entry, {q.char_id: q for q in members})

    def _eligible(self, q: Player) -> None:
        if q.state == "dead":
            raise SocialError("INVALID_INPUT", "dead characters cannot queue")
        if q.instance is not None or q.arena is not None:
            raise SocialError("IN_INSTANCE", "leave the instance first")
        if q.char_id in self.queued or q.char_id in self.pending_of:
            raise SocialError("ALREADY_QUEUED", "already in an arena queue")
        if self.realm.trades.of(q) is not None:
            raise SocialError("BUSY", "finish the trade first")

    def _enqueue(self, e: Entry, by: dict[int, Player]) -> None:
        self.waiting.append(e)
        self.waiting.sort(key=lambda x: x.since)
        for c in e.chars:
            self.queued[c] = e
            if c in by:
                self._send(by[c], "arena_queue", {"mode": e.mode, "state": "queued", "rating": round(e.rating)})

    def _unqueue(self, e: Entry, state: str = "left") -> None:
        self.waiting.remove(e)
        by = self._by_char()
        for c in e.chars:
            self.queued.pop(c, None)
            if c in by:
                self._send(by[c], "arena_queue", {"mode": e.mode, "state": state})

    def leave_queue(self, p: Player) -> None:
        if (m := self.pending_of.get(p.char_id)) is not None:
            self._cancel(m, {p.char_id}, "declined")
        elif (e := self.queued.get(p.char_id)) is not None:
            self._unqueue(e)
        else:
            raise SocialError("NOT_QUEUED", "not in an arena queue")

    def accept(self, p: Player, mid: Any) -> None:
        m = self.pending_of.get(p.char_id)
        if m is None or isinstance(mid, bool) or mid != m.id:
            raise SocialError("INVALID_INPUT", "no such match")
        m.accepted.add(p.char_id)
        if len(m.accepted) == len(m.chars()):
            self._start(m)

    def decline(self, p: Player, mid: Any) -> None:
        m = self.pending_of.get(p.char_id)
        if m is None or isinstance(mid, bool) or mid != m.id:
            raise SocialError("INVALID_INPUT", "no such match")
        self._cancel(m, {p.char_id}, "declined")

    def drop(self, p: Player) -> None:
        """The player left the world: out of the queue, and a pending match counts as declined."""
        if (m := self.pending_of.get(p.char_id)) is not None:
            self._cancel(m, {p.char_id}, "declined")
        if (e := self.queued.get(p.char_id)) is not None:
            self._unqueue(e)

    def tick(self) -> None:
        if not (self.waiting or self.pending or self.duels):
            return
        now = self.realm.clock()
        for m in list(self.pending.values()):
            if now >= m.deadline:
                self._cancel(m, set(m.chars()) - m.accepted, "timeout")
        self._matchmake(now)
        self._tick_duels()

    def _matchmake(self, now: float) -> None:
        if len(self.waiting) < 2:
            return
        by = self._by_char()
        for e in list(self.waiting):
            if any((q := by.get(c)) is None or q.state == "dead" or q.instance is not None or q.arena is not None
                   for c in e.chars):
                self._unqueue(e)
        for mode, size in self.cfg["modes"].items():
            units = self._units(mode, size, now)
            used: set[int] = set()
            for i, (since, rating, entries) in enumerate(units):
                if i in used:
                    continue
                win = self._window(now - since)
                near = [(abs(units[j][1] - rating), j) for j in range(i + 1, len(units))
                        if j not in used and abs(units[j][1] - rating) <= win]
                if near:
                    j = min(near)[1]
                    used |= {i, j}
                    self._propose(mode, [entries, units[j][2]], now, by)

    def _units(self, mode: str, size: int, now: float) -> list[tuple[float, float, list[Entry]]]:
        """Teams that could play right now: queued parties, plus solo players grouped by closeness of rating."""
        entries = [e for e in self.waiting if e.mode == mode]
        units = [(e.since, e.rating, [e]) for e in entries if e.party]
        pool = [e for e in entries if not e.party]
        while len(pool) >= size:
            anchor = pool[0]
            near = sorted(pool[1:], key=lambda e: (abs(e.rating - anchor.rating), e.since))[:size - 1]
            pool.pop(0)
            if all(abs(e.rating - anchor.rating) <= self._window(now - anchor.since) for e in near):
                units.append((anchor.since, (anchor.rating + sum(e.rating for e in near)) / size, [anchor, *near]))
                for e in near:
                    pool.remove(e)
        return sorted(units, key=lambda u: (u[0], u[1]))

    def _propose(self, mode: str, teams: list[list[Entry]], now: float, by: dict[int, Player]) -> None:
        m = Match(next(self._ids), mode, teams, now + self.cfg["accept_s"])
        for e in (e for t in teams for e in t):
            self.waiting.remove(e)
            for c in e.chars:
                self.queued.pop(c, None)
        self.pending[m.id] = m
        for c in m.chars():
            self.pending_of[c] = m
            self._send(by[c], "arena_found", {"match": m.id, "mode": mode, "accept_s": self.cfg["accept_s"]})

    def _cancel(self, m: Match, offenders: set[int], reason: str) -> None:
        """Called off: the offenders are out of the queue, everyone else goes back in with their waiting time."""
        self.pending.pop(m.id, None)
        by = self._by_char()
        for c in m.chars():
            self.pending_of.pop(c, None)
            if c in by:
                self._send(by[c], "arena_cancelled", {"match": m.id, "reason": reason})
        for e in (e for t in m.teams for e in t):
            stay = [c for c in e.chars if c not in offenders and c in by]
            for c in e.chars:
                if c in offenders and c in by:
                    self._send(by[c], "arena_queue", {"mode": m.mode, "state": "left"})
            if len(stay) == len(e.chars):
                self._enqueue(e, by)
            else:
                for c in stay:
                    self._enqueue(Entry([c], m.mode, e.since, by[c].arena_rating[m.mode]), by)

    def _start(self, m: Match) -> None:
        by = self._by_char()
        bad = {c for c in m.chars() if (q := by.get(c)) is None or q.state == "dead" or q.instance is not None
               or q.arena is not None}
        if bad:
            self._cancel(m, bad, "unavailable")
            return
        self.pending.pop(m.id, None)
        teams = [[c for e in t for c in e.chars] for t in m.teams]
        for c in m.chars():
            self.pending_of.pop(c, None)
        ratings = {c: by[c].arena_rating[m.mode] for t in teams for c in t}
        duel = Duel(m.id, m.mode, teams, ratings, [sum(ratings[c] for c in t) / len(t) for t in teams])
        duel.inst = self.realm.open_arena(duel)
        duel.phase_end = self.realm.tick_no + self._ticks(self.cfg["countdown_s"])
        starts = self.realm.data.regions[self.cfg["region"]]["arena"]["team_starts"]
        for ti, chars in enumerate(teams):
            for si, c in enumerate(chars):
                p = by[c]
                p.arena = PlayerArena(duel, ti, (p.region, p.x, p.z, p.yaw, p.hp))
                p.duel_level = self.cfg["level"]
                progression.refresh_stats(self.realm.of(p), self.realm.of(p).combat, p, heal=True)
                p.cd.clear()
                p.dodge_used = []
                p.next_attack = 0
                x, z = starts[ti][si]
                self.realm._relocate(p, duel.world, x, z, math.pi / 2 if ti == 0 else -math.pi / 2)
                p.stun_until = duel.phase_end
                duel.players[c] = p
                duel.world.combat._emit_own(p, {"k": "arena", "state": "countdown", "until_tick": duel.phase_end,
                                                "team": ti})
        self.duels.append(duel)

    def _tick_duels(self) -> None:
        t = self.realm.tick_no
        for d in list(self.duels):
            if not d.players:
                self._close(d)
            elif d.phase == "countdown":
                if t >= d.phase_end:
                    d.phase, d.phase_end = "fight", t + self._ticks(self.cfg["round_s"])
                    self._emit_all(d, {"k": "arena", "state": "fight", "until_tick": d.phase_end})
            elif d.phase == "fight":
                alive = [sum(1 for c in team if (p := d.players.get(c)) is not None and p.state != "dead")
                         for team in d.teams]
                if alive[0] and alive[1]:
                    if t < d.phase_end:
                        continue
                    frac = [self._hp_frac(d, team) for team in d.teams]
                    self._finish(d, None if frac[0] == frac[1] else int(frac[1] > frac[0]))
                else:
                    self._finish(d, None if alive[0] == alive[1] else int(not alive[0]))
            elif t >= d.phase_end:
                self._return(d)

    @staticmethod
    def _hp_frac(d: Duel, team: list[int]) -> float:
        ps = [p for c in team if (p := d.players.get(c)) is not None]
        return sum(p.hp for p in ps) / max(1, sum(p.hp_max for p in ps))

    def _emit_all(self, d: Duel, ev: dict[str, Any]) -> None:
        for p in d.players.values():
            d.world.combat._emit_own(p, ev)

    def _finish(self, d: Duel, winner: int | None) -> None:
        d.phase, d.phase_end = "ended", self.realm.tick_no + self._ticks(self.cfg["return_s"])
        for ti, team in enumerate(d.teams):
            for c in team:
                if (p := d.players.get(c)) is None:
                    continue
                old = d.ratings[c]
                new = elo_new(old, d.avg[ti], d.avg[1 - ti], 0.5 if winner is None else float(winner == ti), self.cfg["k"])
                p.arena_rating[d.mode] = new
                p.stun_until = d.phase_end
                d.world.combat._emit_own(p, {"k": "arena", "state": "ended", "winner": winner,
                                             "rating": {"old": old, "new": new}})

    def _restore(self, p: Player, world: Any) -> None:
        a, p.arena, p.duel_level = p.arena, None, 0
        progression.refresh_stats(world, world.combat, p)
        p.hp = max(1, min(a.origin[4], p.hp_max))

    def _return(self, d: Duel) -> None:
        for p in list(d.players.values()):
            region, x, z, yaw, _ = p.arena.origin
            self._restore(p, d.world)
            self.realm._relocate(p, self.realm.worlds[region], x, z, yaw)
        d.players.clear()
        self._close(d)

    def _close(self, d: Duel) -> None:
        self.realm.instances.pop(d.inst.id, None)
        if d in self.duels:
            self.duels.remove(d)

    def on_leave(self, p: Player, world: Any) -> None:
        """A player disconnected: out of the queue; leaving a running match is a loss and puts the character back
        where it queued from, so that the save that follows is a normal one."""
        self.drop(p)
        a = p.arena
        if a is None:
            return
        d = a.duel
        d.players.pop(p.char_id, None)
        if d.phase != "ended":
            p.arena_rating[d.mode] = elo_new(d.ratings[p.char_id], d.avg[a.team], d.avg[1 - a.team], 0.0, self.cfg["k"])
        self._restore(p, world)
        p.region, p.x, p.z, p.yaw = a.origin[:4]
        p.instance = None
        if not d.players:
            self._close(d)
