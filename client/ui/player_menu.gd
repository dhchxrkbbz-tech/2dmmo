class_name PlayerMenu
extends PanelContainer
## Shared context menu for a player (RMB on a hovered player in the world, or a name in the chat log).
## Features register entries once with `add_entry(label, callable)`; the callable receives up to
## (entity_id: int, name: String, char_id: int) - as many as its signature declares.
## Unknown values are -1 / "" (EntState carries neither name nor character id, so world clicks
## usually only know the entity id).

var _box: VBoxContainer
var _title: Label
var _entries: Array = []  ## {label, callable}
var _entity_id := -1
var _name := ""
var _char_id := -1


func _init() -> void:
	visible = false
	mouse_filter = Control.MOUSE_FILTER_STOP
	custom_minimum_size = Vector2(140, 0)
	_box = VBoxContainer.new()
	add_child(_box)
	_title = Label.new()
	_title.add_theme_font_size_override("font_size", 14)
	_box.add_child(_title)


func add_entry(label: String, callable: Callable) -> void:
	_entries.append({"label": label, "callable": callable})


## Opens the menu at `screen_pos` for the player. `char_id` is optional (known from chat lines and friends).
func open(entity_id: int, player_name: String, screen_pos: Vector2, char_id: int = -1) -> void:
	_entity_id = entity_id
	_name = player_name
	_char_id = char_id
	_title.text = player_name if player_name != "" else "Player"
	for c in _box.get_children():
		if c != _title:
			c.queue_free()
	for e in _entries:
		var b := Button.new()
		b.text = e.label
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.flat = true
		b.disabled = player_name == "" and char_id < 0
		b.pressed.connect(_pick.bind(e.callable))
		_box.add_child(b)
	reset_size()
	position = screen_pos
	visible = true
	if is_inside_tree():
		var vp := get_viewport_rect().size
		position = Vector2(minf(screen_pos.x, vp.x - size.x), minf(screen_pos.y, vp.y - size.y))


func close() -> void:
	visible = false


func is_open() -> bool:
	return visible


func entry_labels() -> Array:
	return _entries.map(func(e: Dictionary) -> String: return e.label)


func _pick(callable: Callable) -> void:
	close()
	Sfx.play("ui_click")
	var all := [_entity_id, _name, _char_id]
	var n := clampi(callable.get_argument_count() - callable.get_bound_arguments_count(), 0, 3)
	callable.callv(all.slice(0, n))
