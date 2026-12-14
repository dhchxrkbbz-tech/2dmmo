class_name ProjectileFx
extends Node3D
## One flying projectile (protocol 2): arrow model or magic orb with a particle trail and an impact effect. The server
## projectile homes on its target entity: `launch` flies toward the live goal point at the server's speed until `finish`
## is called with the end point of `proj_end`. Arrows stay stuck in the target (or the ground) for a few seconds, then
## shrink away.

enum Kind { ARROW, HOLY, DARK }

const STICK_S := 2.5
const SHRINK_S := 0.4
const HOLY_CORE := Color(1.0, 0.93, 0.7)
const HOLY_RIM := Color(0.3, 0.55, 1.0)
const DARK_CORE := Color(0.55, 0.15, 0.85)
const DARK_RIM := Color(0.1, 0.02, 0.2)

var kind := Kind.ARROW
var strong := false
var goal := Callable()  ## () -> Vector3 current aim point of the target (chest height); empty = fly on to the last one
var _body: Node3D
var _trail: GPUParticles3D
var _target: Node3D
var _speed := 0.0
var _goal := Vector3.ZERO
var _ended := false


## Homing server projectile from `from` toward `goal_fn()` at `speed` m/s.
static func launch(parent: Node3D, k: Kind, from: Vector3, goal_fn: Callable, speed: float, is_strong: bool) -> ProjectileFx:
	var fx := ProjectileFx.new()
	fx.kind = k
	fx.strong = is_strong
	fx.goal = goal_fn
	fx._speed = speed
	fx._goal = goal_fn.call() if goal_fn.is_valid() else from
	parent.add_child(fx)
	fx.position = from
	fx._build()
	fx._aim(fx._goal - from)
	return fx


func _process(delta: float) -> void:
	if _speed <= 0.0 or _ended:
		return
	if goal.is_valid():
		_goal = goal.call()
	var d := _goal - position
	var step := _speed * delta
	if d.length() > step:
		position += d.normalized() * step
		_aim(d)
	else:
		position = _goal


func _aim(d: Vector3) -> void:
	if kind == Kind.ARROW and d.length_squared() > 0.000001:
		global_transform.basis = Basis.looking_at(d.normalized(), Vector3.UP)


## Ends a server projectile at `at` (`why`: hit / lost / range); `target` is the node hit.
func finish(at: Vector3, why: String, target: Node3D) -> void:
	if _ended:
		return
	_ended = true
	position = at
	if why != "hit":
		if _trail != null:
			_trail.emitting = false
		var t := create_tween()
		t.tween_property(_body, "scale", Vector3.ONE * 0.001, 0.25)
		t.tween_callback(queue_free)
		return
	_target = target
	_arrive()


func _build() -> void:
	match kind:
		Kind.ARROW:
			_body = VfxAssets.arrow_instance()
			if _body == null:
				_body = _orb(HOLY_CORE, HOLY_RIM, 0.1)
		Kind.HOLY:
			_body = _orb(HOLY_CORE, HOLY_RIM, 0.2 if strong else 0.15)
		Kind.DARK:
			_body = _orb(DARK_CORE, DARK_RIM, 0.2)
	add_child(_body)
	var p := _trail_params()
	_trail = VfxAssets.emitter(p)
	if VfxAssets.try_acquire(_trail):
		add_child(_trail)
		_trail.emitting = true
		if kind == Kind.ARROW:
			_trail.position = Vector3(0, 0, -0.3)
	else:
		_trail.free()
		_trail = null


func _trail_params() -> Dictionary:
	match kind:
		Kind.ARROW:
			var c := Color(1.0, 0.85, 0.45, 0.8) if strong else Color(0.8, 0.9, 1.0, 0.45)
			return {"amount": 36 if strong else 14, "life": 0.35, "size": 0.16 if strong else 0.07, "speed": 0.15,
				"spread": 180.0, "color": c, "world_space": true, "sphere": 0.02}
		Kind.HOLY:
			return {"amount": 32, "life": 0.45, "size": 0.2, "speed": 0.4, "spread": 180.0, "sphere": 0.06,
				"color": Color(1.0, 0.85, 0.45, 0.9), "end_color": HOLY_RIM, "world_space": true}
	return {"amount": 28, "life": 0.5, "size": 0.22, "speed": 0.5, "spread": 180.0, "sphere": 0.07, "additive": false,
		"color": Color(0.45, 0.1, 0.65, 0.85), "end_color": DARK_RIM, "world_space": true, "gravity": Vector3(0, 0.6, 0)}


static func _orb(core: Color, rim: Color, radius: float) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var s := SphereMesh.new()
	s.radius = radius
	s.height = radius * 2.0
	s.radial_segments = 16
	s.rings = 8
	mi.mesh = s
	var m := VfxAssets.shader_material("orb")
	m.set_shader_parameter("core_color", core)
	m.set_shader_parameter("rim_color", rim)
	m.set_shader_parameter("intensity", 1.6)
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mi


func _arrive() -> void:
	var at := position
	if _trail != null:
		_trail.emitting = false
	match kind:
		Kind.ARROW:
			VfxAssets.burst(get_parent(), at, {"amount": 10, "life": 0.4, "size": 0.12, "speed": 2.2, "spread": 70.0,
				"dir": Vector3.UP, "gravity": Vector3(0, -7, 0), "color": Color(0.9, 0.85, 0.7, 0.8), "additive": false})
			if strong:
				VfxAssets.burst(get_parent(), at, {"amount": 12, "life": 0.3, "size": 0.07, "speed": 4.0, "spread": 180.0,
					"gravity": Vector3(0, -9, 0), "color": Color(1.0, 0.8, 0.35, 1.0)})
			_stick()
			return
		Kind.HOLY:
			_magic_burst(at, Color(1.0, 0.85, 0.45, 0.9), HOLY_RIM, true)
		Kind.DARK:
			_magic_burst(at, Color(0.55, 0.15, 0.85, 0.9), DARK_RIM, false)
	_body.visible = false
	var t := create_tween()
	t.tween_interval(0.8)
	t.tween_callback(queue_free)


func _magic_burst(at: Vector3, c: Color, end_c: Color, additive: bool) -> void:
	VfxAssets.burst(get_parent(), at, {"amount": 22, "life": 0.5, "size": 0.2, "speed": 3.0, "spread": 180.0,
		"gravity": Vector3(0, -1.5, 0), "color": c, "end_color": end_c, "additive": additive, "damping": 2.0})
	var flash := _orb(c, end_c, 0.3)
	get_parent().add_child(flash)
	flash.position = at
	var t := flash.create_tween().set_parallel(true)
	t.tween_property(flash, "scale", Vector3.ONE * 2.4, 0.22)
	t.tween_property(flash.material_override, "shader_parameter/intensity", 0.0, 0.22)
	t.chain().tween_callback(flash.queue_free)


func _stick() -> void:
	var dir := -global_transform.basis.z
	global_position += dir * 0.18
	if is_instance_valid(_target) and _target.is_inside_tree():
		reparent(_target, true)
	var t := create_tween()
	t.tween_interval(STICK_S)
	t.tween_property(self, "scale", scale * 0.001, SHRINK_S)
	t.tween_callback(queue_free)
