class_name TipCard
extends PanelContainer
## Small dismissible tip card above the hotbar. Tips queue up; each auto-hides after SHOW_S.

const SHOW_S := 9.0

var tips := TipState.new()
var _queue: Array = []
var _text: Label
var _left := 0.0


func setup(tip_list: Array, char_id: int, path: String = TipState.PATH) -> void:
	tips.setup(tip_list, char_id, path)
	visible = false
	mouse_filter = Control.MOUSE_FILTER_STOP
	custom_minimum_size = Vector2(380, 0)
	var box := VBoxContainer.new()
	add_child(box)
	var head := Label.new()
	head.text = "Tip"
	head.add_theme_font_size_override("font_size", 12)
	head.add_theme_color_override("font_color", Color(1, 0.9, 0.5))
	box.add_child(head)
	_text = Label.new()
	_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_text.custom_minimum_size.x = 360
	box.add_child(_text)
	var row := HBoxContainer.new()
	box.add_child(row)
	var off := Button.new()
	off.text = "Don't show tips"
	off.pressed.connect(disable)
	row.add_child(off)
	var spacer := Control.new()
	spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(spacer)
	var ok := Button.new()
	ok.text = "Got it"
	ok.pressed.connect(dismiss)
	row.add_child(ok)
	set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM, Control.PRESET_MODE_MINSIZE)
	offset_top -= 150.0
	offset_bottom -= 150.0
	grow_horizontal = Control.GROW_DIRECTION_BOTH
	grow_vertical = Control.GROW_DIRECTION_BEGIN


## Fires a trigger; its unseen tips join the queue.
func trigger(name: String) -> void:
	_queue.append_array(tips.fire(name))
	if not visible:
		_next()


func dismiss() -> void:
	_next()


func disable() -> void:
	tips.set_disabled(true)
	_queue.clear()
	visible = false


func current_text() -> String:
	return _text.text if visible else ""


func queued() -> int:
	return _queue.size()


func _next() -> void:
	if _queue.is_empty():
		visible = false
		return
	_text.text = str(_queue.pop_front())
	_left = SHOW_S
	visible = true


func _process(delta: float) -> void:
	if visible:
		_left -= delta
		if _left <= 0.0:
			_next()
