class_name ArenaPanel
extends PanelContainer
## Arena window (toggle with K): rating per mode, queue / leave-queue buttons and the queue timer.

const ERRORS := {
	"ALREADY_QUEUED": "You are already in an arena queue.",
	"IN_INSTANCE": "Leave your dungeon or match first.",
	"NOT_LEADER": "Only the party leader can queue the party.",
	"PARTY_SIZE": "A 3v3 team must be a party of exactly 3 players (or queue alone).",
	"BUSY": "Finish the trade first.",
	"NOT_QUEUED": "You are not in an arena queue.",
}

var toast: Callable  ## (text) -> void
var _arena: ArenaState
var _net: Node
var _rating := {}  ## mode -> Label
var _buttons := {}  ## mode -> Button
var _status: Label
var _leave: Button


func setup(arena: ArenaState, net: Node) -> void:
	_arena = arena
	_net = net
	visible = false
	mouse_filter = Control.MOUSE_FILTER_STOP
	custom_minimum_size = Vector2(300, 0)
	var box := VBoxContainer.new()
	add_child(box)
	var title := Label.new()
	title.text = "Arena"
	title.add_theme_font_size_override("font_size", 18)
	box.add_child(title)
	for m in ArenaState.MODES:
		var row := HBoxContainer.new()
		box.add_child(row)
		var n := Label.new()
		n.text = m
		n.custom_minimum_size = Vector2(50, 0)
		row.add_child(n)
		var r := Label.new()
		r.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.add_child(r)
		_rating[m] = r
		var b := Button.new()
		b.text = "Queue"
		b.pressed.connect(queue.bind(m))
		row.add_child(b)
		_buttons[m] = b
	_status = Label.new()
	_status.add_theme_color_override("font_color", Color(1, 0.85, 0.4))
	box.add_child(_status)
	_leave = Button.new()
	_leave.text = "Leave queue"
	_leave.pressed.connect(leave_queue)
	box.add_child(_leave)
	set_anchors_and_offsets_preset(Control.PRESET_CENTER, Control.PRESET_MODE_MINSIZE)
	arena.changed.connect(refresh)
	refresh()


func toggle() -> void:
	visible = not visible
	if visible:
		Sfx.play("ui_open")
		refresh()


func queue(mode: String) -> void:
	Sfx.play("ui_click")
	_request("arena_queue", {"mode": mode})


func leave_queue() -> void:
	Sfx.play("ui_click")
	_request("arena_leave_queue", {})


func _request(t: String, d: Dictionary) -> void:
	_net.request_errors(t, d, func(e: Dictionary) -> void:
		var code := str(e.get("code", ""))
		if toast.is_valid():
			toast.call(ERRORS.get(code, ErrorText.readable(code, str(e.get("msg", ""))))))


func status_text() -> String:
	return _status.text


func refresh() -> void:
	var busy := _arena.is_queued() or not _arena.found.is_empty() or _arena.in_match
	for m in ArenaState.MODES:
		_rating[m].text = "Rating %d" % _arena.rating(m)
		_buttons[m].disabled = busy
	_leave.visible = _arena.is_queued() or not _arena.found.is_empty()
	if _arena.in_match:
		_status.text = "In a %s match." % _arena.mode
	elif not _arena.found.is_empty():
		_status.text = "Match found - accept or decline in the popup."
	elif _arena.is_queued():
		_status.text = "Queued for %s - waiting for opponents..." % _arena.queued_mode
	else:
		_status.text = "Not in a queue. Party of 3: the leader queues 3v3."


func _process(_delta: float) -> void:
	if visible and _arena.is_queued():
		var s := int((Time.get_ticks_msec() - _arena.queued_since_ms) / 1000.0)
		_status.text = "Queued for %s  %d:%02d" % [_arena.queued_mode, floori(s / 60.0), s % 60]
