class_name QuestLog
extends PanelContainer
## Quest log (toggle with L): active quests with objectives, progress and rewards; track and abandon.

const MSG_SECONDS := 3.0

var selected := ""

var _quests: QuestState
var _net: Node
var _list: VBoxContainer
var _detail: VBoxContainer
var _msg: Label
var _msg_left := 0.0
var _confirm := false
var _done_label: Label


func setup(quests: QuestState, net: Node) -> void:
	_quests = quests
	_net = net
	visible = false
	custom_minimum_size = Vector2(560, 0)
	var box := VBoxContainer.new()
	add_child(box)
	var head := HBoxContainer.new()
	box.add_child(head)
	var title := Label.new()
	title.text = "Quest Log [L]"
	title.add_theme_font_size_override("font_size", 18)
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	head.add_child(title)
	var close_btn := Button.new()
	close_btn.text = "X"
	close_btn.pressed.connect(close)
	head.add_child(close_btn)
	var cols := HBoxContainer.new()
	box.add_child(cols)
	var left := ScrollContainer.new()
	left.custom_minimum_size = Vector2(200, 300)
	left.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	cols.add_child(left)
	_list = VBoxContainer.new()
	_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	left.add_child(_list)
	var right := ScrollContainer.new()
	right.custom_minimum_size = Vector2(340, 300)
	right.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	cols.add_child(right)
	_detail = VBoxContainer.new()
	_detail.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right.add_child(_detail)
	_done_label = Label.new()
	box.add_child(_done_label)
	_msg = Label.new()
	_msg.add_theme_color_override("font_color", Color(1, 0.55, 0.45))
	box.add_child(_msg)
	set_anchors_and_offsets_preset(Control.PRESET_CENTER, Control.PRESET_MODE_MINSIZE)
	quests.changed.connect(refresh)


func toggle() -> void:
	visible = not visible
	if visible:
		refresh()


func close() -> void:
	visible = false


func select(id: String) -> void:
	selected = id
	_confirm = false
	refresh()


func abandon(id: String) -> void:
	_net.request_errors("quest_abandon", {"quest": id}, func(e: Dictionary) -> void:
		_msg.text = ErrorText.readable(str(e.get("code", "")), str(e.get("msg", "")))
		_msg_left = MSG_SECONDS)


func refresh() -> void:
	if not _quests.active.has(selected):
		selected = _quests.order[0] if not _quests.order.is_empty() else ""
		_confirm = false
	for c in _list.get_children():
		c.queue_free()
	for id in _quests.order:
		var b := Button.new()
		var ready := _quests.is_ready(id)
		b.text = "%s%s" % [_quests.data[id].name, "  (ready)" if ready else ""]
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.toggle_mode = true
		b.button_pressed = id == selected
		if ready:
			b.add_theme_color_override("font_color", Color(QuestState.COLOR_READY))
		b.pressed.connect(select.bind(id))
		_list.add_child(b)
	_done_label.text = "Active: %d   Completed: %d" % [_quests.order.size(), _quests.completed.size()]
	_build_detail()


func _build_detail() -> void:
	for c in _detail.get_children():
		c.queue_free()
	if selected == "":
		_detail.add_child(_label("No active quests.", 14))
		return
	var q: Dictionary = _quests.data[selected]
	_detail.add_child(_label(str(q.name), 16))
	_detail.add_child(_label("%s quest, level %d+" % [str(q.type).capitalize(), int(q.min_level)], 12, Color(0.7, 0.7, 0.7)))
	var ready := _quests.is_ready(selected)
	_detail.add_child(_label(str(q.dialog.get("complete" if ready else "progress", "")), 14))
	_detail.add_child(_label("Objectives", 14, Color(QuestState.COLOR_TITLE)))
	var objs: Array = q.objectives
	for i in objs.size():
		var n := _quests.progress_of(selected, i)
		_detail.add_child(_label("- " + QuestState.objective_text(objs[i], n), 14, Color(QuestState.COLOR_DONE) if n >= QuestState.need(objs[i]) else Color.WHITE))
	var turn_in := str(q.get("turn_in", q.giver))
	_detail.add_child(_label("Turn in: %s" % NpcDialog.display_name(turn_in), 13, Color(0.7, 0.7, 0.7)))
	_detail.add_child(_label("Rewards", 14, Color(QuestState.COLOR_TITLE)))
	for r in QuestState.reward_lines(q.rewards):
		_detail.add_child(_reward(r))
	var choices := QuestState.choice_lines(q.rewards)
	if not choices.is_empty():
		_detail.add_child(_label("One of:", 14))
		for r in choices:
			_detail.add_child(_reward(r))
	var row := HBoxContainer.new()
	_detail.add_child(row)
	var track := Button.new()
	track.text = "Untrack" if _quests.tracked.has(selected) else "Track"
	track.pressed.connect(_quests.toggle_track.bind(selected))
	row.add_child(track)
	var ab := Button.new()
	ab.text = "Confirm abandon" if _confirm else "Abandon"
	ab.pressed.connect(_on_abandon)
	row.add_child(ab)


func _on_abandon() -> void:
	if _confirm:
		_confirm = false
		abandon(selected)
	else:
		_confirm = true
		_build_detail()


func _process(delta: float) -> void:
	if _msg_left > 0.0:
		_msg_left -= delta
		if _msg_left <= 0.0:
			_msg.text = ""


func _label(text: String, size: int, color: Color = Color.WHITE) -> Label:
	var l := Label.new()
	l.text = text
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.custom_minimum_size.x = 320
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	return l


func _reward(r: Dictionary) -> Label:
	return _label("- " + str(r.text), 14, ItemInfo.rarity_color(str(r.rarity)) if r.has("rarity") else Color.WHITE)
