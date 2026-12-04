class_name ConnectionDialog
extends CanvasLayer
## Modal "Connection lost" box above every screen; shows the reason and the reconnect status.

signal retry_requested
signal quit_requested

var _root: Control
var _reason: Label
var _status: Label
var _retry: Button


func _ready() -> void:
	layer = 100
	_root = Control.new()
	_root.set_anchors_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_STOP
	_root.visible = false
	add_child(_root)
	var dim := ColorRect.new()
	dim.color = Color(0, 0, 0, 0.6)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	dim.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(dim)
	var panel := PanelContainer.new()
	panel.custom_minimum_size = Vector2(420, 0)
	_root.add_child(panel)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 10)
	panel.add_child(box)
	var title := Label.new()
	title.text = "Connection lost"
	title.add_theme_font_size_override("font_size", 22)
	box.add_child(title)
	_reason = Label.new()
	_reason.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	box.add_child(_reason)
	_status = Label.new()
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_status.modulate = Color(1, 0.9, 0.6)
	box.add_child(_status)
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_END
	box.add_child(row)
	_retry = Button.new()
	_retry.text = "Retry now"
	_retry.pressed.connect(func() -> void: retry_requested.emit())
	row.add_child(_retry)
	var quit := Button.new()
	quit.text = "Quit"
	quit.pressed.connect(func() -> void: quit_requested.emit())
	row.add_child(quit)
	panel.set_anchors_and_offsets_preset(Control.PRESET_CENTER, Control.PRESET_MODE_MINSIZE)


func show_lost(reason: String, status: String = "", can_retry: bool = true) -> void:
	_reason.text = reason
	_status.text = status
	_retry.visible = can_retry
	_root.visible = true


func set_status(status: String) -> void:
	_status.text = status


func hide_dialog() -> void:
	_root.visible = false


func is_open() -> bool:
	return _root != null and _root.visible


func reason_text() -> String:
	return _reason.text


func status_text() -> String:
	return _status.text
