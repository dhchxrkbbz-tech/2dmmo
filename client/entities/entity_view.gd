class_name EntityView
extends Node3D
## Visual for a player or mob: humanoid_base.glb (mobs tinted) + animation from server state.

const MODEL := "res://assets/generated/characters/humanoid_base.glb"
const ANIM_FOR_STATE := {
	"idle": "idle", "move": "run", "attack": "attack", "cast": "cast", "dodge": "roll", "dead": "death",
}
const LOOPED := ["idle", "run"]
const MOB_TINT := Color(0.62, 0.78, 0.55)

var _anim: AnimationPlayer
var _current := ""


func setup(kind: String) -> void:
	var scene := load(MODEL) as PackedScene
	if scene == null:
		return
	var model := scene.instantiate() as Node3D
	add_child(model)
	_anim = _find_player(model)
	if _anim != null:
		for n in _anim.get_animation_list():
			if _short(n) in LOOPED:
				_anim.get_animation(n).loop_mode = Animation.LOOP_LINEAR
	if kind == "mob":
		model.scale = Vector3.ONE * 0.9
		_tint(model, MOB_TINT)
	set_state("idle")


func set_state(state: String) -> void:
	var want: String = ANIM_FOR_STATE.get(state, "idle")
	if want == _current or _anim == null:
		return
	for n in _anim.get_animation_list():
		if _short(n) == want:
			_current = want
			_anim.play(n, 0.12)
			return


func current_animation() -> String:
	return _current


func _short(n: String) -> String:
	return n.get_slice("/", n.get_slice_count("/") - 1).get_slice("|", n.get_slice_count("|") - 1).to_lower()


func _find_player(n: Node) -> AnimationPlayer:
	if n is AnimationPlayer:
		return n
	for c in n.get_children():
		var r := _find_player(c)
		if r != null:
			return r
	return null


func _tint(n: Node, color: Color) -> void:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			var m := mi.get_active_material(i)
			if m is BaseMaterial3D:
				var c := (m as BaseMaterial3D).duplicate() as BaseMaterial3D
				c.albedo_color = c.albedo_color * color
				mi.set_surface_override_material(i, c)
	for c in n.get_children():
		_tint(c, color)
