from typing import Any

from ..data import ATTRS, GameData


def attributes(data: GameData, class_id: str, level: int) -> dict[str, int]:
    cls = data.classes[class_id]
    auto = data.balance["growth"]["auto_points_per_level"]
    return {
        a: round(cls["base_attributes"][a] + (level - 1) * auto * cls["growth_weights"][a]) for a in ATTRS
    }


def derived(data: GameData, class_id: str, attrs: dict[str, int]) -> dict[str, float]:
    main = attrs[data.classes[class_id]["attack_attribute"]]
    out: dict[str, float] = {}
    for name, coeffs in data.balance["derived"].items():
        v = coeffs["base"] + coeffs.get("main", 0) * main
        v += sum(coeffs.get(a, 0) * attrs[a] for a in ATTRS)
        out[name] = round(v, 4)
    out["hp"] = round(out["hp"])
    return out


def char_state(data: GameData, char: dict[str, Any], entity: Any) -> dict[str, Any]:
    attrs = attributes(data, char["class"], char["level"])
    return {
        "id": char["id"], "name": char["name"], "class": char["class"], "level": char["level"],
        "hp": entity.hp, "hp_max": entity.hp_max, "pos": [entity.x, entity.z], "yaw": entity.yaw,
        "attributes": attrs, "derived": derived(data, char["class"], attrs),
        "abilities": list(data.classes[char["class"]]["abilities"]),
    }
