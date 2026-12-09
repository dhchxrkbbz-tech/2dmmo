class_name TeleportPanel
extends PanelContainer
## World map (toggle with M): current region map plus discovered waypoints grouped by region; a click on either sends `teleport`.

signal failed(text: String)

var _state: PlayerState
var _net: Node
var _regions := {}
var _rows: VBoxContainer
var map: MapView
var _current := ""
var _current_pos := Vector2.ZERO


func setup(state: PlayerState, net: Node) -> void:
	_state = state
	_net = net
	_regions = Travel.all_regions()
	visible = false
	custom_minimum_size = Vector2(380, 0)
	var box := VBoxContainer.new()
	add_child(box)
	var head := HBoxContainer.new()
	box.add_child(head)
	var title := Label.new()
	title.text = "Waypoints [M]"
	title.add_theme_font_size_override("font_size", 18)
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	head.add_child(title)
	var close_btn := Button.new()
	close_btn.text = "X"
	close_btn.pressed.connect(close)
	head.add_child(close_btn)
	map = MapView.new()
	map.setup(true, Vector2(460, 460))
	map.waypoint_clicked.connect(travel)
	box.add_child(map)
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(340, 110)
	box.add_child(scroll)
	_rows = VBoxContainer.new()
	_rows.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(_rows)
	set_anchors_and_offsets_preset(Control.PRESET_CENTER, Control.PRESET_MODE_MINSIZE)
	state.waypoints_changed.connect(refresh)
	refresh()


func toggle() -> void:
	visible = not visible
	if visible:
		refresh()


func close() -> void:
	visible = false


func set_location(region_id: String, pos: Vector2) -> void:
	_current = region_id
	_current_pos = pos


func refresh() -> void:
	for c in _rows.get_children():
		c.queue_free()
	var list := Travel.waypoint_list(_regions, _state.waypoints)
	if list.is_empty():
		var none := Label.new()
		none.text = "No waypoints discovered yet. Explore the world to find them."
		none.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		none.custom_minimum_size.x = 280
		_rows.add_child(none)
		return
	var last := ""
	for w in list:
		if w.region != last:
			last = w.region
			var h := Label.new()
			h.text = Travel.pretty(w.region)
			h.add_theme_color_override("font_color", Color("#E0C060"))
			_rows.add_child(h)
		var b := Button.new()
		b.text = w.name
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.pressed.connect(travel.bind(w.id))
		_rows.add_child(b)


func travel(waypoint_id: String) -> void:
	_net.request_errors("teleport", {"id": waypoint_id}, func(e: Dictionary) -> void:
		failed.emit(Travel.error_text(str(e.get("code", "")), str(e.get("msg", "")))))
	close()
