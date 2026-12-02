class_name NpcPanel
extends PanelContainer
## Temporary NPC services panel (opened by `npc_dialog`): vendor buy/sell, salvage, enhance, respec.
## Shows only server state; every action is a request and its result arrives as events.

const MSG_SECONDS := 3.0
const SERVICE_LABELS := {"sell": "Sell", "salvage": "Salvage", "enhance": "Enhance"}

var npc_id := -1
var dialog := {}
var item: Dictionary = {}  ## item currently placed in the service slot
var item_where := ""  ## "bag" or "equip"

var _state: PlayerState
var _net: Node
var _title: Label
var _text: Label
var _stock_box: VBoxContainer
var _stock_rows: VBoxContainer
var _item_box: VBoxContainer
var _slot: ItemSlot
var _service_buttons := {}
var _respec_box: VBoxContainer
var _result: Label
var _msg: Label
var _gold: Label
var _msg_left := 0.0
var _qty_spins := {}


func setup(state: PlayerState, net: Node) -> void:
	_state = state
	_net = net
	visible = false
	custom_minimum_size = Vector2(340, 0)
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
	_text.custom_minimum_size.x = 320
	box.add_child(_text)
	_gold = Label.new()
	_gold.add_theme_color_override("font_color", Color("#E0C060"))
	box.add_child(_gold)
	_stock_box = VBoxContainer.new()
	box.add_child(_stock_box)
	var stock_head := Label.new()
	stock_head.text = "For sale"
	_stock_box.add_child(stock_head)
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(0, 220)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_stock_box.add_child(scroll)
	_stock_rows = VBoxContainer.new()
	_stock_rows.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(_stock_rows)
	_item_box = VBoxContainer.new()
	box.add_child(_item_box)
	var hint := Label.new()
	hint.text = "Drag an item here, or double-click it in your bag."
	hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_item_box.add_child(hint)
	var row := HBoxContainer.new()
	_item_box.add_child(row)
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
	_item_box.add_child(_result)
	_respec_box = VBoxContainer.new()
	box.add_child(_respec_box)
	var rb := Button.new()
	rb.text = "Respec attributes"
	rb.tooltip_text = "Refunds every allocated attribute point."
	rb.pressed.connect(respec)
	_respec_box.add_child(rb)
	_msg = Label.new()
	_msg.add_theme_color_override("font_color", Color(1, 0.55, 0.45))
	box.add_child(_msg)
	set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP, Control.PRESET_MODE_MINSIZE, 24)
	state.inventory_changed.connect(_on_inventory)
	state.gold_changed.connect(_refresh_gold)
	state.enhance_done.connect(_on_enhance)


## Shows the services of a parsed `npc_dialog` (NpcDialog.parse).
func open(parsed: Dictionary) -> void:
	dialog = parsed
	npc_id = int(parsed.id)
	var offered := NpcDialog.services(parsed.roles)
	_title.text = str(parsed.name)
	_text.text = str(parsed.dialog)
	_stock_box.visible = offered.has("buy") and not parsed.stock.is_empty()
	_build_stock(parsed.stock)
	var item_services := offered.filter(func(s: String) -> bool: return s in NpcDialog.ITEM_SERVICES)
	_item_box.visible = not item_services.is_empty()
	for s in _service_buttons:
		_service_buttons[s].visible = item_services.has(s)
	_respec_box.visible = offered.has("respec")
	clear_item()
	_msg.text = ""
	_refresh_gold()
	visible = true


func close() -> void:
	visible = false
	npc_id = -1
	clear_item()


func is_open() -> bool:
	return visible and npc_id >= 0


func has_item_services() -> bool:
	return is_open() and _item_box.visible


func services() -> Array:
	return NpcDialog.services(dialog.get("roles", [])) if is_open() else []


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
