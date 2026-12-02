import itertools
import math
from dataclasses import dataclass, field, replace
from typing import Any

from ..items import Item
from . import inventory
from .entities import Player
from .social import SocialError, system

Op = tuple


class TradeFailed(Exception):
    """Commit-time validation failed: the trade is cancelled with `reason`, the committer gets error `code`."""

    def __init__(self, code: str, reason: str, msg: str) -> None:
        super().__init__(msg)
        self.code, self.reason, self.msg = code, reason, msg


@dataclass
class Offer:
    items: list[tuple[Item, int]] = field(default_factory=list)  # (snapshot of the bag item, qty offered)
    gold: int = 0


@dataclass
class Trade:
    id: int
    a: Player
    b: Player
    offers: dict[int, Offer]
    locked: set[int] = field(default_factory=set)
    confirmed: set[int] = field(default_factory=set)
    committing: bool = False

    def other(self, p: Player) -> Player:
        return self.b if p is self.a else self.a


@dataclass
class Plan:
    ops: list[Op]
    gold: dict[int, int]
    bags: dict[int, list[Item | None]]
    log: dict[str, Any]


def _same(a: Item, b: Item) -> bool:
    return (a.base, a.rarity, a.ilvl, a.affixes, a.enhance, a.bound) == (b.base, b.rarity, b.ilvl, b.affixes, b.enhance, b.bound)


def _log_items(offer: Offer) -> list[dict[str, Any]]:
    return [{"uid": it.uid, "base": it.base, "rarity": it.rarity, "enhance": it.enhance, "qty": n} for it, n in offer.items]


class Trades:
    """In-memory trade requests and sessions. The atomic commit (DB + memory) is driven by net/trade.py."""

    def __init__(self, realm: Any) -> None:
        self.realm = realm
        self.cfg = realm.data.balance["trade"]
        self._ids = itertools.count(1)
        self.requests: dict[tuple[int, int], float] = {}  # (from char, to char) -> expiry
        self.sessions: dict[int, Trade] = {}  # char id -> its trade

    def of(self, p: Player) -> Trade | None:
        return self.sessions.get(p.char_id)

    def _find(self, char_id: Any) -> Player | None:
        if isinstance(char_id, bool) or not isinstance(char_id, int):
            raise SocialError("INVALID_INPUT", "char_id must be an integer")
        return next((p for p in self.realm.all_players() if p.char_id == char_id), None)

    def _pair_ok(self, p: Player, q: Player) -> None:
        if (p.char_id in self.sessions or q.char_id in self.sessions or p.state == "dead" or q.state == "dead"
                or p.arena is not None or q.arena is not None):
            raise SocialError("BUSY", "one of the players is busy")
        if self.realm.in_combat(p) or self.realm.in_combat(q):
            raise SocialError("IN_COMBAT", "cannot trade while in combat")
        if self.realm.of(p) is not self.realm.of(q) \
                or math.hypot(p.x - q.x, p.z - q.z) > self.cfg["request_range_m"]:
            raise SocialError("TOO_FAR", "the other player is too far away")

    def request(self, p: Player, char_id: Any) -> None:
        q = self._find(char_id)
        if q is None:
            raise SocialError("PLAYER_OFFLINE", "no such player online")
        if q is p:
            raise SocialError("INVALID_INPUT", "cannot trade with yourself")
        self._pair_ok(p, q)
        self.requests[(p.char_id, q.char_id)] = self.realm.clock() + self.cfg["request_ttl_s"]
        q.session.send_nowait("trade_request", {"from_id": p.char_id, "from": p.name})
        system(p, f"Trade request sent to {q.name}")

    def _take(self, p: Player, from_id: Any) -> Player:
        if isinstance(from_id, bool) or not isinstance(from_id, int):
            raise SocialError("INVALID_INPUT", "from_id must be an integer")
        exp = self.requests.pop((from_id, p.char_id), None)
        q = self._find(from_id)
        if exp is None or exp <= self.realm.clock() or q is None:
            raise SocialError("INVITE_EXPIRED", "the trade request is no longer valid")
        return q

    def accept(self, p: Player, from_id: Any) -> None:
        q = self._take(p, from_id)
        self._pair_ok(p, q)
        t = Trade(next(self._ids), q, p, {q.char_id: Offer(), p.char_id: Offer()})
        self.sessions[q.char_id] = self.sessions[p.char_id] = t
        for k in [k for k in self.requests if {k[0], k[1]} & {p.char_id, q.char_id}]:
            del self.requests[k]
        self.push(t)

    def decline(self, p: Player, from_id: Any) -> None:
        q = self._take(p, from_id)
        system(q, f"{p.name} declined the trade")

    def _require(self, p: Player) -> Trade:
        t = self.of(p)
        if t is None:
            raise SocialError("NOT_IN_TRADE", "you are not trading")
        if t.committing:
            raise SocialError("BUSY", "the trade is being completed")
        return t

    def offer(self, p: Player, items: Any, gold: Any) -> None:
        t = self._require(p)
        if not isinstance(items, list) or len(items) > self.cfg["max_items"]:
            raise SocialError("INVALID_INPUT", f"items must be a list of at most {self.cfg['max_items']} entries")
        if isinstance(gold, bool) or not isinstance(gold, int) or not 0 <= gold <= p.gold:
            raise SocialError("INVALID_INPUT", "gold must be an integer between 0 and what you own")
        picked: list[tuple[Item, int]] = []
        for e in items:
            if not isinstance(e, dict):
                raise SocialError("INVALID_INPUT", "item entries must be objects")
            where, idx = self._bag_item(p, e.get("uid"))
            it = p.bag[idx]
            if it.bound:
                raise SocialError("ITEM_BOUND", "bound items cannot be traded")
            n = e.get("qty", it.qty)
            if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= it.qty:
                raise SocialError("INVALID_INPUT", "qty must be between 1 and the stack size")
            if any(s.uid == it.uid for s, _ in picked):
                raise SocialError("INVALID_INPUT", "an item can be offered only once")
            picked.append((replace(it), n))
        t.offers[p.char_id] = Offer(picked, gold)
        t.locked.clear()
        t.confirmed.clear()
        self.push(t)

    @staticmethod
    def _bag_item(p: Player, uid: Any) -> tuple[str, int]:
        if isinstance(uid, bool) or not isinstance(uid, int):
            raise SocialError("INVALID_INPUT", "uid must be an integer")
        for i, it in enumerate(p.bag):
            if it is not None and it.uid == uid:
                return "bag", i
        raise SocialError("INVALID_INPUT", "no such item in your bag")

    def lock(self, p: Player) -> None:
        t = self._require(p)
        t.locked.add(p.char_id)
        self.push(t)

    def confirm(self, p: Player) -> Trade | None:
        """Mark `p` confirmed; returns the trade once both did (and flags it as committing)."""
        t = self._require(p)
        if t.locked != {t.a.char_id, t.b.char_id}:
            raise SocialError("INVALID_INPUT", "both players must lock their offers first")
        t.confirmed.add(p.char_id)
        if len(t.confirmed) < 2:
            self.push(t)
            return None
        t.committing = True
        return t

    def cancel(self, p: Player) -> None:
        t = self._require(p)
        self.finish(t, "cancelled")

    def _side(self, t: Trade, p: Player) -> dict[str, Any]:
        o = t.offers[p.char_id]
        return {"items": [{**inventory.view(it), "qty": n} for it, n in o.items], "gold": o.gold,
                "locked": p.char_id in t.locked, "confirmed": p.char_id in t.confirmed}

    def push(self, t: Trade) -> None:
        for me in (t.a, t.b):
            you = t.other(me)
            me.session.send_nowait("trade", {"id": t.id, "with_id": you.char_id, "with": you.name,
                                             "mine": self._side(t, me), "theirs": self._side(t, you)})

    def finish(self, t: Trade, reason: str) -> None:
        for p in (t.a, t.b):
            if self.sessions.get(p.char_id) is t:
                del self.sessions[p.char_id]
                p.session.send_nowait("trade", {"id": None, "reason": reason})

    def cancel_for(self, p: Player, reason: str) -> None:
        for k in [k for k in self.requests if p.char_id in k]:
            del self.requests[k]
        t = self.of(p)
        if t is not None and not t.committing:
            self.finish(t, reason)

    def tick(self) -> None:
        now = self.realm.clock()
        for k in [k for k, exp in self.requests.items() if exp <= now]:
            del self.requests[k]
        for t in {id(t): t for t in self.sessions.values()}.values():
            if t.committing:
                continue
            if t.a.state == "dead" or t.b.state == "dead":
                self.finish(t, "death")
            elif self.realm.of(t.a) is not self.realm.of(t.b):
                self.finish(t, "region")
            elif math.hypot(t.a.x - t.b.x, t.a.z - t.b.z) > self.cfg["cancel_range_m"]:
                self.finish(t, "distance")

    def plan(self, t: Trade) -> Plan:
        """Validate the whole trade against the live bags and compute the item/gold moves. Changes nothing."""
        a, b, data = t.a, t.b, self.realm.data
        if self.realm.of(a) is not self.realm.of(b):
            raise TradeFailed("TOO_FAR", "region", "the players are in different regions")
        if a.state == "dead" or b.state == "dead":
            raise TradeFailed("BUSY", "death", "a player died")
        if math.hypot(a.x - b.x, a.z - b.z) > self.cfg["cancel_range_m"]:
            raise TradeFailed("TOO_FAR", "distance", "the players are too far apart")
        bags = {p.char_id: list(p.bag) for p in (a, b)}
        given: dict[int, list[tuple[Item, int, bool]]] = {a.char_id: [], b.char_id: []}
        ops: list[Op] = []
        gold = {}
        for p in (a, b):
            o = t.offers[p.char_id]
            if o.gold > p.gold:
                raise TradeFailed("INVALID_INPUT", "invalid", "not enough gold")
            gold[p.char_id] = p.gold
            bag = bags[p.char_id]
            for snap, n in o.items:
                idx = next((i for i, it in enumerate(bag) if it is not None and it.uid == snap.uid), None)
                it = bag[idx] if idx is not None else None
                if it is None or it.bound or not _same(it, snap) or n > it.qty:
                    raise TradeFailed("INVALID_INPUT", "invalid", "an offered item changed or is gone")
                full = n == it.qty
                if full:
                    bag[idx] = None
                else:
                    bag[idx] = replace(it, qty=it.qty - n)
                    ops.append(("set", it.uid, p.char_id, it.qty - n))
                given[p.char_id].append((it, n, full))
        for p, q in ((a, b), (b, a)):
            gold[p.char_id] += t.offers[q.char_id].gold - t.offers[p.char_id].gold
            for it, n, full in given[q.char_id]:
                self._receive(data, p.char_id, q.char_id, bags[p.char_id], it, n, full, ops)
        log = {"a": a.char_id, "b": b.char_id, "items_a": _log_items(t.offers[a.char_id]),
               "items_b": _log_items(t.offers[b.char_id]), "gold_a": t.offers[a.char_id].gold,
               "gold_b": t.offers[b.char_id].gold}
        return Plan(ops, gold, bags, log)

    @staticmethod
    def _receive(data: Any, to: int, src: int, bag: list[Item | None], it: Item, n: int, full: bool,
                 ops: list[Op]) -> None:
        cap = data.items["bases"][it.base].get("stack", 1)
        rest = n
        if cap > 1:
            for i, b in enumerate(bag):
                if rest and b is not None and b.base == it.base and b.qty < cap:
                    take = min(cap - b.qty, rest)
                    bag[i] = replace(b, qty=b.qty + take)
                    ops.append(("set", b.uid, to, b.qty + take))
                    rest -= take
        if not rest:
            if full:
                ops.append(("del", it.uid, src))
            return
        idx = next((i for i, b in enumerate(bag) if b is None), None)
        if idx is None:
            raise TradeFailed("BAG_FULL", "bag_full", "the other player's bag is full")
        if full and rest == n:
            bag[idx] = it
            ops.append(("xfer", it.uid, src, to, idx))
            return
        if full:
            ops.append(("del", it.uid, src))
        bag[idx] = new = replace(it, uid=0, qty=rest)
        ops.append(("new", to, new, idx))

    def apply(self, t: Trade, plan: Plan, uids: list[int]) -> None:
        """After a successful DB commit: mirror it in memory, tell both owners, end the session."""
        news = iter(uids)
        for op in plan.ops:
            if op[0] == "new":
                op[2].uid = next(news)
        for p in (t.a, t.b):
            world = self.realm.of(p)
            new = plan.bags[p.char_id]
            changed = {i for i, (x, y) in enumerate(zip(p.bag, new)) if x is not y}
            p.bag[:] = new
            if changed:
                inventory._done(world, p, changed, set())
            if p.gold != plan.gold[p.char_id]:
                p.gold = plan.gold[p.char_id]
                world.combat._emit_own(p, {"k": "gold", "gold": p.gold})
        self.finish(t, "completed")
