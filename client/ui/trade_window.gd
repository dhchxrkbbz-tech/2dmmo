class_name TradeWindow
extends PanelContainer
## Two-column trade window: your offer (click or drag bag items in, click to remove, gold field)
## and the partner's offer, Lock / Confirm / Cancel. Opens and closes with the `trade` pushes.

const BAG_COLS := 10
const GOLD_DEBOUNCE := 0.5
const ERRORS := {
	"TOO_FAR": "You are too far away to trade.",
	"BUSY": "That player is busy.",
	"IN_COMBAT": "You cannot trade while in combat.",
	"PLAYER_OFFLINE": "That player is not online.",
	"ITEM_BOUND": "Bound and quest items cannot be traded.",
	"NOT_ENOUGH_GOLD": "Not enough gold.",
	"INVITE_EXPIRED": "The trade request has expired.",
	"NOT_IN_TRADE": "You are not trading.",
	"INVALID_INPUT": "That offer is not valid.",
}

var trade := TradeState.new()
var toast: Callable  ## (text) -> void
var _state: PlayerState
var _net: Node
var _title: Label
var _mine_slots: Array[ItemSlot] = []
var _their_slots: Array[ItemSlot] = []
var _bag_slots: Array[ItemSlot] = []
var _gold: SpinBox
var _their_gold: Label
var _mine_status: Label
var _their_status: Label
var _lock: Button
var _confirm: Button
var _gold_timer: Timer
var _syncing := false


func setup(state: PlayerState, net: Node) -> void:
	_state = state
	_net = net
	visible = false
	mouse_filter = Control.MOUSE_FILTER_STOP
	var box := VBoxContainer.new()
	add_child(box)
	_title = Label.new()
	_title.add_theme_font_size_override("font_size", 18)
	box.add_child(_title)
	var cols := HBoxContainer.new()
	cols.add_theme_constant_override("separation", 24)
	box.add_child(cols)
	var mine_col := _column(cols, "You offer", _mine_slots, "trade_mine")
	_gold = SpinBox.new()
	_gold.min_value = 0
	_gold.max_value = 0
	_gold.prefix = "Gold "
	_gold.value_changed.connect(func(_v: float) -> void:
		if not _syncing:
			_gold_timer.start())
	mine_col.add_child(_gold)
	_mine_status = Label.new()
	mine_col.add_child(_mine_status)
	var their_col := _column(cols, "They offer", _their_slots, "trade_theirs")
	_their_gold = Label.new()
	their_col.add_child(_their_gold)
	_their_status = Label.new()
	their_col.add_child(_their_status)
	box.add_child(HSeparator.new())
	var hint := Label.new()
	hint.text = "Your bag - click or drag an item to offer it"
	box.add_child(hint)
	var grid := GridContainer.new()
	grid.columns = BAG_COLS
	box.add_child(grid)
	for i in PlayerState.BAG_SIZE:
		var s := ItemSlot.new({"kind": "bag", "idx": i})
		s.gui_input.connect(_on_bag_click.bind(i))
		grid.add_child(s)
		_bag_slots.append(s)
	var buttons := HBoxContainer.new()
	buttons.alignment = BoxContainer.ALIGNMENT_END
	box.add_child(buttons)
	_lock = _button(buttons, "Lock", func() -> void: _send("trade_lock", {}))
	_confirm = _button(buttons, "Confirm", func() -> void: _send("trade_confirm", {}))
	_button(buttons, "Cancel", cancel)
	_gold_timer = Timer.new()
	_gold_timer.one_shot = true
	_gold_timer.wait_time = GOLD_DEBOUNCE
	_gold_timer.timeout.connect(_commit_gold)
	add_child(_gold_timer)
	set_anchors_and_offsets_preset(Control.PRESET_CENTER, Control.PRESET_MODE_MINSIZE)
	trade.changed.connect(_refresh)
	trade.ended.connect(_on_ended)
	trade.attach(net)
	state.inventory_changed.connect(_refresh)
	state.gold_changed.connect(_refresh)


func _exit_tree() -> void:
	trade.detach()


func is_open() -> bool:
	return visible


## Esc and the Cancel button both end the trade.
func close() -> void:
	cancel()


func cancel() -> void:
	if trade.active:
		_send("trade_cancel", {})


func request_trade(char_id: int) -> void:
	_send("trade_request", {"char_id": char_id})


func mine_slot(i: int) -> ItemSlot:
	return _mine_slots[i]


func their_slot(i: int) -> ItemSlot:
	return _their_slots[i]


func bag_slot(i: int) -> ItemSlot:
	return _bag_slots[i]


func offer_item(item: Dictionary) -> void:
	if not trade.active or not TradeState.tradeable(item, GameData.items().get("bases", {})):
		return
	var o := trade.offer_with(item, int(_gold.value))
	if not o.is_empty():
		_send("trade_offer", o)


func remove_item(uid: Variant) -> void:
	if trade.active:
		_send("trade_offer", trade.offer_without(uid, int(_gold.value)))


func _commit_gold() -> void:
	if trade.active and int(_gold.value) != int(trade.mine.get("gold", 0)):
		_send("trade_offer", trade.offer_gold(int(_gold.value)))


func _send(t: String, d: Dictionary) -> void:
	_net.request_errors(t, d, func(e: Dictionary) -> void:
		var code := str(e.get("code", ""))
		_toast(ERRORS.get(code, ErrorText.readable(code, str(e.get("msg", ""))))))


func _toast(text: String) -> void:
	if toast.is_valid():
		toast.call(text)


func _on_ended(reason: String) -> void:
	_toast(TradeState.REASONS.get(reason, "Trade ended."))
	Sfx.play("ui_open")


func _on_bag_click(event: InputEvent, idx: int) -> void:
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT and not event.double_click:
		var it: Variant = _state.bag[idx]
		if it != null:
			offer_item(it)


func _on_mine_click(event: InputEvent, idx: int) -> void:
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT and not event.double_click:
		var it := _mine_slots[idx].item
		if not it.is_empty():
			remove_item(it.uid)


func _refresh() -> void:
	visible = trade.active
	if not trade.active:
		return
	var items := GameData.items()
	var bases: Dictionary = items.get("bases", {})
	_title.text = "Trade with %s" % trade.with_name
	_fill(_mine_slots, trade.mine_items(), items)
	_fill(_their_slots, trade.theirs.get("items", []), items)
	for i in PlayerState.BAG_SIZE:
		var it: Dictionary = _state.bag[i] if _state.bag[i] != null else {}
		var offered := not it.is_empty() and trade.mine_has(it.uid)
		_bag_slots[i].show_item(it, "", _tip(it, items), items)
		_bag_slots[i].modulate = Color(1, 1, 1, 1) if TradeState.tradeable(it, bases) and not offered else Color(1, 1, 1, 0.35)
		if not it.is_empty() and not TradeState.tradeable(it, bases):
			_bag_slots[i].tooltip_bb += "\n[color=#FF7060]Cannot be traded[/color]"
	_syncing = true
	_gold.max_value = _state.gold
	_gold.value = int(trade.mine.get("gold", 0))
	_syncing = false
	_their_gold.text = "Gold %d" % int(trade.theirs.get("gold", 0))
	_mine_status.text = _status(trade.mine)
	_their_status.text = _status(trade.theirs)
	_lock.disabled = not trade.can_lock()
	_confirm.disabled = not trade.can_confirm()


func _fill(slots: Array[ItemSlot], list: Array, items: Dictionary) -> void:
	for i in slots.size():
		var it: Dictionary = list[i] if i < list.size() else {}
		slots[i].show_item(it, "", _tip(it, items), items)


func _tip(it: Dictionary, items: Dictionary) -> String:
	return "" if it.is_empty() else ItemInfo.tooltip_bbcode(it, [], [], items, GameData.sets())


static func _status(side: Dictionary) -> String:
	if bool(side.get("confirmed", false)):
		return "Confirmed"
	return "Locked" if bool(side.get("locked", false)) else "Choosing..."


func _column(parent: Container, title: String, slots: Array[ItemSlot], kind: String) -> VBoxContainer:
	var col := VBoxContainer.new()
	parent.add_child(col)
	var l := Label.new()
	l.text = title
	col.add_child(l)
	var grid := GridContainer.new()
	grid.columns = 4
	col.add_child(grid)
	for i in TradeState.MAX_ITEMS:
		var s := ItemSlot.new({"kind": kind, "idx": i})
		if kind == "trade_mine":
			s.can_drop = func(data: Dictionary, _t: Dictionary) -> bool:
				return str(data.ref.get("kind", "")) == "bag" and trade.active and not trade.mine_has(data.item.uid) \
					and TradeState.tradeable(data.item, GameData.items().get("bases", {}))
			s.drop = func(data: Dictionary, _t: Dictionary) -> void: offer_item(data.item)
			s.gui_input.connect(_on_mine_click.bind(i))
		grid.add_child(s)
		slots.append(s)
	return col


func _button(row: Container, text: String, cb: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.pressed.connect(func() -> void:
		Sfx.play("ui_click")
		cb.call())
	row.add_child(b)
	return b
