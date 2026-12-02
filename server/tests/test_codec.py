import json

import pytest

from haelion_server.net.codec import CodecError, JsonCodec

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


def test_lone_surrogates_are_rejected_but_pairs_pass():
    import pytest
    from haelion_server.net.codec import CodecError
    for raw in ('{"t":"x","d":{"n":"\\ud83d"}}', '{"t":"x","d":{"\\ude00":1}}', '{"t":"x","d":{"n":["a","\\udc00z"]}}'):
        with pytest.raises(CodecError):
            codec.decode(raw)
    assert codec.decode('{"t":"x","d":{"n":"\\ud83d\\ude00"}}').d == {"n": "\U0001f600"}
