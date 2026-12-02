class_name CharacterPanel
extends PanelContainer
## Character sheet (toggle with C): attributes, derived stats, point allocation, respec.

const ATTRS := ["str", "dex", "int", "vit"]
const DERIVED := ["attack", "defense", "crit", "atk_speed", "hp", "resist"]
const MSG_SECONDS := 3.0
const ERROR_WINDOW_MS := 2000

var _state: PlayerState
var _net: Node
var _pending := {"str": 0, "dex": 0, "int": 0, "vit": 0}
var _in_city := false
var _title: Label
var _free: Label
var _attr_vals := {}
var _plus := {}
var _minus := {}
var _derived_vals := {}
var _apply: Button
var _respec: Button
var _msg: Label
var _msg_left := 0.0
var _last_send_ms := -ERROR_WINDOW_MS


func setup(state: PlayerState, net: Node) -> void:
	_state = state
	_net = net
	visible = false
	custom_minimum_size = Vector2(300, 0)
	var box := VBoxContainer.new()
	add_child(box)
	_title = Label.new()
	_title.add_theme_font_size_override("font_size", 18)
	box.add_child(_title)
	_free = Label.new()
	box.add_child(_free)
	for a in ATTRS:
		box.add_child(_attr_row(a))
	box.add_child(HSeparator.new())
	for d in DERIVED:
		var row := HBoxContainer.new()
		var n := Label.new()
		n.text = d.replace("_", " ").capitalize()
		n.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.add_child(n)
		var v := Label.new()
		row.add_child(v)
		_derived_vals[d] = v
		box.add_child(row)
	var buttons := HBoxContainer.new()
	_apply = Button.new()
	_apply.text = "Apply"
	_apply.pressed.connect(_on_apply)
	buttons.add_child(_apply)
	_respec = Button.new()
	_respec.text = "Respec"
	_respec.pressed.connect(_on_respec)
	buttons.add_child(_respec)
	box.add_child(buttons)
	_msg = Label.new()
	_msg.add_theme_color_override("font_color", Color(1, 0.55, 0.45))
	box.add_child(_msg)
	set_anchors_and_offsets_preset(Control.PRESET_CENTER_LEFT, Control.PRESET_MODE_MINSIZE, 16)
	net.on("error", _on_error)
	state.stats_changed.connect(_on_stats)
	state.level_changed.connect(func(_l: int) -> void: _refresh())
	_refresh()


func _exit_tree() -> void:
	if _net != null:
		_net.off("error", _on_error)


func toggle() -> void:
	visible = not visible


func set_in_city(v: bool) -> void:
	if v != _in_city:
		_in_city = v
		_refresh()


func show_message(text: String) -> void:
	_msg.text = text
	_msg_left = MSG_SECONDS


func _process(delta: float) -> void:
	if _msg_left > 0.0:
		_msg_left -= delta
		if _msg_left <= 0.0:
			_msg.text = ""


func _attr_row(a: String) -> HBoxContainer:
	var row := HBoxContainer.new()
	var n := Label.new()
	n.text = a.to_upper()
	n.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(n)
	_minus[a] = _step_button("-", a, -1)
	row.add_child(_minus[a])
	_attr_vals[a] = Label.new()
	_attr_vals[a].custom_minimum_size.x = 56
	_attr_vals[a].horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	row.add_child(_attr_vals[a])
	_plus[a] = _step_button("+", a, 1)
	row.add_child(_plus[a])
	return row


func _step_button(text: String, a: String, dir: int) -> Button:
	var b := Button.new()
	b.text = text
	b.pressed.connect(func() -> void:
		_pending[a] = maxi(_pending[a] + dir, 0)
		_refresh())
	return b


func _pending_total() -> int:
	var t := 0
	for a in ATTRS:
		t += _pending[a]
	return t


func _on_stats() -> void:
	for a in ATTRS:
		_pending[a] = 0
	_refresh()


func _refresh() -> void:
	_title.text = "Level %d" % _state.level
	var left := _state.free_points - _pending_total()
	_free.text = "Free points: %d" % left
	for a in ATTRS:
		var base := int(_state.attributes.get(a, 0))
		_attr_vals[a].text = "%d (+%d)" % [base, _pending[a]] if _pending[a] > 0 else str(base)
		_plus[a].disabled = left <= 0
		_minus[a].disabled = _pending[a] <= 0
	for d in DERIVED:
		_derived_vals[d].text = _format(_state.derived.get(d, 0))
	_apply.disabled = _pending_total() == 0
	_respec.disabled = not _in_city
	_respec.tooltip_text = "" if _in_city else "Only available in the city."


func _format(v: Variant) -> String:
	if typeof(v) == TYPE_FLOAT and not is_equal_approx(v, roundf(v)):
		return "%.2f" % v
	return str(int(v))


func _on_apply() -> void:
	var d := {}
	for a in ATTRS:
		if _pending[a] > 0:
			d[a] = _pending[a]
	_send("alloc_points", d)


func _on_respec() -> void:
	_send("respec", {})


func _send(t: String, d: Dictionary) -> void:
	_last_send_ms = Time.get_ticks_msec()
	_net.send(t, d)


## Success has no reply (a `stats` event follows); an error right after our own send is ours.
func _on_error(d: Dictionary) -> void:
	if Time.get_ticks_msec() - _last_send_ms <= ERROR_WINDOW_MS:
		_last_send_ms = -ERROR_WINDOW_MS
		show_message(ErrorText.readable(str(d.get("code", "")), str(d.get("msg", ""))))
