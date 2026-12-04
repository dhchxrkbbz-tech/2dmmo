class_name MillSails
extends Node
## Spins the `Sails` node of prop_mill about its local Z axis; each instance starts at its own phase.

const SPEED := 0.25

var _sails: Node3D
var _t := 0.0


## Adds a spinner for the model's `Sails` child; returns the number of spinners added.
static func attach(model: Node, id: String, phase: float) -> int:
	if id != "mill":
		return 0
	var sails := model.find_child("Sails", true, false) as Node3D
	if sails == null:
		return 0
	var s := MillSails.new()
	s._sails = sails
	s._t = phase
	model.add_child(s)
	return 1


func _process(delta: float) -> void:
	_t += delta * SPEED
	_sails.rotation.z = _t
