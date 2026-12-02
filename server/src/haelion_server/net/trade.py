import logging
from typing import Any

from ..db import Database
from ..db import repository as repo
from ..world.realm import Realm
from ..world.social import SocialError, system
from ..world.trade import TradeFailed
from .codec import Envelope
from .dispatcher import Dispatcher, ProtocolError
from .session import Session

log = logging.getLogger(__name__)


async def confirm(db: Database, realm: Realm, p: Any) -> None:
    """Second confirmation completes the trade: re-validate and commit both sides in one DB transaction."""
    trades = realm.trades
    try:
        t = trades.confirm(p)
    except SocialError as e:
        raise ProtocolError(e.code, e.msg) from None
    if t is None:
        return
    first, second = sorted((t.a, t.b), key=lambda q: q.char_id)
    async with first.lock, second.lock:
        try:
            plan = trades.plan(t)
            uids = await db.run(repo.trade_commit, plan.ops, plan.gold, plan.log)
        except TradeFailed as e:
            trades.finish(t, e.reason)
            for q in (t.a, t.b):
                system(q, f"Trade cancelled: {e.msg}")
            raise ProtocolError(e.code, e.msg) from None
        except Exception:
            log.exception("trade commit failed")
            trades.finish(t, "error")
            raise ProtocolError("INTERNAL_ERROR", "the trade could not be completed") from None
        trades.apply(t, plan, uids)


def register_trade_handlers(dispatcher: Dispatcher, db: Database, realm: Realm) -> None:
    def sync_handler(fn: Any) -> Any:
        async def handler(session: Session, env: Envelope) -> None:
            player = session.player
            if player is None:
                raise ProtocolError("NOT_IN_WORLD", "enter the world first")
            try:
                fn(realm.trades, player, env.d)
            except SocialError as e:
                raise ProtocolError(e.code, e.msg) from None
        return handler

    async def trade_confirm(session: Session, env: Envelope) -> None:
        if session.player is None:
            raise ProtocolError("NOT_IN_WORLD", "enter the world first")
        await confirm(db, realm, session.player)

    dispatcher.register("trade_request", sync_handler(lambda t, p, d: t.request(p, d.get("char_id"))))
    dispatcher.register("trade_accept", sync_handler(lambda t, p, d: t.accept(p, d.get("from_id"))))
    dispatcher.register("trade_decline", sync_handler(lambda t, p, d: t.decline(p, d.get("from_id"))))
    dispatcher.register("trade_offer", sync_handler(lambda t, p, d: t.offer(p, d.get("items", []), d.get("gold", 0))))
    dispatcher.register("trade_lock", sync_handler(lambda t, p, d: t.lock(p)))
    dispatcher.register("trade_cancel", sync_handler(lambda t, p, d: t.cancel(p)))
    dispatcher.register("trade_confirm", trade_confirm)
