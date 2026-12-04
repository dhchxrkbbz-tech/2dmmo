class_name Minimap
extends MapView
## HUD minimap (top right): region map around the player with +/- zoom buttons and mouse wheel.


func setup_mini() -> void:
	setup(false, MapView.MINI_SIZE)
	set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT, Control.PRESET_MODE_MINSIZE, 16)
	grow_horizontal = Control.GROW_DIRECTION_BEGIN
	for i in 2:
		var b := Button.new()
		b.text = "+" if i == 0 else "-"
		b.focus_mode = Control.FOCUS_NONE
		b.custom_minimum_size = Vector2(22, 22)
		b.position = Vector2(MapView.MINI_SIZE.x - 26, 4 + i * 26)
		b.pressed.connect(zoom_by.bind(1 if i == 1 else -1))
		add_child(b)


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			zoom_by(-1)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			zoom_by(1)
