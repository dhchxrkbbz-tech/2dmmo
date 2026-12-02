from ..config import Config
from .codec import Envelope
from .dispatcher import Dispatcher, ProtocolError
from .session import Session

PROTO_VERSION = 0


def register_handlers(dispatcher: Dispatcher, config: Config) -> None:
    async def hello(session: Session, env: Envelope) -> None:
        proto = env.d.get("proto")
        if type(proto) is not int or proto != PROTO_VERSION:
            raise ProtocolError("PROTO_MISMATCH", f"server speaks proto {PROTO_VERSION}")
        session.hello_done = True
        await session.send("hello_ok", {"proto": PROTO_VERSION, "tick_rate": config.tick_rate}, env.rid)

    dispatcher.register("hello", hello)
