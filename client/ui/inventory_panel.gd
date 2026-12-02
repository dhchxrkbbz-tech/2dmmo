class_name InventoryPanel
extends PanelContainer
## Inventory and equipment (toggle with I). Shows only server state; every action is a request
## and the view changes when the server's `inv`/`gold`/`stats` events arrive.

const COLUMNS := 6
const MSG_SECONDS := 3.0
const ERROR_WINDOW_MS := 2000

var _state: PlayerState
var _net: Node
var _bag_slots: Array = []
var _equip_slots := {}
var _trash: ItemSlot
var _gold: Label
var _msg: Label
var _msg_left := 0.0
var _confirm_row: HBoxContainer
var _confirm_label: Label
var _destroy_uid: Variant = null
var _last_send_ms := -ERROR_WINDOW_MS


func setup(state: PlayerState, net: Node) -> void:
	_state = state
	_net = net
	visible = false
	var root := VBoxContainer.new()
	add_child(root)
	var title := Label.new()
	title.text = "Inventory"
	title.add_theme_font_size_override("font_size", 18)
	root.add_child(title)
	var cols := HBoxContainer.new()
	cols.add_theme_constant_override("separation", 16)
	root.add_child(cols)
	cols.add_child(_build_equipment())
	cols.add_child(_build_bag())
	var foot := HBoxContainer.new()
	root.add_child(foot)
	_gold = Label.new()
	_gold.add_theme_color_override("font_color", Color("#E0C060"))
	_gold.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	foot.add_child(_gold)
	_trash = _make_slot({"kind": "trash"})
	foot.add_child(_trash)
	_confirm_row = HBoxContainer.new()
	_confirm_row.visible = false
	_confirm_label = Label.new()
	_confirm_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_confirm_row.add_child(_confirm_label)
	var yes := Button.new()
	yes.text = "Destroy"
	yes.pressed.connect(confirm_destroy)
	_confirm_row.add_child(yes)
	var no := Button.new()
	no.text = "Keep"
	no.pressed.connect(cancel_destroy)
	_confirm_row.add_child(no)
	root.add_child(_confirm_row)
	_msg = Label.new()
	_msg.add_theme_color_override("font_color", Color(1, 0.55, 0.45))
	root.add_child(_msg)
	set_anchors_and_offsets_preset(Control.PRESET_CENTER_RIGHT, Control.PRESET_MODE_MINSIZE, 16)
	state.inventory_changed.connect(_refresh)
	state.gold_changed.connect(_refresh_gold)
	state.stats_changed.connect(_refresh)
	net.on("error", _on_error)
	_refresh()
	_refresh_gold()


func _exit_tree() -> void:
	if _net != null:
		_net.off("error", _on_error)


func toggle() -> void:
	visible = not visible
	if not visible:
		cancel_destroy()


func show_message(text: String) -> void:
	_msg.text = text
	_msg_left = MSG_SECONDS


func _process(delta: float) -> void:
	if _msg_left > 0.0:
		_msg_left -= delta
		if _msg_left <= 0.0:
			_msg.text = ""


func equip_slot(slot: String) -> ItemSlot:
	return _equip_slots[slot]


func bag_slot(idx: int) -> ItemSlot:
	return _bag_slots[idx]


func trash_slot() -> ItemSlot:
	return _trash


## Drop handling shared by drag-and-drop and tests: `data` is the drag payload, `target` the slot ref.
func can_drop(data: Dictionary, target: Dictionary) -> bool:
	return not ItemInfo.plan_move(data.ref, target, data.item).is_empty()


func drop(data: Dictionary, target: Dictionary) -> void:
	var plan := ItemInfo.plan_move(data.ref, target, data.item)
	if plan.is_empty():
		return
	if plan.t == "drop_item":
		_ask_destroy(data.item)
	else:
		_send(plan)


## Double click: bag item -> equip, equipped item -> unequip.
func activate(slot_ref: Dictionary) -> void:
	if slot_ref.kind == "equip":
		var it: Dictionary = _equip_slots[slot_ref.slot].item
		drop({"ref": slot_ref, "item": it}, {"kind": "bag", "idx": 0})
	elif slot_ref.kind == "bag":
		var it: Dictionary = _bag_slots[int(slot_ref.idx)].item
		var slot := ItemInfo.slot_of(it)
		if slot != "":
			drop({"ref": slot_ref, "item": it}, {"kind": "equip", "slot": slot})


func confirm_destroy() -> void:
	if _destroy_uid != null:
		_send({"t": "drop_item", "d": {"uid": _destroy_uid}})
	cancel_destroy()


func cancel_destroy() -> void:
	_destroy_uid = null
	_confirm_row.visible = false


func _ask_destroy(it: Dictionary) -> void:
	_destroy_uid = int(it.uid)
	_confirm_label.text = "Destroy %s?" % ItemInfo.display_name(it)
	_confirm_row.visible = true


func _send(plan: Dictionary) -> void:
	_last_send_ms = Time.get_ticks_msec()
	_net.send(plan.t, plan.d)


func _on_error(d: Dictionary) -> void:
	if Time.get_ticks_msec() - _last_send_ms <= ERROR_WINDOW_MS:
		_last_send_ms = -ERROR_WINDOW_MS
		show_message(ErrorText.readable(str(d.get("code", "")), str(d.get("msg", ""))))


func _make_slot(slot_ref: Dictionary) -> ItemSlot:
	var s := ItemSlot.new(slot_ref)
	s.can_drop = can_drop
	s.drop = drop
	s.activate = activate
	return s


func _build_equipment() -> Control:
	var col := VBoxContainer.new()
	var head := Label.new()
	head.text = "Equipment"
	col.add_child(head)
	for slot in ItemInfo.SLOTS:
		var row := HBoxContainer.new()
		var s := _make_slot({"kind": "equip", "slot": slot})
		_equip_slots[slot] = s
		row.add_child(s)
		var n := Label.new()
		n.text = slot.capitalize()
		row.add_child(n)
		col.add_child(row)
	return col


func _build_bag() -> Control:
	var col := VBoxContainer.new()
	var head := Label.new()
	head.text = "Bag"
	col.add_child(head)
	var grid := GridContainer.new()
	grid.columns = COLUMNS
	col.add_child(grid)
	for i in PlayerState.BAG_SIZE:
		var s := _make_slot({"kind": "bag", "idx": i})
		_bag_slots.append(s)
		grid.add_child(s)
	return col


func _refresh_gold() -> void:
	_gold.text = "Gold: %d" % _state.gold


func _refresh() -> void:
	var items := GameData.items()
	var sets := GameData.sets()
	var bases := []
	for slot in _state.equip:
		bases.append(str(_state.equip[slot].get("base", "")))
	for i in PlayerState.BAG_SIZE:
		var it: Dictionary = _state.bag[i] if _state.bag[i] != null else {}
		_bag_slots[i].show_item(it, "", _tip(it, bases, items, sets), items)
	for slot in ItemInfo.SLOTS:
		var it: Dictionary = _state.equip.get(slot, {})
		_equip_slots[slot].show_item(it, slot.capitalize(), _tip(it, bases, items, sets), items)
	_trash.show_item({}, "Del", "", items)
	_trash.tooltip_text = "Drop a bag item here to destroy it."
	if _destroy_uid != null and _state.find_item(_destroy_uid).is_empty():
		cancel_destroy()


func _tip(it: Dictionary, bases: Array, items: Dictionary, sets: Dictionary) -> String:
	return "" if it.is_empty() else ItemInfo.tooltip_bbcode(it, _state.sets, bases, items, sets)
