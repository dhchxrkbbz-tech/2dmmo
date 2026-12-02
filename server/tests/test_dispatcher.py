from haelion_server.net.codec import Envelope, JsonCodec
from haelion_server.net.dispatcher import Dispatcher, ProtocolError
from haelion_server.net.session import Session


class FakeWs:
    def __init__(self):
        self.sent = []

    async def send(self, msg):
        self.sent.append(msg)


async def test_unknown_type_replies_error():
    ws = FakeWs()
    await Dispatcher().dispatch(Session(ws, JsonCodec()), Envelope("nope", {}, 7))
    assert ws.sent == ['{"t":"error","rid":7,"d":{"code":"UNKNOWN_TYPE","msg":"unknown message type: nope"}}']


async def test_handler_protocol_error_becomes_error_reply():
    async def bad(session, env):
        raise ProtocolError("BAD_MESSAGE", "x")

    d = Dispatcher()
    d.register("bad", bad)
    ws = FakeWs()
    await d.dispatch(Session(ws, JsonCodec()), Envelope("bad", {}))
    assert '"code":"BAD_MESSAGE"' in ws.sent[0]
