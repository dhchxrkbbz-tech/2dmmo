class_name ItemInfo
extends RefCounted
## Pure item presentation helpers: rarity colors, stat formatting, tooltip text, drop-to-message mapping.

const SLOTS := ["weapon", "offhand", "helmet", "chest", "gloves", "boots", "ring"]
const COLORS := {
	"common": Color("#C8C8C8"),
	"rare": Color("#3D7EDB"),
	"epic": Color("#9B4FD6"),
	"legendary": Color("#E08A1E"),
}
const GLYPHS := {
	"sword": "Swd", "bow": "Bow", "mace": "Mce", "staff": "Stf", "shield": "Shd", "quiver": "Qvr",
	"tome": "Tme", "helmet": "Hlm", "chest": "Cst", "gloves": "Glv", "boots": "Bts", "ring": "Rng",
}
const STAT_NAMES := {
	"attack": "Attack", "defense": "Defense", "crit": "Crit chance", "atk_speed": "Attack speed",
	"hp": "Health", "resist": "Resist", "str": "Strength", "dex": "Dexterity", "int": "Intellect", "vit": "Vitality",
}
const PERCENT_STATS := ["crit", "atk_speed"]
const ENHANCE_BONUS := 0.05
const BONUS_COLOR := "7FB5FF"
const SET_ACTIVE := "6FD16F"
const SET_IDLE := "808080"
const SET_NAME := "E0C060"


static func _items(items: Dictionary) -> Dictionary:
	return items if not items.is_empty() else GameData.items()


static func base_of(item: Dictionary, items: Dictionary = {}) -> Dictionary:
	return _items(items).get("bases", {}).get(str(item.get("base", "")), {})


static func rarity_color(rarity: String) -> Color:
	return COLORS.get(rarity, COLORS.common)


static func slot_of(item: Dictionary, items: Dictionary = {}) -> String:
	return str(base_of(item, items).get("slot", ""))


static func glyph(item: Dictionary, items: Dictionary = {}) -> String:
	return GLYPHS.get(str(base_of(item, items).get("type", "")), "?")


static func icon_path(item: Dictionary) -> String:
	return "res://assets/generated/icons/%s.png" % str(item.get("base", ""))


static func display_name(item: Dictionary) -> String:
	var parts := str(item.get("base", "")).split("_")
	var n := " ".join(parts).to_upper()
	n = parts[0].capitalize() + n.substr(parts[0].length())
	var e := int(item.get("enhance", 0))
	return "%s +%d" % [n, e] if e > 0 else n


static func format_number(v: float) -> String:
	return str(int(roundf(v))) if is_equal_approx(v, roundf(v)) else ("%.1f" % v)


static func format_stat(stat: String, value: float) -> String:
	var label: String = STAT_NAMES.get(stat, stat.capitalize())
	if stat in PERCENT_STATS:
		return "%s%s%% %s" % ["+" if value >= 0 else "", format_number(snappedf(value * 100.0, 0.1)), label]
	return "%s%s %s" % ["+" if value >= 0 else "", format_number(snappedf(value, 0.1)), label]


## Base stat lines, scaled by the enhance level (+5% per level on base stats only).
static func base_stat_lines(item: Dictionary, items: Dictionary = {}) -> Array:
	var out := []
	var mult := 1.0 + ENHANCE_BONUS * int(item.get("enhance", 0))
	var stats: Dictionary = base_of(item, items).get("stats", {})
	for s in stats:
		out.append(format_stat(s, float(stats[s]) * mult))
	return out


static func affix_lines(item: Dictionary) -> Array:
	var out := []
	for a in item.get("affixes", []):
		out.append(format_stat(str(a[0]), float(a[1])))
	return out


static func set_id_of(item: Dictionary, sets: Dictionary) -> String:
	for id in sets:
		if sets[id] is Dictionary and str(item.get("base", "")) in sets[id].get("pieces", []):
			return id
	return ""


## BBCode lines for the set block: header with progress, pieces (owned highlighted), thresholds.
static func set_lines(item: Dictionary, sets: Dictionary, state_sets: Array, equipped_bases: Array) -> Array:
	var id := set_id_of(item, sets)
	if id == "":
		return []
	var def: Dictionary = sets[id]
	var count := 0
	var active := []
	for s in state_sets:
		if str(s.get("id", "")) == id:
			count = int(s.get("count", 0))
			active = s.get("active", [])
	var pieces: Array = def.get("pieces", [])
	var out := ["[color=#%s]%s (%d/%d)[/color]" % [SET_NAME, def.get("name", id), count, pieces.size()]]
	for p in pieces:
		var col := SET_ACTIVE if p in equipped_bases else SET_IDLE
		out.append("[color=#%s]  %s[/color]" % [col, display_name({"base": p})])
	var bonuses: Dictionary = def.get("bonuses", {})
	var keys := bonuses.keys()
	keys.sort_custom(func(a: Variant, b: Variant) -> bool: return int(a) < int(b))
	for k in keys:
		var parts := []
		for s in bonuses[k]:
			parts.append(format_stat(s, float(bonuses[k][s])))
		var col := SET_ACTIVE if int(k) in active else SET_IDLE
		out.append("[color=#%s](%s) %s[/color]" % [col, k, ", ".join(parts)])
	return out


static func tooltip_bbcode(item: Dictionary, state_sets: Array = [], equipped_bases: Array = [], items: Dictionary = {}, sets: Dictionary = {}) -> String:
	var data := _items(items)
	var base := base_of(item, data)
	var rarity := str(item.get("rarity", "common"))
	var lines := []
	lines.append("[b][color=#%s]%s[/color][/b]" % [rarity_color(rarity).to_html(false), display_name(item)])
	var kind := "%s %s" % [rarity.capitalize(), str(base.get("type", "")).capitalize()]
	var slot := str(base.get("slot", ""))
	lines.append("[color=#%s]%s%s[/color]" % [rarity_color(rarity).to_html(false), kind, " (%s)" % slot.capitalize() if slot != "" else ""])
	var req := "Item level %d" % int(item.get("ilvl", 0))
	if base.has("req_level"):
		req += "  |  Requires level %d" % int(base.req_level)
	lines.append(req)
	var cls := str(data.get("types", {}).get(str(base.get("type", "")), {}).get("class", ""))
	if cls != "":
		lines.append("Class: %s" % cls.capitalize())
	lines.append_array(base_stat_lines(item, data))
	for l in affix_lines(item):
		lines.append("[color=#%s]%s[/color]" % [BONUS_COLOR, l])
	if bool(item.get("bound", false)):
		lines.append("[color=#%s]Bound[/color]" % SET_IDLE)
	if int(item.get("qty", 1)) > 1:
		lines.append("Quantity: %d" % int(item.qty))
	var set_data := sets if not sets.is_empty() else GameData.sets()
	var set_block := set_lines(item, set_data, state_sets, equipped_bases)
	if not set_block.is_empty():
		lines.append("")
		lines.append_array(set_block)
	return "\n".join(lines)


## Message for dragging `item` from `from` onto `to`; refs are {kind:"bag",idx}, {kind:"equip",slot} or {kind:"trash"}.
## Returns {t, d} or {} when the drop is not meaningful. The trash target yields a drop_item plan the UI confirms first.
static func plan_move(from: Dictionary, to: Dictionary, item: Dictionary, items: Dictionary = {}) -> Dictionary:
	if not item.has("uid"):
		return {}
	var uid := int(item.uid)
	var fk := str(from.get("kind", ""))
	match str(to.get("kind", "")):
		"bag":
			if fk == "bag" and int(from.idx) != int(to.idx):
				return {"t": "move_item", "d": {"uid": uid, "to": int(to.idx)}}
			if fk == "equip":
				return {"t": "unequip", "d": {"slot": str(from.slot)}}
		"equip":
			if fk == "bag" and slot_of(item, items) == str(to.slot):
				return {"t": "equip", "d": {"uid": uid}}
		"trash":
			if fk == "bag":
				return {"t": "drop_item", "d": {"uid": uid}}
	return {}
