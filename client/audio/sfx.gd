class_name Sfx
extends RefCounted
## One-line sound trigger usable from any node or test: `Sfx.play("ui_click")`.
## A no-op while the AudioManager autoload is absent (unit tests, headless runs).


static func play(event: String) -> void:
	var loop := Engine.get_main_loop() as SceneTree
	if loop == null:
		return
	var am := loop.root.get_node_or_null("AudioManager")
	if am != null:
		am.play_sfx(event)
