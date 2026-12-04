class_name RaidFrames
extends Control
## Compact raid frame grid (5-10 members): name, HP bar in class colour, dead/offline state, mark border.

const CELL := Vector2(124, 24)
const GAP := 3.0
const CLASS_COLORS := {
	"warrior": Color("#C79C6E"), "ranger": Color("#7DBE5A"), "cleric": Color("#E8E4D0"),
}
const MARK_COLORS := {
	"spread": Color("#FF9A2E"), "stack": Color("#4FC3FF"), "fixate": Color("#E0409A"),
}

var _cells: Array = []  ## {rect, name, frac, state, color, leader, mark}


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_and_offsets_preset(Control.PRESET_TOP_LEFT, Control.PRESET_MODE_MINSIZE, 16)
	position.y += 220
	visible = false


## `live`: member name -> [hp, hp_max] for members in view; `marked`: char id -> mark kind.
func refresh(raid: RaidState, live: Dictionary, marked: Dictionary, my_char: int) -> void:
	_cells.clear()
	visible = raid.in_party() and raid.raid
	if not visible:
		queue_redraw()
		return
	for c in raid.layout():
		var m: Dictionary = c.member
		var hp := int(m.get("hp", 0))
		var hp_max := int(m.get("hp_max", 1))
		if live.has(str(m.name)):
			hp = int(live[str(m.name)][0])
			hp_max = int(live[str(m.name)][1])
		var shown := m.duplicate()
		shown["hp"] = hp
		_cells.append({
			"rect": Rect2(Vector2(c.col, c.row) * (CELL + Vector2(GAP, GAP)), CELL),
			"name": ("* " if raid.is_leader(int(m.char_id)) else "") + str(m.name),
			"frac": RaidState.hp_frac(hp, hp_max),
			"state": RaidState.member_state(shown),
			"color": CLASS_COLORS.get(str(m.get("class", "")), Color.GRAY),
			"mark": str(marked.get(int(m.char_id), "")),
			"self": int(m.char_id) == my_char,
		})
	custom_minimum_size = Vector2(2 * CELL.x + GAP, 5 * CELL.y + 4 * GAP)
	queue_redraw()


func _draw() -> void:
	var font := ThemeDB.fallback_font
	for c in _cells:
		var r: Rect2 = c.rect
		var off: bool = c.state == "offline"
		draw_rect(r, Color(0.05, 0.05, 0.07, 0.75))
		var col: Color = c.color
		if c.state != "alive":
			col = Color(0.35, 0.35, 0.38)
		draw_rect(Rect2(r.position + Vector2(1, 1), Vector2((r.size.x - 2) * float(c.frac), r.size.y - 2)), Color(col, 0.55 if not off else 0.3))
		var label: String = c.name
		if c.state == "dead":
			label += "  DEAD"
		elif off:
			label += "  OFFLINE"
		draw_string(font, r.position + Vector2(5, 16), label, HORIZONTAL_ALIGNMENT_LEFT, r.size.x - 8, 12, Color.WHITE if not off else Color(0.7, 0.7, 0.7))
		if c.mark != "":
			draw_rect(r, MARK_COLORS[c.mark], false, 2.0)
		elif c.self:
			draw_rect(r, Color(1, 1, 1, 0.5), false, 1.0)


func cell_count() -> int:
	return _cells.size()


func cell_text(i: int) -> String:
	return str(_cells[i].name)


func cell_state(i: int) -> String:
	return str(_cells[i].state)


func cell_mark(i: int) -> String:
	return str(_cells[i].mark)
