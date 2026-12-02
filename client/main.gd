extends Node
## Screen flow: Login -> CharSelect -> World. Server disconnects return to Login.

const VERSION := "0.1.0"
const WORLD_SCENE := preload("res://world/world.tscn")

var screen: Node


func _ready() -> void:
	print("Haelion client %s" % VERSION)
	Net.disconnected.connect(_on_disconnected)
	Net.connected.connect(func() -> void: _show_login(""))
	_show_login("Connecting...")
	_connect()


func _connect() -> void:
	if Net.connect_to_server() != OK:
		_show_login("Cannot reach the server.")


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
		_connect())
	_switch(s)


func _enter_world(data: Dictionary) -> void:
	var w: World = WORLD_SCENE.instantiate()
	w.setup(data)
	_switch(w)


func _on_disconnected(code: int, _reason: String) -> void:
	if code == Net.CLOSE_KICKED:
		_show_login("You were disconnected by the server. Reconnecting in 3 seconds...")
	else:
		_show_login("Disconnected from the server. Retrying in 3 seconds...")
	await get_tree().create_timer(3.0).timeout
	if not Net.is_ready():
		_connect()
