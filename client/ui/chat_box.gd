class_name ChatBox
extends PanelContainer
## Bottom-left chat: coloured log + input line. Enter focuses the input; `/s /p /g /w /r` commands.

const SIZE := Vector2(420, 190)
const ACTIVE_MS := 8000  ## the panel stays visible this long after a line arrives or the mouse leaves
const IDLE_ALPHA := 0.12  ## nearly invisible while nothing was said
const OLD_ALPHA := 0.4  ## fading old lines
const FADE_RATE := 5.0

var chat := ChatState.new()
var name_click: Callable  ## (name: String, char_id: int, screen_pos: Vector2) -> void, for clicks on player names
var _state: PlayerState
var _net: Node
var _log: RichTextLabel
var _input: LineEdit
var _channel: Label
var _toast: Callable  ## (text) -> void; defaults to a system line
var _last_active_ms := -ACTIVE_MS
var _lines := 0


func setup(state: PlayerState, net: Node, toast: Callable = Callable()) -> void:
	_state = state
	_net = net
	_toast = toast
	custom_minimum_size = SIZE
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0, 0, 0, 0.35)
	sb.set_content_margin_all(6)
	add_theme_stylebox_override("panel", sb)
	mouse_filter = Control.MOUSE_FILTER_STOP
	var box := VBoxContainer.new()
	add_child(box)
	_log = RichTextLabel.new()
	_log.bbcode_enabled = true
	_log.scroll_following = true
	_log.selection_enabled = false
	_log.meta_underlined = false
	_log.meta_clicked.connect(_on_name_clicked)
	_log.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_log.add_theme_font_size_override("normal_font_size", 13)
	box.add_child(_log)
	var row := HBoxContainer.new()
	box.add_child(row)
	_channel = Label.new()
	row.add_child(_channel)
	_input = LineEdit.new()
	_input.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_input.max_length = 230
	_input.placeholder_text = "Press Enter to chat"
	_input.text_submitted.connect(submit)
	_input.gui_input.connect(_on_input_key)
	row.add_child(_input)
	set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT, Control.PRESET_MODE_MINSIZE, 16)
	position.y -= 80
	chat.line_added.connect(_on_line)
	chat.attach(net)
	_refresh_channel()


func _exit_tree() -> void:
	chat.detach()


## Fades the panel out when idle: invisible with an empty log, dim with old lines, full while typing, hovered or fresh.
func _process(delta: float) -> void:
	var hovered := Input.mouse_mode != Input.MOUSE_MODE_CAPTURED and get_global_rect().has_point(get_viewport().get_mouse_position())
	if is_typing() or hovered:
		_last_active_ms = Time.get_ticks_msec()
	modulate.a = lerpf(modulate.a, alpha_goal(), 1.0 - exp(-FADE_RATE * delta))


## Opacity the panel is heading for: 1 while active, dim with old lines, nearly invisible when the log is empty.
func alpha_goal() -> float:
	var now := Time.get_ticks_msec()
	return 1.0 if now - _last_active_ms < ACTIVE_MS else (OLD_ALPHA if _lines > 0 else IDLE_ALPHA)


func set_identity(char_name: String, char_id: int) -> void:
	chat.my_name = char_name
	chat.my_char_id = char_id


func toggle() -> void:
	focus_input()


func focus_input(prefill: String = "") -> void:
	if prefill != "":
		_input.text = prefill
	_input.grab_focus()
	_input.caret_column = _input.text.length()


func is_typing() -> bool:
	return _input != null and _input.has_focus()


func submit(text: String) -> void:
	_input.text = ""
	_input.release_focus()
	var r := ChatState.parse(text, chat.default_channel, chat.last_whisper)
	match r.action:
		"send":
			_net.request_errors("chat", r.d, func(e: Dictionary) -> void:
				_notify(ChatState.error_text(str(e.get("code", "")), str(e.get("msg", "")))))
		"channel":
			chat.default_channel = r.ch
			_refresh_channel()
		"error":
			_notify(r.text)


func _notify(text: String) -> void:
	chat.add_system(text)
	if _toast.is_valid():
		_toast.call(text)


func _on_line(line: Dictionary) -> void:
	_last_active_ms = Time.get_ticks_msec()
	_lines += 1
	_log.append_text(ChatState.format_line(line) + "\n")
	while _log.get_paragraph_count() > ChatState.MAX_LINES:
		_log.remove_paragraph(0)


func _on_name_clicked(meta: Variant) -> void:
	var parts := str(meta).split("|", false, 1)
	if parts.size() == 2 and name_click.is_valid():
		name_click.call(parts[1], int(parts[0]), get_viewport().get_mouse_position())


func _refresh_channel() -> void:
	_channel.text = "[%s] " % chat.default_channel
	_channel.add_theme_color_override("font_color", Color.html("#" + ChatState.COLORS[chat.default_channel]))


func _on_input_key(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		_input.release_focus()
		_input.accept_event()
