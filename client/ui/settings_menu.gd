class_name SettingsMenu
extends PanelContainer
## Settings (Esc): graphics, audio, read-only key list, Log out / Quit. Values live in the
## GameSettings autoload and persist to user://settings.cfg.

const BINDINGS := [
	["Move", "W A S D"],
	["Select target", "Left mouse button (crosshair)"],
	["Clear target", "Esc"],
	["Auto-attack on / off", "1"],
	["Abilities", "2 - 9 (bar order)"],
	["Sprint (hold, uses stamina)", "Shift"],
	["Jump", "Space"],
	["Character", "C"],
	["Inventory", "I"],
	["Quest log", "L"],
	["Map / teleport", "M"],
	["Friends", "O"],
	["Arena", "K"],
	["Enter / leave dungeon (at a portal)", "G"],
	["Key list", "F1"],
	["Pick up loot", "Z (or click)"],
	["Talk to NPC", "T (or click)"],
	["Show loot names", "Alt"],
	["Chat", "Enter (Esc leaves the input)"],
	["Player menu", "Right-click a player / click a chat name"],
	["Close window / settings", "Esc"],
]

var _state: PlayerState
var _net: Node
var _gs: Node
var _mode: OptionButton
var _res: OptionButton
var _vsync: CheckBox
var _shadows: CheckBox
var _fsr: CheckBox
var _msaa: OptionButton
var _quality: OptionButton
var _scale: HSlider
var _scale_label: Label
var _sliders := {}


func setup(state: PlayerState, net: Node) -> void:
	_state = state
	_net = net
	_gs = get_node_or_null("/root/GameSettings")
	visible = false
	mouse_filter = Control.MOUSE_FILTER_STOP
	custom_minimum_size = Vector2(440, 0)
	var box := VBoxContainer.new()
	add_child(box)
	var title := Label.new()
	title.text = "Settings"
	title.add_theme_font_size_override("font_size", 18)
	box.add_child(title)
	var tabs := TabContainer.new()
	box.add_child(tabs)
	tabs.add_child(_graphics_tab())
	tabs.add_child(_audio_tab())
	tabs.add_child(_controls_tab())
	var row := HBoxContainer.new()
	box.add_child(row)
	_button(row, "Log out", _log_out)
	_button(row, "Quit game", func() -> void: get_tree().quit())
	var spacer := Control.new()
	spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(spacer)
	_button(row, "Close", close)
	set_anchors_and_offsets_preset(Control.PRESET_CENTER, Control.PRESET_MODE_MINSIZE)
	_load_controls()


func toggle() -> void:
	if visible:
		close()
	else:
		_load_controls()
		visible = true
		Sfx.play("ui_open")


func close() -> void:
	if visible:
		visible = false
		_save()


func is_open() -> bool:
	return visible


func _log_out() -> void:
	close()
	_net.close()


func _save() -> void:
	if _gs != null:
		_gs.save()


func _apply(section: String, key: String, value: Variant) -> void:
	if _gs != null:
		_gs.set_value(section, key, value)


func _graphics_tab() -> Control:
	var t := VBoxContainer.new()
	t.name = "Graphics"
	_mode = OptionButton.new()
	for m in SettingsStore.WINDOW_MODES:
		_mode.add_item(m)
	_mode.item_selected.connect(func(i: int) -> void:
		_apply("graphics", "window_mode", i)
		_res.disabled = i != 0
		_save())
	_row(t, "Window mode", _mode)
	_res = OptionButton.new()
	for r in SettingsStore.RESOLUTIONS:
		_res.add_item(SettingsStore.resolution_label(r))
	_res.item_selected.connect(func(i: int) -> void:
		_apply("graphics", "resolution", i)
		_save())
	_row(t, "Resolution", _res)
	_quality = OptionButton.new()
	for q in Quality.NAMES:
		_quality.add_item(q)
	_quality.item_selected.connect(func(i: int) -> void:
		_apply("graphics", "quality", i)
		_load_controls()
		_save())
	_row(t, "Quality preset", _quality)
	_vsync = _check(t, "Vertical sync", "vsync")
	_shadows = _check(t, "Shadows", "shadows")
	_msaa = OptionButton.new()
	for m in SettingsStore.MSAA_MODES:
		_msaa.add_item(m)
	_msaa.item_selected.connect(func(i: int) -> void:
		_apply("graphics", "msaa", i)
		_save())
	_row(t, "Anti-aliasing (MSAA)", _msaa)
	_scale = HSlider.new()
	_scale.min_value = SettingsStore.SCALE_MIN
	_scale.max_value = 1.0
	_scale.step = 0.05
	_scale.custom_minimum_size.x = 160
	_scale_label = Label.new()
	_scale.value_changed.connect(func(v: float) -> void:
		_scale_label.text = "%d%%" % roundi(v * 100.0)
		_apply("graphics", "render_scale", v))
	_scale.drag_ended.connect(func(_c: bool) -> void: _save())
	var sc := HBoxContainer.new()
	sc.add_child(_scale)
	sc.add_child(_scale_label)
	_row(t, "Render scale", sc)
	_fsr = _check(t, "FSR 2 upscaling (render scale below 100%)", "fsr")
	return t


func _audio_tab() -> Control:
	var t := VBoxContainer.new()
	t.name = "Audio"
	for k in ["master", "music", "sfx"]:
		var s := HSlider.new()
		s.min_value = 0.0
		s.max_value = 1.0
		s.step = 0.01
		s.custom_minimum_size.x = 200
		s.value_changed.connect(func(v: float) -> void: _apply("audio", k, v))
		s.drag_ended.connect(func(_c: bool) -> void:
			_save()
			if k != "music":
				Sfx.play("ui_click"))
		_sliders[k] = s
		_row(t, {"master": "Master volume", "music": "Music volume", "sfx": "Effects volume"}[k], s)
	return t


func _controls_tab() -> Control:
	var t := VBoxContainer.new()
	t.name = "Controls"
	for b in BINDINGS:
		var r := HBoxContainer.new()
		var a := Label.new()
		a.text = b[0]
		a.custom_minimum_size.x = 170
		r.add_child(a)
		var k := Label.new()
		k.text = b[1]
		k.modulate = Color(1, 0.9, 0.6)
		r.add_child(k)
		t.add_child(r)
	return t


func _load_controls() -> void:
	var v: Dictionary = _gs.values if _gs != null else SettingsStore.defaults()
	_mode.select(v.graphics.window_mode)
	_res.select(v.graphics.resolution)
	_res.disabled = v.graphics.window_mode != 0
	_vsync.set_pressed_no_signal(v.graphics.vsync)
	_shadows.set_pressed_no_signal(v.graphics.shadows)
	_fsr.set_pressed_no_signal(v.graphics.fsr)
	_msaa.select(v.graphics.msaa)
	_quality.select(v.graphics.quality)
	_scale.set_value_no_signal(v.graphics.render_scale)
	_scale_label.text = "%d%%" % roundi(v.graphics.render_scale * 100.0)
	for k in _sliders:
		_sliders[k].set_value_no_signal(v.audio[k])


func _check(parent: Container, text: String, key: String) -> CheckBox:
	var c := CheckBox.new()
	c.text = text
	c.toggled.connect(func(on: bool) -> void:
		_apply("graphics", key, on)
		_save())
	parent.add_child(c)
	return c


func _row(parent: Container, label: String, control: Control) -> void:
	var r := HBoxContainer.new()
	var l := Label.new()
	l.text = label
	l.custom_minimum_size.x = 170
	r.add_child(l)
	r.add_child(control)
	parent.add_child(r)


func _button(row: Container, text: String, cb: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.pressed.connect(func() -> void:
		Sfx.play("ui_click")
		cb.call())
	row.add_child(b)
	return b
