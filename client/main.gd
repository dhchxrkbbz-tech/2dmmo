extends Node
## Screen flow: Login -> CharSelect -> World. A lost connection shows the reconnect dialog
## (ConnectionGuard); after a reconnect the flow resumes at character select or login.

const WORLD_SCENE := preload("res://world/world.tscn")

var screen: Node
var guard: ConnectionGuard


var _fps_label: Label
var _fps_t := 0.0


func _ready() -> void:
	print("Haelion client %s" % ProjectSettings.get_setting("application/config/version"))
	var layer := CanvasLayer.new()
	layer.layer = 100
	add_child(layer)
	_fps_label = Label.new()
	_fps_label.position = Vector2(8, 4)
	_fps_label.add_theme_color_override("font_outline_color", Color.BLACK)
	_fps_label.add_theme_constant_override("outline_size", 4)
	layer.add_child(_fps_label)
	if DemoDirector.requested(OS.get_cmdline_user_args(), OS.get_environment("HAELION_DEMO")):
		var demo := DemoDirector.new()
		add_child(demo)
		demo.start(self)
		return
	var dialog := ConnectionDialog.new()
	add_child(dialog)
	guard = ConnectionGuard.new()
	add_child(guard)
	guard.setup(Net, dialog)
	guard.login_required.connect(_show_login)
	guard.session_restored.connect(_show_char_select)
	_show_login("Connecting...")
	guard.start()


func _switch(node: Node) -> void:
	if screen != null:
		screen.queue_free()
	screen = node
	add_child(node)


func _show_login(status: String) -> void:
	var s := LoginScreen.new()
	s.authenticated.connect(_show_char_select)
	_switch(s)
	if status != "":
		s.show_info.call_deferred(status)


func _show_char_select() -> void:
	var s := CharSelect.new()
	s.entered.connect(_enter_world)
	s.logged_out.connect(func() -> void:
		Net.close()
		_show_login("Reconnecting...")
		guard.start())
	_switch(s)


func _enter_world(data: Dictionary) -> void:
	var w: World = WORLD_SCENE.instantiate()
	w.setup(data)
	_switch(w)


func _process(delta: float) -> void:
	var fps := Engine.get_frames_per_second()
	_fps_label.text = "FPS %d  (%.1f ms)" % [fps, 1000.0 / maxf(fps, 1.0)]
	_fps_t += delta
	if _fps_t >= 5.0:
		_fps_t = 0.0
		print("[fps] %d" % fps)


func _unhandled_key_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_F3:
		_fps_label.visible = not _fps_label.visible
