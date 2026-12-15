"""W-005: day clock, phases and the per-zone weather state machine (D-45)."""
import pytest

from conftest import DATA, HAELION, move_to, poi
from haelion_server.world.environment import KINDS, Environment, Weather, phase, time_of_day
from haelion_server.world.realm import Realm
from test_dungeon import at_portal, D as DUNGEON
from test_realm import enter, msgs, tick

DAY = DATA.balance["world"]["day_s"]
PHASES = DATA.balance["world"]["phases"]
CFG = DATA.weather


def seq(zone, seed, n, cfg=CFG):
    """The first n (kind, intensity, until_ms) states of a zone."""
    w = Weather(zone, cfg, 0, seed)
    out = [(w.kind, w.message()["intensity"], w.until_ms)]
    for _ in range(n - 1):
        w.advance(w.until_ms)
        out.append((w.kind, w.message()["intensity"], w.until_ms))
    return out


def test_time_of_day_follows_the_wall_clock():
    assert DAY == 7200
    assert time_of_day(0, DAY) == 0 and time_of_day(DAY / 2, DAY) == 0.5 and time_of_day(DAY * 1.25, DAY) == pytest.approx(0.25)
    assert time_of_day(1_700_000_000, DAY) == pytest.approx((1_700_000_000 % DAY) / DAY)
    assert time_of_day(DAY - 1, DAY) < 1


def test_phase_math_and_night_is_a_quarter_of_the_day():
    cases = {0.0: "night", 0.05: "night", 0.1249: "night", 0.125: "dawn", 0.18: "dawn", 0.1875: "day", 0.5: "day",
             0.8124: "day", 0.8125: "dusk", 0.87: "dusk", 0.875: "night", 0.9999: "night"}
    assert {t: phase(t, PHASES) for t in cases} == cases
    night = sum(phase(i / 7200, PHASES) == "night" for i in range(7200)) / 7200
    assert night == pytest.approx(0.25, abs=0.001)  # 30 of 120 minutes
    assert sum(phase(i / 7200, PHASES) == "day" for i in range(7200)) / 7200 == pytest.approx(0.625, abs=0.001)


def test_weather_sequence_is_deterministic_per_seed_and_zone():
    assert seq("hills", "a", 30) == seq("hills", "a", 30)
    assert seq("hills", "a", 30) != seq("hills", "b", 30)
    assert seq("hills", "a", 30) != seq("valley", "a", 30)


def test_advance_does_not_depend_on_the_call_granularity():
    fine, coarse = Weather("hills", CFG, 0, "x"), Weather("hills", CFG, 0, "x")
    for ms in range(0, 4 * 3600 * 1000, 50):
        fine.advance(ms)
    coarse.advance(4 * 3600 * 1000 - 50)
    assert (fine.kind, fine.until_ms, fine.message()) == (coarse.kind, coarse.until_ms, coarse.message())


def test_transition_happens_exactly_at_until_ms():
    w = Weather("hills", CFG, 1000, "t")
    first, until = w.kind, w.until_ms
    lo, hi = CFG["kinds"][first]["duration_s"]
    assert 1000 + lo * 1000 <= until <= 1000 + hi * 1000
    assert not w.advance(until - 1) and w.until_ms == until
    assert w.advance(until) and w.until_ms > until


def test_weights_follow_season_and_zone_overrides():
    kinds = {k for i in range(40) for k in (s[0] for s in seq("sample", f"s{i}", 25))}
    assert kinds <= {"clear", "cloudy", "snow", "fog"} and "snow" in kinds  # winter: no rain or storm
    ember = {k for i in range(40) for k in (s[0] for s in seq("wastes", f"s{i}", 25))}
    assert "fog" not in ember and "storm" in ember
    assert {k for i in range(40) for k in (s[0] for s in seq("hills", f"s{i}", 25))} <= set(KINDS) - {"snow"}


def test_message_shape_and_ranges():
    w = Weather("hills", CFG, 5000, "m")
    for _ in range(200):
        m = w.message()
        k = CFG["kinds"][m["kind"]]
        assert set(m) == {"zone", "season", "kind", "intensity", "wind", "until_ms", "fade_s"}
        assert m["zone"] == "hills" and m["season"] == "summer" and m["fade_s"] == CFG["transition_s"]
        assert k["intensity"][0] <= m["intensity"] <= k["intensity"][1] and 0 <= m["intensity"] <= 1
        assert k["wind"][0] - 0.01 <= m["wind"]["strength"] <= k["wind"][1] + 0.01
        x, z = m["wind"]["dir"]
        assert x * x + z * z == pytest.approx(1, abs=0.01)
        w.advance(w.until_ms)


class Clock:
    def __init__(self, now):
        self.now = now

    def __call__(self):
        return self.now


@pytest.fixture
def clocked():
    clock = Clock(1_700_000_000.0)
    realm = Realm(HAELION)
    realm.utc = clock
    realm.env = Environment(realm, clock, "test")
    return realm, clock


def of_type(s, t):
    return [d for k, d in s.sent if k == t]


def test_enter_sends_time_and_weather(clocked):
    realm, clock = clocked
    s, p, _ = enter(realm)
    realm.env.enter(p)
    [t] = of_type(s, "world_time")
    assert t == {"t": round(time_of_day(clock.now, DAY), 6), "day_s": DAY, "server_ms": 1_700_000_000_000}
    [w] = of_type(s, "weather")
    assert w == realm.env.zones["valley"].message() and w["season"] == "spring" and w["until_ms"] > 1_700_000_000_000


def test_region_change_brings_the_new_zones_weather_and_instances_have_none(clocked):
    realm, _ = clocked
    s, p, _ = enter(realm)
    s.sent.clear()
    move_to(realm, p, "haelion", *poi("greenvale_crossroads"))
    assert [k for k, _ in s.sent if k in ("region_change", "world_time", "weather")] == ["region_change", "world_time", "weather"]
    assert of_type(s, "weather")[0]["zone"] == "hills" and of_type(s, "weather")[0]["season"] == "summer"
    s2, p2 = at_portal(realm, 2, level=60)
    s2.sent.clear()
    realm.dungeon_enter(p2, DUNGEON)
    assert [k for k, _ in s2.sent if k in ("region_change", "world_time", "weather")] == ["region_change", "world_time"]


def test_weather_changes_are_pushed_to_the_zone_only(clocked):
    realm, clock = clocked
    sg, pg, _ = enter(realm, 1)
    move_to(realm, pg, "haelion", *poi("greenvale_crossroads"))
    sc, pc, _ = enter(realm, 2)
    realm.env.enter(pc)
    sg.sent.clear()
    sc.sent.clear()
    tick(realm)
    assert not of_type(sg, "weather") and not of_type(sc, "weather")
    clock.now = max(wz.until_ms for wz in realm.env.zones.values()) / 1000
    tick(realm)
    got = of_type(sg, "weather")
    assert len(got) == 1 and got[0]["zone"] == "hills" and got[0] == realm.env.zones["hills"].message()
    assert [m["zone"] for m in of_type(sc, "weather")] == ["valley"]


def test_world_time_is_repeated_every_minute(clocked):
    realm, clock = clocked
    s, p, _ = enter(realm)
    s.sent.clear()
    tick(realm)
    assert len(of_type(s, "world_time")) == 1
    clock.now += 59
    tick(realm)
    assert len(of_type(s, "world_time")) == 1
    clock.now += 1
    tick(realm)
    [_, second] = of_type(s, "world_time")
    assert second["server_ms"] == round(clock.now * 1000) and second["t"] == round(time_of_day(clock.now, DAY), 6)


def frozen_realm(clock, **world):
    import dataclasses
    from types import MappingProxyType
    bal = MappingProxyType({**DATA.balance, "world": MappingProxyType({**DATA.balance["world"], **world})})
    realm = Realm(dataclasses.replace(DATA, balance=bal))
    realm.utc = clock
    realm.env = Environment(realm, clock, "test")
    return realm


def test_fixed_time_freezes_the_clock_at_dusk():
    clock = Clock(1_700_000_000.0)
    realm = frozen_realm(clock, fixed_time=0.85)
    s, p, _ = enter(realm)
    realm.env.enter(p)
    [t] = of_type(s, "world_time")
    assert t["t"] == 0.85 and t["day_s"] > 10 ** 8 and realm.env.phase() == "dusk"
    interpolated = t["t"] + (clock.now + 3600 - t["server_ms"] / 1000) / t["day_s"]
    assert interpolated == pytest.approx(0.85, abs=1e-5)
    clock.now += 5000
    assert realm.env.time_msg(clock.now)["t"] == 0.85 and realm.env.phase() == "dusk"


def test_weather_can_be_switched_off():
    clock = Clock(1_700_000_000.0)
    realm = frozen_realm(clock, weather_enabled=False)
    s, p, _ = enter(realm)
    realm.env.enter(p)
    move_to(realm, p, "haelion", *poi("greenvale_crossroads"))
    s.sent.clear()
    tick(realm)
    clock.now += 10 ** 6
    tick(realm)
    assert not realm.env.zones and not of_type(s, "weather") and p.wzone == ""
    assert of_type(s, "world_time")


def test_default_keeps_the_day_cycle_and_weather(clocked):
    realm, _ = clocked
    assert realm.env.fixed_time is None and realm.env.weather_on and realm.env.zones


def test_weather_data_validation(tmp_path):
    from haelion_server.data import DataError, load_game_data
    import json
    import shutil
    from test_data import REAL

    def broken(edit):
        d = tmp_path / f"d{len(list(tmp_path.iterdir()))}"
        shutil.copytree(REAL, d)
        w = json.loads((REAL / "weather.json").read_text())
        edit(w)
        (d / "weather.json").write_text(json.dumps(w))
        with pytest.raises(DataError):
            load_game_data(d)

    broken(lambda w: w["regions"]["haelion"]["areas"].update(nowhere="hills"))
    broken(lambda w: w["regions"]["haelion"].update(default="ghost"))
    broken(lambda w: w["regions"].pop("sample"))
    broken(lambda w: w["zones"]["hills"].update(season="monsoon"))
    broken(lambda w: w["kinds"]["rain"].update(duration_s=[0, 10]))
    broken(lambda w: w["seasons"]["winter"].update(snow=-1))
    broken(lambda w: w["zones"]["sample"].update(weights={k: 0 for k in KINDS}) or w["seasons"]["winter"].clear())
