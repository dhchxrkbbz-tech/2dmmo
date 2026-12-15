extends Node
## Autoload `GameSettings`: loads user://settings.cfg at startup and applies it (window, vsync, MSAA,
## render scale, shadows of every light that enters the tree, audio buses). The settings menu edits it.

signal changed

var values := {}


func _ready() -> void:
	values = SettingsStore.load_values()
	get_tree().node_added.connect(_on_node_added)
	apply_all()


func set_value(section: String, key: String, value: Variant) -> void:
	values[section][key] = value
	if section == "graphics" and key == "quality":
		var q := Quality.preset(int(value))
		values.graphics.msaa = q.msaa
		values.graphics.shadows = q.shadows
	values = SettingsStore.sanitize(values)
	if section == "audio":
		_apply_audio()
	else:
		_apply_graphics(key == "window_mode" or key == "resolution")
	changed.emit()


func save() -> void:
	SettingsStore.save_values(values)


func apply_all() -> void:
	_apply_audio()
	_apply_graphics()


func _apply_audio() -> void:
	AudioBuses.ensure()
	for k in values.audio:
		AudioBuses.set_linear(k.capitalize() if k != "sfx" else "SFX", values.audio[k])


func _apply_graphics(window: bool = true) -> void:
	var g: Dictionary = values.graphics
	if window:
		_apply_window(g)
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if g.vsync else DisplayServer.VSYNC_DISABLED)
	var vp := get_tree().root
	vp.msaa_3d = SettingsStore.msaa_enum(g.msaa)
	vp.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2 if g.fsr and g.render_scale < 1.0 else Viewport.SCALING_3D_MODE_BILINEAR
	vp.scaling_3d_scale = g.render_scale
	Wind.set_quality(Quality.preset(g.quality).fx)
	_apply_shadows(get_tree().root)


func _apply_window(g: Dictionary) -> void:
	match int(g.window_mode):
		0:
			DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED)
			var r: Vector2i = SettingsStore.RESOLUTIONS[g.resolution]
			var screen := DisplayServer.screen_get_size()
			r = Vector2i(mini(r.x, screen.x), mini(r.y, screen.y))
			DisplayServer.window_set_size(r)
			DisplayServer.window_set_position(DisplayServer.screen_get_position() + (screen - r) / 2)
		1:
			DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN)
		2:
			DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_EXCLUSIVE_FULLSCREEN)


## Lights keep their authored shadow flag in meta so that switching shadows back on restores it.
func _apply_shadows(n: Node) -> void:
	if n is Light3D:
		if not n.has_meta("shadow_default"):
			n.set_meta("shadow_default", n.shadow_enabled)
		n.shadow_enabled = bool(values.graphics.shadows) and bool(n.get_meta("shadow_default"))
	for c in n.get_children():
		_apply_shadows(c)


func _on_node_added(n: Node) -> void:
	if n is Light3D:
		_apply_shadows(n)
