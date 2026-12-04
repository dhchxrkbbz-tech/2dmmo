class_name DungeonPanel
extends PanelContainer
## Small prompt under the zone label: enter a dungeon at its portal, leave while inside.

signal enter_pressed(dungeon_id: String)
signal leave_pressed
signal convert_pressed

var _title: Label
var _info: Label
var _status: Label
var _lock: Label
var _convert: Button
var _button: Button
var _dungeon := ""
var _inside := false


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	var box := VBoxContainer.new()
	add_child(box)
	_title = Label.new()
	_title.add_theme_font_size_override("font_size", 15)
	_title.add_theme_color_override("font_color", Color("#F0DDA0"))
	box.add_child(_title)
	_info = Label.new()
	_info.add_theme_font_size_override("font_size", 12)
	box.add_child(_info)
	_status = Label.new()
	_status.add_theme_font_size_override("font_size", 12)
	_status.add_theme_color_override("font_color", Color("#9FD0FF"))
	box.add_child(_status)
	_lock = Label.new()
	_lock.add_theme_font_size_override("font_size", 12)
	_lock.add_theme_color_override("font_color", Color("#FF8A70"))
	box.add_child(_lock)
	_convert = Button.new()
	_convert.text = "Convert party to raid"
	_convert.focus_mode = Control.FOCUS_NONE
	_convert.pressed.connect(convert_pressed.emit)
	box.add_child(_convert)
	_button = Button.new()
	_button.focus_mode = Control.FOCUS_NONE
	_button.pressed.connect(_on_pressed)
	box.add_child(_button)
	set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT, Control.PRESET_MODE_MINSIZE, 16)
	position.y += 40
	position.x -= MapView.MINI_SIZE.x + 8.0
	grow_horizontal = Control.GROW_DIRECTION_BEGIN
	visible = false


func _on_pressed() -> void:
	if _inside:
		leave_pressed.emit()
	elif _dungeon != "":
		enter_pressed.emit(_dungeon)


## `near`: dungeon id at the portal ("" if none); `instance`: current instance id or "".
func refresh(near: String, state: DungeonState, clock: float, raid: RaidState = null, my_char: int = -1, unix: float = 0.0) -> void:
	_inside = state.in_dungeon()
	_dungeon = near
	if _inside:
		var id := state.dungeon_id()
		_title.text = "%s  (%s)" % [DungeonState.title(id), state.instance.get_slice("#", 1)] if "#" in state.instance else DungeonState.title(id)
		var left := state.expel_left(clock)
		_info.text = "Leaving in %d s" % ceili(left) if left >= 0.0 else ("Dungeon cleared" if state.cleared else DungeonState.info(id))
		_button.text = "Leave dungeon [G]"
	elif near != "":
		_title.text = DungeonState.title(near)
		_info.text = DungeonState.info(near)
		_button.text = "Enter [G]"
	var id := state.dungeon_id() if _inside else near
	var group := DungeonState.group_status(id, raid) if raid != null and id != "" and not _inside else ""
	_status.text = group
	_status.visible = group != ""
	var until := raid.locked_until(id, unix) if raid != null and DungeonState.is_raid(id) else 0
	_lock.text = RaidState.lockout_text(until, unix) + " - no boss loot" if until > 0 else ""
	_lock.visible = _lock.text != ""
	_convert.visible = raid != null and not _inside and DungeonState.is_raid(id) and raid.in_party() and not raid.raid and raid.is_leader(my_char)
	visible = _inside or near != ""


func is_active() -> bool:
	return visible


func title_text() -> String:
	return _title.text


func info_text() -> String:
	return _info.text


func press() -> void:
	_button.pressed.emit()


func status_text() -> String:
	return _status.text


func lock_text() -> String:
	return _lock.text


func convert_visible() -> bool:
	return _convert.visible


func press_convert() -> void:
	_convert.pressed.emit()
