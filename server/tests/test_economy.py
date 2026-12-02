import sys
from pathlib import Path

import pytest

from conftest import DATA

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import economy  # noqa: E402

CLASSES = list(DATA.classes)
RESULT = {c: economy.economy(DATA, c) for c in CLASSES}


@pytest.mark.parametrize("cls", CLASSES)
def test_a_solo_player_affords_the_plan_by_level_20_without_hoarding_more_than_three_times_its_cost(cls):
    e = RESULT[cls]
    assert 1.0 <= e["ratio"] <= 3.0, e
    assert e["missing"] == {}, e["missing"]


@pytest.mark.parametrize("cls", CLASSES)
def test_the_plan_is_still_affordable_before_the_last_level(cls):
    e = RESULT[cls]
    assert e["by_level"][19] >= 0.6 * e["sinks"], e


def test_plan_is_main_gear_to_plus_five_and_a_few_recipes():
    needs = economy.plan_needs(DATA)
    assert economy.ENHANCE_TO == 5 and economy.ENHANCE_SLOTS >= 4 and len(economy.CRAFT_PLAN) >= 3
    assert needs["craft"] > 0 and needs["enhance"] > 2 * needs["craft"]


def test_enhancing_to_plus_five_costs_more_than_the_expected_attempts_of_the_listed_gold():
    steps = DATA.balance["enhance"]["levels"][:5]
    assert economy.enhance_cost(DATA)["gold"] > sum(s["gold"] for s in steps)
