class_name PartyFrames
extends VBoxContainer
## Party frames (top left): name, class colour, level, HP bar, offline greyed, leader crown. A raid
## shows its two groups as two columns of compact frames. Right-click a frame as leader for Kick / Promote.

const CLASS_COLORS := {
	"warrior": Color("#d9a066"), "ranger": Color("#9ad45a"), "cleric": Color("#f2f2f2"),
}
const ALIVE_COLOR := Color(0.3, 0.75, 0.3)
const DEAD_COLOR := Color(0.35, 0.35, 0.38)
const MARK_COLORS := {"spread": Color("#FF9A2E"), "stack": Color("#4FC3FF"), "fixate": Color("#E0409A")}
const DEFAULT_COLOR := Color("#cccccc")
const CROWN_COLOR := Color("#ffd24a")
const BAR_W := 150.0
const BAR_W_COMPACT := 96.0
const BAR_H := 10.0
const ERRORS := {
	"NOT_IN_PARTY": "You are not in a party.",
	"NOT_LEADER": "Only the party leader can do that.",
	"ALREADY_RAID": "The party is already a raid.",
	"ALREADY_IN_PARTY": "That player is already in a party.",
	"PARTY_FULL": "The party is full.",
	"PLAYER_OFFLINE": "That player is offline.",
	"INVITE_EXPIRED": "The invitation has expired.",
}

var toast: Callable  ## (text) -> void
var menu: PlayerMenu  ## leader actions on a frame; top level, so it positions in screen coordinates

var _party: PartyState
var _net: Node
var _title: Label
var _raid_btn: Button
var _body: BoxContainer
var _frames := {}  ## char_id -> {panel, name, fill: ColorRect, hp: Label}
var _marks := {}  ## char_id -> raid mark kind ("spread", "stack", "fixate")


func setup(party: PartyState, net: Node) -> void:
	_party = party
	_net = net
	visible = false
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_and_offsets_preset(Control.PRESET_TOP_LEFT, Control.PRESET_MODE_MINSIZE, 16)
	var head := HBoxContainer.new()
	add_child(head)
	_title = Label.new()
	_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	head.add_child(_title)
	_raid_btn = _button("Raid", raid_convert)
	head.add_child(_raid_btn)
	head.add_child(_button("Leave", leave))
	_body = HBoxContainer.new()
	_body.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_body)
	menu = PlayerMenu.new()
	menu.top_level = true
	add_child(menu)
	menu.add_entry("Promote to leader", func(_e: int, _n: String, cid: int) -> void: promote(cid))
	menu.add_entry("Kick from party", func(_e: int, _n: String, cid: int) -> void: kick(cid))
	party.changed.connect(rebuild)
	party.updated.connect(refresh)
	rebuild()


func leave() -> void:
	_send("party_leave", {})


func raid_convert() -> void:
	_send("raid_convert", {})


func kick(char_id: int) -> void:
	_send("party_kick", {"char_id": char_id})


func promote(char_id: int) -> void:
	_send("party_promote", {"char_id": char_id})


func _send(t: String, d: Dictionary) -> void:
	Sfx.play("ui_click")
	_net.request_errors(t, d, func(e: Dictionary) -> void:
		var code := str(e.get("code", ""))
		if toast.is_valid():
			toast.call(ERRORS.get(code, ErrorText.readable(code, str(e.get("msg", ""))))))


## Names of the frames currently shown, in display order (columns left to right).
func shown_names() -> Array:
	var out := []
	for col in _body.get_children():
		for f in col.get_children():
			out.append(f.get_meta("name"))
	return out


func rebuild() -> void:
	for c in _body.get_children():
		_body.remove_child(c)
		c.queue_free()
	_frames.clear()
	menu.close()
	visible = _party.in_party()
	if not visible:
		return
	_title.text = "Raid" if _party.raid else "Party"
	_raid_btn.visible = _party.is_leader() and not _party.raid
	var groups := _party.groups()
	for g in groups.keys():
		var col := VBoxContainer.new()
		col.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_body.add_child(col)
		for m in groups[g]:
			col.add_child(_frame(m, _party.raid))
	refresh()


func refresh() -> void:
	for m in _party.members:
		var f: Dictionary = _frames.get(int(m.char_id), {})
		if f.is_empty():
			continue
		var dead: bool = bool(m.online) and int(m.hp) <= 0
		f.fill.size.x = f.width * PartyState.hp_fraction(m)
		f.fill.color = DEAD_COLOR if dead else ALIVE_COLOR
		f.hp.text = "%d/%d" % [int(m.hp), int(m.hp_max)] if f.hp.visible else ""
		f.name.text = f.label + (" (dead)" if dead else "")


## Highlights the frames of raid-marked members (`marks`: char id -> mark kind).
func set_marks(marks: Dictionary) -> void:
	if marks == _marks:
		return
	_marks = marks.duplicate()
	for cid in _frames:
		var panel: PanelContainer = _frames[cid].panel
		if _marks.has(cid):
			var sb := StyleBoxFlat.new()
			sb.bg_color = Color(0, 0, 0, 0.35)
			sb.border_color = MARK_COLORS.get(str(_marks[cid]), Color.WHITE)
			sb.set_border_width_all(2)
			panel.add_theme_stylebox_override("panel", sb)
		else:
			panel.remove_theme_stylebox_override("panel")


func marked_kind(char_id: int) -> String:
	return str(_marks.get(char_id, ""))


func frame_text(char_id: int) -> String:
	return str(_frames.get(char_id, {}).get("name", Label.new()).text)


static func class_color(cls: String) -> Color:
	return CLASS_COLORS.get(cls, DEFAULT_COLOR)


func _frame(m: Dictionary, compact: bool) -> PanelContainer:
	var p := PanelContainer.new()
	p.set_meta("name", m.name)
	p.mouse_filter = Control.MOUSE_FILTER_STOP
	p.modulate = Color(1, 1, 1, 1.0 if bool(m.online) else 0.45)
	var cid := int(m.char_id)
	p.gui_input.connect(_frame_input.bind(cid, str(m.name)))
	var box := VBoxContainer.new()
	box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_child(box)
	var row := HBoxContainer.new()
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	box.add_child(row)
	var crown := Label.new()
	crown.text = "♛"
	crown.add_theme_color_override("font_color", CROWN_COLOR)
	crown.visible = cid == _party.leader
	row.add_child(crown)
	var n := Label.new()
	n.text = str(m.name) if compact else "%s  Lv %d" % [m.name, int(m.level)]
	n.add_theme_font_size_override("font_size", 12 if compact else 14)
	n.add_theme_color_override("font_color", class_color(str(m["class"])))
	n.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(n)
	var width := BAR_W_COMPACT if compact else BAR_W
	var back := ColorRect.new()
	back.color = Color(0.08, 0.08, 0.08)
	back.custom_minimum_size = Vector2(width, BAR_H)
	back.mouse_filter = Control.MOUSE_FILTER_IGNORE
	box.add_child(back)
	var fill := ColorRect.new()
	fill.color = ALIVE_COLOR
	fill.size = Vector2(width, BAR_H)
	fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	back.add_child(fill)
	var hp := Label.new()
	hp.add_theme_font_size_override("font_size", 10)
	hp.visible = not compact
	hp.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hp.position = Vector2(4, -4)
	back.add_child(hp)
	_frames[cid] = {"panel": p, "name": n, "label": n.text, "fill": fill, "hp": hp, "width": width}
	return p


func _frame_input(event: InputEvent, char_id: int, char_name: String) -> void:
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT:
		if _party.is_leader() and char_id != _party.my_char_id:
			menu.open(-1, char_name, event.global_position, char_id)
			accept_event()


func _button(text: String, handler: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_NONE
	b.pressed.connect(handler)
	return b
