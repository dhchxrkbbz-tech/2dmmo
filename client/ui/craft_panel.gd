class_name CraftPanel
extends VBoxContainer
## Craft tab of the NPC window: the crafter's recipes with have/need materials, gold cost and a Craft button.
## Availability is a hint only; the server validates `craft` and its result arrives as inv/gold/craft events.

const MISSING := Color(1.0, 0.45, 0.4)
const ENOUGH := Color(0.75, 0.95, 0.75)
const GOLD := Color("#E0C060")
const OK_COLOR := Color(0.5, 1.0, 0.55)

var _state: PlayerState
var _net: Node
var _on_error: Callable
var _npc_id := -1
var _recipes: Array = []
var _rows: VBoxContainer
var _result: Label
var _qty := {}  ## recipe id -> SpinBox
var _buttons := {}  ## recipe id -> Button
var _mats := {}  ## recipe id -> RichTextLabel


## `on_error(text)` receives readable server errors.
func setup(state: PlayerState, net: Node, on_error: Callable) -> void:
	_state = state
	_net = net
	_on_error = on_error
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(0, 260)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	add_child(scroll)
	_rows = VBoxContainer.new()
	_rows.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(_rows)
	_result = Label.new()
	_result.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(_result)
	state.inventory_changed.connect(_refresh)
	state.gold_changed.connect(_refresh)
	state.level_changed.connect(func(_l: int) -> void: _refresh())
	state.craft_done.connect(_on_craft_done)


## Hook for NpcWindow.craft_hook: lists the recipes of crafter `npc_id`.
func show_recipes(npc_id: int, ids: Array) -> void:
	_npc_id = npc_id
	_recipes = Crafting.offered(ids, GameData.recipes())
	_result.text = ""
	_build()


func craft(recipe_id: String) -> void:
	var d := {"recipe": recipe_id}
	var qty := _qty_of(recipe_id)
	if qty > 1:
		d["qty"] = qty
	_result.text = ""
	_net.request_errors("craft", d, func(e: Dictionary) -> void:
		_on_error.call(ErrorText.readable(str(e.get("code", "")), str(e.get("msg", "")))))


func result_text() -> String:
	return _result.text


func can_craft(recipe_id: String) -> bool:
	return _buttons.has(recipe_id) and not _buttons[recipe_id].disabled


func _qty_of(recipe_id: String) -> int:
	return int(_qty[recipe_id].value) if _qty.has(recipe_id) else 1


func _build() -> void:
	for c in _rows.get_children():
		c.queue_free()
	_qty.clear()
	_buttons.clear()
	_mats.clear()
	var items := GameData.items()
	for r in _recipes:
		var row := HBoxContainer.new()
		var slot := ItemSlot.new({"kind": "recipe"})
		var res := Crafting.result_item(r)
		slot.show_item(res, "", ItemInfo.tooltip_bbcode(res, [], [], items, GameData.sets()), items)
		row.add_child(slot)
		var info := VBoxContainer.new()
		info.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var name_l := Label.new()
		name_l.text = str(r.name)
		name_l.add_theme_color_override("font_color", ItemInfo.rarity_color(str(res.rarity)))
		info.add_child(name_l)
		var mats := RichTextLabel.new()
		mats.bbcode_enabled = true
		mats.fit_content = true
		mats.mouse_filter = Control.MOUSE_FILTER_IGNORE
		info.add_child(mats)
		_mats[r.id] = mats
		row.add_child(info)
		var side := VBoxContainer.new()
		if Crafting.is_bulk(r, items):
			var spin := SpinBox.new()
			spin.min_value = 1
			spin.max_value = Crafting.MAX_QTY
			spin.value = 1
			spin.value_changed.connect(func(_v: float) -> void: _refresh())
			side.add_child(spin)
			_qty[r.id] = spin
		var b := Button.new()
		b.text = "Craft"
		b.pressed.connect(craft.bind(str(r.id)))
		side.add_child(b)
		_buttons[r.id] = b
		row.add_child(side)
		_rows.add_child(row)
	_refresh()


func _refresh() -> void:
	var bases: Dictionary = GameData.items().get("bases", {})
	for r in _recipes:
		if not _mats.has(r.id):
			continue
		var qty := _qty_of(str(r.id))
		var lines := []
		for m in Crafting.materials(r, _state.bag, qty):
			var col: Color = ENOUGH if m.have >= m.need else MISSING
			lines.append("[color=#%s]%s %d/%d[/color]" % [col.to_html(false), bases.get(m.base, {}).get("name", m.base), m.have, m.need])
		var gold := int(r.get("gold", 0)) * qty
		if gold > 0:
			var col: Color = GOLD if _state.gold >= gold else MISSING
			lines.append("[color=#%s]%d gold[/color]" % [col.to_html(false), gold])
		var lvl_ok := _state.level >= int(r.get("level", 1))
		if not lvl_ok:
			lines.append("[color=#%s]Requires level %d[/color]" % [MISSING.to_html(false), int(r.level)])
		_mats[r.id].text = "\n".join(lines)
		var av := Crafting.availability(r, _state.bag, _state.gold, _state.level, qty)
		_buttons[r.id].disabled = not av.ok
		_buttons[r.id].tooltip_text = av.reason


func _on_craft_done(recipe: String, _uids: Array) -> void:
	var r: Dictionary = GameData.recipes().get(recipe, {})
	_result.text = "Crafted: %s" % str(r.get("name", recipe))
	_result.add_theme_color_override("font_color", OK_COLOR)
