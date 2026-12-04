extends Node
## Screen flow: Login -> CharSelect -> World. A lost connection shows the reconnect dialog
## (ConnectionGuard); after a reconnect the flow resumes at character select or login.

const WORLD_SCENE := preload("res://world/world.tscn")

var screen: Node
var guard: ConnectionGuard


func _ready() -> void:
	print("Haelion client %s" % ProjectSettings.get_setting("application/config/version"))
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
