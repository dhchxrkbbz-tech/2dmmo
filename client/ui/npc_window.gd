class_name NpcWindow
extends PanelContainer
## NPC dialog window (opened by `npc_dialog`): greeting, then tabs for quests, vendor buy,
## item services (sell/salvage/enhance), respec and (hooked in by the crafting UI) craft.
## Shows only server state; every action is a request and its result arrives as events.

signal refresh_requested  ## quest lists changed: ask the server for a fresh `npc_dialog`

const MSG_SECONDS := 3.0
const SERVICE_LABELS := {"sell": "Sell", "salvage": "Salvage", "enhance": "Enhance"}
const TAB_LABELS := {"quests": "Quests", "buy": "Buy", "respec": "Respec", "craft": "Craft"}
const QUEST_MARKS := {"turn_in": ["?", "#F0D060"], "available": ["!", "#F0D060"], "active": ["?", "#9A9A9A"]}
const READY_TEXT := {"turn_in": "complete", "available": "offer", "active": "progress"}

var npc_id := -1
var dialog := {}
var item: Dictionary = {}  ## item currently placed in the service slot
var item_where := ""  ## "bag" or "equip"
var tab := ""
var craft_hook := Callable()  ## set by the crafting UI: called with (npc_id, recipes) when the Craft tab opens

var _state: PlayerState
var _net: Node
var _quests: QuestState
var _title: Label
var _text: Label
var _tab_row: HBoxContainer
var _tab_buttons := {}
var _pages := {}
var _stock_rows: VBoxContainer
var _slot: ItemSlot
var _service_buttons := {}
var _result: Label
var _msg: Label
var _gold: Label
var _msg_left := 0.0
var _qty_spins := {}
var _quest_list: VBoxContainer
var _quest_detail: VBoxContainer
var _detail_id := ""
var _reward_pick: OptionButton


func setup(state: PlayerState, net: Node, quests: QuestState) -> void:
	_state = state
	_net = net
	_quests = quests
	visible = false
	custom_minimum_size = Vector2(360, 0)
	var box := VBoxContainer.new()
	add_child(box)
	var head := HBoxContainer.new()
	box.add_child(head)
	_title = Label.new()
	_title.add_theme_font_size_override("font_size", 18)
	_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	head.add_child(_title)
	var close_btn := Button.new()
	close_btn.text = "X"
	close_btn.pressed.connect(close)
	head.add_child(close_btn)
	_text = Label.new()
	_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_text.custom_minimum_size.x = 340
	box.add_child(_text)
	_gold = Label.new()
	_gold.add_theme_color_override("font_color", Color("#E0C060"))
	box.add_child(_gold)
	_tab_row = HBoxContainer.new()
	box.add_child(_tab_row)
	_build_quest_page(box)
	_build_buy_page(box)
	_build_item_page(box)
	_build_respec_page(box)
	_page(box, "craft")
	_msg = Label.new()
	_msg.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_msg.add_theme_color_override("font_color", Color(1, 0.55, 0.45))
	box.add_child(_msg)
	set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP, Control.PRESET_MODE_MINSIZE, 24)
	state.inventory_changed.connect(_on_inventory)
	state.gold_changed.connect(_refresh_gold)
	state.enhance_done.connect(_on_enhance)
	quests.status_changed.connect(_on_quest_status)


## Shows a parsed `npc_dialog` (NpcDialog.parse); a refresh of the open NPC keeps its tab.
func open(parsed: Dictionary) -> void:
	var same := is_open() and int(parsed.id) == npc_id
	dialog = parsed
	npc_id = int(parsed.id)
	_title.text = str(parsed.name)
	_text.text = str(parsed.dialog)
	var offered := NpcDialog.services(parsed.roles)
	var item_services := offered.filter(func(s: String) -> bool: return s in NpcDialog.ITEM_SERVICES)
	for s in _service_buttons:
		_service_buttons[s].visible = item_services.has(s)
	_build_stock(parsed.stock)
	_build_quest_list()
	_build_tabs(NpcDialog.tabs(parsed, craft_hook.is_valid()), same)
	if not same:
		clear_item()
		_msg.text = ""
	_refresh_gold()
	visible = true


func close() -> void:
	visible = false
	npc_id = -1
	_detail_id = ""
	clear_item()


func is_open() -> bool:
	return visible and npc_id >= 0


func has_item_services() -> bool:
	return is_open() and _tab_buttons.has("item")


func services() -> Array:
	return NpcDialog.services(dialog.get("roles", [])) if is_open() else []


## Container of the Craft tab, for the crafting UI to fill.
func craft_page() -> VBoxContainer:
	return _pages["craft"]


func select_tab(id: String) -> void:
	if not _tab_buttons.has(id):
		return
	tab = id
	_tab_buttons[id].button_pressed = true
	for k in _pages:
		_pages[k].visible = k == id
	if id == "craft" and craft_hook.is_valid():
		craft_hook.call(npc_id, dialog.recipes)


## Places `it` (from "bag" or "equip") into the service slot.
func set_item(it: Dictionary, where: String) -> void:
	item = it
	item_where = where
	_result.text = ""
	_refresh_item()


func clear_item() -> void:
	item = {}
	item_where = ""
	_result.text = ""
	_refresh_item()


## Pick hook for the inventory panel's double click: true when the item went into the slot.
func pick(it: Dictionary, where: String) -> bool:
	if not has_item_services():
		return false
	select_tab("item")
	set_item(it, where)
	return true


func use_item_service(service: String) -> void:
	if not services().has(service) or not NpcDialog.accepts(service, item, item_where):
		return
	_result.text = ""
	_send(service, {"uid": int(item.uid)})


func buy(index: int, qty: int = 1) -> void:
	var d := {"npc": npc_id, "index": index}
	if qty > 1:
		d["qty"] = qty
	_send("buy", d)


func respec() -> void:
	_send("respec", {})


func show_message(text: String) -> void:
	_msg.text = text
	_msg_left = MSG_SECONDS


func result_text() -> String:
	return _result.text


func _process(delta: float) -> void:
	if _msg_left > 0.0:
		_msg_left -= delta
		if _msg_left <= 0.0:
			_msg.text = ""


func _send(t: String, d: Dictionary) -> void:
	_net.request_errors(t, d, func(e: Dictionary) -> void:
		show_message(ErrorText.readable(str(e.get("code", "")), str(e.get("msg", "")))))


func _droppable(data: Dictionary) -> bool:
	return has_item_services() and data.has("item") and not data.item.is_empty() and str(data.ref.get("kind", "")) in ["bag", "equip"]


func _refresh_gold() -> void:
	_gold.text = "Gold: %d" % _state.gold


func _refresh_item() -> void:
	var items := GameData.items()
	_slot.show_item(item, "Item", "" if item.is_empty() else ItemInfo.tooltip_bbcode(item, _state.sets, [], items, GameData.sets()), items)
	for s in _service_buttons:
		_service_buttons[s].disabled = not NpcDialog.accepts(s, item, item_where)


func _on_inventory() -> void:
	if item.is_empty():
		return
	var fresh := _state.find_item(item.uid)
	if fresh.is_empty():
		clear_item()
	else:
		item = fresh
		item_where = "bag" if _state.bag.has(fresh) else "equip"
		_refresh_item()


func _on_enhance(uid: String, ok: bool, level: int) -> void:
	if item.is_empty() or int(item.uid) != int(uid.to_float()):
		return
	_result.text = "Enhanced to +%d!" % level if ok else "The enhancement failed."
	_result.add_theme_color_override("font_color", Color(0.5, 1.0, 0.55) if ok else Color(1.0, 0.45, 0.4))


func _build_stock(stock: Array) -> void:
	for c in _stock_rows.get_children():
		c.queue_free()
	_qty_spins.clear()
	var items := GameData.items()
	for i in stock.size():
		var entry: Dictionary = stock[i]
		var it := NpcDialog.stock_item(entry)
		var row := HBoxContainer.new()
		var slot := ItemSlot.new({"kind": "stock", "idx": i})
		slot.show_item(it, "", ItemInfo.tooltip_bbcode(it, [], [], items, GameData.sets()), items)
		row.add_child(slot)
		var name_l := Label.new()
		name_l.text = "%s\n%d g" % [ItemInfo.display_name(it), int(entry.price)]
		name_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		name_l.add_theme_color_override("font_color", ItemInfo.rarity_color(str(entry.rarity)))
		row.add_child(name_l)
		if str(ItemInfo.base_of(it).get("kind", "")) == "material":
			var spin := SpinBox.new()
			spin.min_value = 1
			spin.max_value = 99
			spin.value = 1
			row.add_child(spin)
			_qty_spins[i] = spin
		var b := Button.new()
		b.text = "Buy"
		b.pressed.connect(_on_buy_pressed.bind(i))
		row.add_child(b)
		_stock_rows.add_child(row)


func _on_buy_pressed(index: int) -> void:
	buy(index, int(_qty_spins[index].value) if _qty_spins.has(index) else 1)


func accept_quest(id: String) -> void:
	_send("quest_accept", {"quest": id})


func turn_in_quest(id: String, choice: int = -1) -> void:
	var d := {"quest": id}
	if choice >= 0:
		d["choice"] = choice
	_send("quest_turn_in", d)


func _build_tabs(ids: Array, keep: bool) -> void:
	for c in _tab_row.get_children():
		c.queue_free()
	_tab_buttons.clear()
	var group := ButtonGroup.new()
	for id in ids:
		var b := Button.new()
		b.toggle_mode = true
		b.button_group = group
		b.text = _tab_label(id)
		b.pressed.connect(select_tab.bind(id))
		_tab_row.add_child(b)
		_tab_buttons[id] = b
	_tab_row.visible = ids.size() > 1
	for k in _pages:
		_pages[k].visible = false
	var want: String = tab if keep and ids.has(tab) else (ids[0] if not ids.is_empty() else "")
	tab = ""
	select_tab(want)


func _tab_label(id: String) -> String:
	if id != "item":
		return TAB_LABELS[id]
	var names := []
	for s in NpcDialog.services(dialog.roles):
		if SERVICE_LABELS.has(s):
			names.append(SERVICE_LABELS[s])
	return "/".join(names)


func _page(box: VBoxContainer, id: String) -> VBoxContainer:
	var p := VBoxContainer.new()
	p.visible = false
	box.add_child(p)
	_pages[id] = p
	return p


func _build_buy_page(box: VBoxContainer) -> void:
	var page := _page(box, "buy")
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(0, 220)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	page.add_child(scroll)
	_stock_rows = VBoxContainer.new()
	_stock_rows.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(_stock_rows)


func _build_item_page(box: VBoxContainer) -> void:
	var page := _page(box, "item")
	var hint := Label.new()
	hint.text = "Drag an item here, or double-click it in your bag."
	hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	page.add_child(hint)
	var row := HBoxContainer.new()
	page.add_child(row)
	_slot = ItemSlot.new({"kind": "npc"})
	_slot.can_drop = func(data: Dictionary, _ref: Dictionary) -> bool: return _droppable(data)
	_slot.drop = func(data: Dictionary, _ref: Dictionary) -> void: set_item(data.item, str(data.ref.kind))
	row.add_child(_slot)
	for s in NpcDialog.ITEM_SERVICES:
		var b := Button.new()
		b.text = SERVICE_LABELS[s]
		b.pressed.connect(use_item_service.bind(s))
		row.add_child(b)
		_service_buttons[s] = b
	_result = Label.new()
	_result.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	page.add_child(_result)


func _build_respec_page(box: VBoxContainer) -> void:
	var rb := Button.new()
	rb.text = "Respec attributes"
	rb.tooltip_text = "Refunds every allocated attribute point."
	rb.pressed.connect(respec)
	_page(box, "respec").add_child(rb)


func _build_quest_page(box: VBoxContainer) -> void:
	var page := _page(box, "quests")
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(0, 240)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	page.add_child(scroll)
	var inner := VBoxContainer.new()
	inner.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(inner)
	_quest_list = VBoxContainer.new()
	inner.add_child(_quest_list)
	_quest_detail = VBoxContainer.new()
	_quest_detail.visible = false
	inner.add_child(_quest_detail)


func _build_quest_list() -> void:
	_detail_id = ""
	_quest_detail.visible = false
	_quest_list.visible = true
	for c in _quest_list.get_children():
		c.queue_free()
	for kind in ["turn_in", "available", "active"]:
		for id in dialog.quests[kind]:
			if not _quests.data.get(id) is Dictionary:
				continue
			var mark: Array = QUEST_MARKS[kind]
			var b := Button.new()
			b.text = "%s  %s" % [mark[0], _quests.data[id].name]
			b.alignment = HORIZONTAL_ALIGNMENT_LEFT
			b.add_theme_color_override("font_color", Color(mark[1]))
			b.add_theme_color_override("font_hover_color", Color(mark[1]))
			b.pressed.connect(show_quest.bind(id, kind))
			_quest_list.add_child(b)


## Detail view of quest `id` offered as `kind` ("available", "turn_in" or "active").
func show_quest(id: String, kind: String) -> void:
	var q: Dictionary = _quests.data[id]
	_detail_id = id
	_quest_list.visible = false
	_quest_detail.visible = true
	for c in _quest_detail.get_children():
		c.queue_free()
	_reward_pick = null
	_quest_detail.add_child(_wrapped(str(q.name), 16))
	_quest_detail.add_child(_wrapped(str(q.dialog.get(READY_TEXT[kind], "")), 14))
	_quest_detail.add_child(_wrapped("Objectives", 14, Color("#F0DDA0")))
	var objs: Array = q.objectives
	for i in objs.size():
		_quest_detail.add_child(_wrapped("- " + QuestState.objective_text(objs[i], _quests.progress_of(id, i)), 14))
	_quest_detail.add_child(_wrapped("Rewards", 14, Color("#F0DDA0")))
	for r in QuestState.reward_lines(q.rewards):
		_quest_detail.add_child(_reward_label(r))
	var choices := QuestState.choice_lines(q.rewards)
	if not choices.is_empty() and kind != "active":
		_quest_detail.add_child(_wrapped("Choose one:", 14))
		_reward_pick = OptionButton.new()
		_reward_pick.add_item("Select a reward...")
		for c in choices:
			_reward_pick.add_item(str(c.text))
		_reward_pick.item_selected.connect(func(_i: int) -> void: _refresh_quest_buttons(kind))
		_quest_detail.add_child(_reward_pick)
	var row := HBoxContainer.new()
	_quest_detail.add_child(row)
	var back := Button.new()
	back.text = "Back"
	back.pressed.connect(_build_quest_list)
	row.add_child(back)
	if kind != "active":
		var act := Button.new()
		act.name = "Act"
		act.text = "Accept" if kind == "available" else "Complete"
		act.pressed.connect(_on_quest_action.bind(id, kind))
		row.add_child(act)
	_refresh_quest_buttons(kind)


func _refresh_quest_buttons(kind: String) -> void:
	var act := _quest_detail.find_child("Act", true, false) as Button
	if act != null and kind == "turn_in":
		act.disabled = _reward_pick != null and _reward_pick.selected <= 0


func _on_quest_action(id: String, kind: String) -> void:
	if kind == "available":
		accept_quest(id)
	else:
		turn_in_quest(id, _reward_pick.selected - 1 if _reward_pick != null else -1)


func _on_quest_status(_id: String, _status: String) -> void:
	if is_open() and tab == "quests":
		refresh_requested.emit()


func _wrapped(text: String, size: int, color: Color = Color.WHITE) -> Label:
	var l := Label.new()
	l.text = text
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.custom_minimum_size.x = 320
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	return l


func _reward_label(r: Dictionary) -> Label:
	return _wrapped("- " + str(r.text), 14, ItemInfo.rarity_color(str(r.rarity)) if r.has("rarity") else Color.WHITE)
