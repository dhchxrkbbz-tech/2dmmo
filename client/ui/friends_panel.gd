class_name FriendsPanel
extends PanelContainer
## Friends list (toggle with O): online state, requests, add by name, whisper/trade shortcuts.

const CLASSES := {"warrior": "Warrior", "ranger": "Ranger", "cleric": "Cleric"}
const ERRORS := {
	"PLAYER_NOT_FOUND": "No character with that name.",
	"FRIEND_LIST_FULL": "Your friend list is full (50).",
	"ALREADY_FRIENDS": "You are already friends.",
	"RATE_LIMITED": "Too many requests. Please wait a moment.",
}
const MSG_SECONDS := 3.0

var friends := FriendsState.new()
var whisper_hook: Callable  ## (name: String) -> void
var trade_hook: Callable  ## (char_id: int) -> void
var _state: PlayerState
var _net: Node
var _list: VBoxContainer
var _name: LineEdit
var _msg: Label
var _msg_left := 0.0


func setup(state: PlayerState, net: Node) -> void:
	_state = state
	_net = net
	visible = false
	mouse_filter = Control.MOUSE_FILTER_STOP
	custom_minimum_size = Vector2(340, 0)
	var box := VBoxContainer.new()
	add_child(box)
	var title := Label.new()
	title.text = "Friends"
	title.add_theme_font_size_override("font_size", 18)
	box.add_child(title)
	var row := HBoxContainer.new()
	box.add_child(row)
	_name = LineEdit.new()
	_name.placeholder_text = "Add friend by name"
	_name.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_name.max_length = 16
	_name.text_submitted.connect(func(t: String) -> void: add_by_name(t))
	row.add_child(_name)
	var add := Button.new()
	add.text = "Add"
	add.pressed.connect(func() -> void: add_by_name(_name.text))
	row.add_child(add)
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(0, 240)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	box.add_child(scroll)
	_list = VBoxContainer.new()
	_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(_list)
	_msg = Label.new()
	_msg.add_theme_color_override("font_color", Color(1, 0.55, 0.45))
	box.add_child(_msg)
	set_anchors_and_offsets_preset(Control.PRESET_CENTER_RIGHT, Control.PRESET_MODE_MINSIZE, 16)
	friends.changed.connect(_rebuild)
	friends.attach(net)
	_rebuild()


func _exit_tree() -> void:
	friends.detach()


func toggle() -> void:
	visible = not visible
	Sfx.play("ui_open")
	if visible:
		_name.release_focus()


func close() -> void:
	visible = false


func show_message(text: String) -> void:
	_msg.text = text
	_msg_left = MSG_SECONDS


func add_by_name(raw: String) -> void:
	var n := raw.strip_edges()
	if n == "":
		return
	_name.text = ""
	_send("friend_add", {"name": n})


func accept(char_id: int) -> void:
	_send("friend_accept", {"char_id": char_id})


func remove(char_id: int) -> void:
	_send("friend_remove", {"char_id": char_id})


func _process(delta: float) -> void:
	if _msg_left > 0.0:
		_msg_left -= delta
		if _msg_left <= 0.0:
			_msg.text = ""


func _send(t: String, d: Dictionary) -> void:
	_net.request_errors(t, d, func(e: Dictionary) -> void:
		var code := str(e.get("code", ""))
		show_message(ERRORS.get(code, ErrorText.readable(code, str(e.get("msg", ""))))))


func _rebuild() -> void:
	for c in _list.get_children():
		c.queue_free()
	var all := friends.sorted()
	if all.is_empty():
		var l := Label.new()
		l.text = "No friends yet."
		_list.add_child(l)
	for f in all:
		_list.add_child(_row(f))


func _row(f: Dictionary) -> Control:
	var row := HBoxContainer.new()
	var dot := Label.new()
	dot.text = "*"
	var on: bool = f.online and f.status == "accepted"
	dot.add_theme_color_override("font_color", Color(0.3, 0.9, 0.3) if on else Color(0.5, 0.5, 0.5))
	row.add_child(dot)
	var info := Label.new()
	info.text = "%s  %s %d" % [f.name, CLASSES.get(f.class, f.class), f.level]
	if f.status == "pending_in":
		info.text += "  (wants to be your friend)"
	elif f.status == "pending_out":
		info.text += "  (request sent)"
	info.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	info.clip_text = true
	info.modulate = Color.WHITE if on or f.status != "accepted" else Color(1, 1, 1, 0.55)
	row.add_child(info)
	var id: int = f.char_id
	match f.status:
		"pending_in":
			_button(row, "Accept", func() -> void: accept(id))
			_button(row, "Decline", func() -> void: remove(id))
		"pending_out":
			_button(row, "Cancel", func() -> void: remove(id))
		_:
			var fname: String = f.name
			_button(row, "Whisper", func() -> void:
				if whisper_hook.is_valid():
					whisper_hook.call(fname))
			var t := _button(row, "Trade", func() -> void:
				if trade_hook.is_valid():
					trade_hook.call(id))
			t.disabled = not f.online
			_button(row, "X", func() -> void: remove(id))
	return row


func _button(row: Container, text: String, cb: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.pressed.connect(func() -> void:
		Sfx.play("ui_click")
		cb.call())
	row.add_child(b)
	return b
