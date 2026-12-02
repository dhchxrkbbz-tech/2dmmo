class_name World
extends Node3D
## Placeholder world scene; C-004 builds the real one from the world_enter data.

var enter_data: Dictionary = {}


func setup(data: Dictionary) -> void:
	enter_data = data


func _ready() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	var l := Label.new()
	l.text = "In world: region %s, entity %s" % [enter_data.get("region", "?"), enter_data.get("you", "?")]
	l.position = Vector2(16, 16)
	layer.add_child(l)
