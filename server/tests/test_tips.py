import json
from pathlib import Path

TIPS = Path(__file__).resolve().parents[2] / "shared" / "data" / "tips.json"
TRIGGERS = {
    "first_login", "first_combat", "first_loot", "first_level_up",
    "first_npc", "first_quest", "first_dungeon", "first_party", "first_death",
}


def _tips():
    return json.loads(TIPS.read_text(encoding="utf-8"))["tips"]


def test_tip_shape_and_length():
    for t in _tips():
        assert set(t) == {"id", "trigger", "text"}
        assert t["trigger"] in TRIGGERS
        assert 0 < len(t["text"]) <= 140, t["id"]


def test_no_tip_mentions_the_removed_controls():
    for t in _tips():
        low = t["text"].lower()
        assert not any(w in low for w in ("mouse button", "telegraph", "dodges", "dodge out", " q,", "invulnerable")), t["id"]


def test_tip_ids_unique_and_triggers_covered():
    tips = _tips()
    ids = [t["id"] for t in tips]
    assert len(ids) == len(set(ids))
    for trig in TRIGGERS:
        assert 1 <= sum(t["trigger"] == trig for t in tips) <= 2, trig
