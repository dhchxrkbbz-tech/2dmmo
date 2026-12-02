import json

import pytest

from haelion_server.net.codec import CodecError, JsonCodec
from haelion_server.wire import Shared

codec = JsonCodec()


def test_decode_valid():
    env = codec.decode('{"t":"hello","d":{"proto":0},"rid":3}')
    assert (env.t, env.d, env.rid) == ("hello", {"proto": 0}, 3)


def test_decode_defaults():
    env = codec.decode('{"t":"char_list"}')
    assert env.d == {} and env.rid is None


@pytest.mark.parametrize("raw", ["", "{", "[]", "null", '{"d":{}}', '{"t":5}', '{"t":"x","d":[]}', b'{"t":"x"}'])
def test_decode_malformed(raw):
    with pytest.raises(CodecError):
        codec.decode(raw)


def test_decode_deep_nesting():
    with pytest.raises(CodecError):
        codec.decode("[" * 100000)


def test_encode_roundtrip():
    assert json.loads(codec.encode("x", {"a": 1}, "r")) == {"t": "x", "rid": "r", "d": {"a": 1}}
    assert "rid" not in json.loads(codec.encode("x", {}))


def test_shared_payloads_and_fast_paths_encode_exactly_like_plain_json():
    ents = [Shared(id=1, kind="mob", pos=(1.5, 2.0), eq={"weapon": "ü"}), {"id": 2, "hp": 5}, Shared(id=3, gone=None)]
    snap = {"tick": 7, "ack": 3, "ents": ents, "gone": [4, 5]}
    ev = {"tick": 8, "list": [Shared(k="cast", src=1), {"k": "cd", "ab": "smite"}]}
    for t, d in (("snap", snap), ("ev", ev), ("chat", Shared(ch="say", text="hi é \"q\""))):
        assert codec.encode(t, d, 9) == json.dumps({"t": t, "rid": 9, "d": json.loads(json.dumps(d))}, separators=(",", ":"))
    assert codec.encode("snap", snap) == codec.encode("snap", dict(snap))
    odd = {"tick": 1, "ack": 0, "ents": [], "gone": [], "extra": True}  # not the snapshot shape: plain encoding
    assert json.loads(codec.encode("snap", odd))["d"] == odd


def test_a_shared_payload_is_encoded_once():
    s = Shared(a=1)
    first = s.json()
    assert s.json() is first and codec.encode("x", s) == codec.encode("x", s)


def test_lone_surrogates_are_rejected_but_pairs_pass():
    import pytest
    from haelion_server.net.codec import CodecError
    for raw in ('{"t":"x","d":{"n":"\\ud83d"}}', '{"t":"x","d":{"\\ude00":1}}', '{"t":"x","d":{"n":["a","\\udc00z"]}}'):
        with pytest.raises(CodecError):
            codec.decode(raw)
    assert codec.decode('{"t":"x","d":{"n":"\\ud83d\\ude00"}}').d == {"n": "\U0001f600"}
