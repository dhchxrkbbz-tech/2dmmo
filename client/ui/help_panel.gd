class_name HelpPanel
extends PanelContainer
## F1: list of all hotkeys (same table as the settings Controls tab).


func setup() -> void:
	visible = false
	mouse_filter = Control.MOUSE_FILTER_STOP
	var box := VBoxContainer.new()
	add_child(box)
	var title := Label.new()
	title.text = "Keys (F1)"
	title.add_theme_font_size_override("font_size", 18)
	box.add_child(title)
	for b in SettingsMenu.BINDINGS:
		var r := HBoxContainer.new()
		var a := Label.new()
		a.text = b[0]
		a.custom_minimum_size.x = 170
		r.add_child(a)
		var k := Label.new()
		k.text = b[1]
		k.modulate = Color(1, 0.9, 0.6)
		r.add_child(k)
		box.add_child(r)
	var close := Button.new()
	close.text = "Close"
	close.pressed.connect(toggle)
	box.add_child(close)
	set_anchors_and_offsets_preset(Control.PRESET_CENTER, Control.PRESET_MODE_MINSIZE)


func toggle() -> void:
	visible = not visible
	if visible:
		Sfx.play("ui_open")
