class_name ScreenBase
extends Control
## Shared helpers for full-screen UI panels built in code.

var _status: Label


func _build_frame(title: String) -> VBoxContainer:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	var center := CenterContainer.new()
	center.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(center)
	var panel := PanelContainer.new()
	panel.custom_minimum_size = Vector2(380, 0)
	center.add_child(panel)
	var margin := MarginContainer.new()
	for side in ["left", "right", "top", "bottom"]:
		margin.add_theme_constant_override("margin_" + side, 20)
	panel.add_child(margin)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 10)
	margin.add_child(box)
	var head := Label.new()
	head.text = title
	head.add_theme_font_size_override("font_size", 28)
	head.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(head)
	return box


func _add_status(box: VBoxContainer) -> void:
	_status = Label.new()
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	box.add_child(_status)


func _add_field(box: VBoxContainer, label: String, secret: bool = false) -> LineEdit:
	var l := Label.new()
	l.text = label
	box.add_child(l)
	var edit := LineEdit.new()
	edit.secret = secret
	box.add_child(edit)
	return edit


func _add_button(box: Container, text: String, cb: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.pressed.connect(cb)
	box.add_child(b)
	return b


func show_error(text: String) -> void:
	_status.add_theme_color_override("font_color", Color(1.0, 0.45, 0.4))
	_status.text = text


func show_info(text: String) -> void:
	_status.add_theme_color_override("font_color", Color(0.8, 0.85, 0.9))
	_status.text = text


func _reply_error(t: String, d: Dictionary) -> bool:
	if t != "error":
		return false
	show_error(ErrorText.readable(str(d.get("code", "")), str(d.get("msg", ""))))
	return true
