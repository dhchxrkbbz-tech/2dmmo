from ..db import Database
from ..world import social
from ..world.realm import Realm
from .codec import Envelope
from .dispatcher import Dispatcher, ProtocolError
from .session import Session


def register_social_handlers(dispatcher: Dispatcher, db: Database, realm: Realm) -> None:
    def social_handler(fn):
        async def handler(session: Session, env: Envelope) -> None:
            player = session.player
            if player is None:
                raise ProtocolError("NOT_IN_WORLD", "enter the world first")
            try:
                fn(realm, player, env.d)
            except social.SocialError as e:
                raise ProtocolError(e.code, e.msg) from None
        return handler

    dispatcher.register("chat", social_handler(lambda r, p, d: social.chat(r, p, d.get("ch"), d.get("text"), d.get("to"))))
    dispatcher.register("arena_queue", social_handler(lambda r, p, d: r.arena.join(p, d.get("mode"))))
    dispatcher.register("arena_leave_queue", social_handler(lambda r, p, d: r.arena.leave_queue(p)))
    dispatcher.register("arena_accept", social_handler(lambda r, p, d: r.arena.accept(p, d.get("match"))))
    dispatcher.register("arena_decline", social_handler(lambda r, p, d: r.arena.decline(p, d.get("match"))))
    dispatcher.register("party_invite", social_handler(lambda r, p, d: r.parties.invite(p, d.get("name"))))
    dispatcher.register("party_accept", social_handler(lambda r, p, d: r.parties.accept(p, d.get("party"))))
    dispatcher.register("party_decline", social_handler(lambda r, p, d: r.parties.decline(p, d.get("party"))))
    dispatcher.register("raid_convert", social_handler(lambda r, p, d: r.parties.convert_to_raid(p)))
    dispatcher.register("party_leave", social_handler(lambda r, p, d: r.parties.leave(p)))
    dispatcher.register("party_kick", social_handler(lambda r, p, d: r.parties.kick(p, d.get("char_id"))))
    dispatcher.register("party_promote", social_handler(lambda r, p, d: r.parties.promote(p, d.get("char_id"))))
