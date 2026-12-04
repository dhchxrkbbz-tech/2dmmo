class_name MobWalk
extends RefCounted
## Test helper: a raw walker connection (dev cheats on) jumps to the nearest skeleton spawn in the world.

const SKELETON_SPAWN := [625.0, 1085.0]


static func walk(walker: Node, _enter: Dictionary, tree: SceneTree) -> void:
	walker.send("dev_goto", {"region": "haelion", "x": SKELETON_SPAWN[0], "z": SKELETON_SPAWN[1]})
	await tree.create_timer(1.0).timeout
