class_name ProjectileFx
extends Node3D
## One flying projectile: arrow model or magic orb, particle trail, impact effect. `spawn` flies to a point in a fixed
## time (the arc is visual only); `launch` (S-053) flies straight along a direction at a speed for `range` metres
## until `finish` is called with the server's end point. Arrows stay stuck in the target (or the ground) for a few
## seconds, then shrink away.

enum Kind { ARROW, HOLY, DARK }

const STICK_S := 2.5
const SHRINK_S := 0.4
const HOLY_CORE := Color(1.0, 0.93, 0.7)
const HOLY_RIM := Color(0.3, 0.55, 1.0)
const DARK_CORE := Color(0.55, 0.15, 0.85)
const DARK_RIM := Color(0.1, 0.02, 0.2)

var kind := Kind.ARROW
var strong := false
var _from := Vector3.ZERO
var _to := Vector3.ZERO
var _arc := 0.0
var _body: Node3D
var _trail: GPUParticles3D
var _target: Node3D
var _last := Vector3.ZERO
var _dir := Vector3.ZERO
var _speed := 0.0
var _range := 0.0
var _flown := 0.0
var _ended := false


static func spawn(parent: Node3D, k: Kind, from: Vector3, to: Vector3, dur: float, is_strong: bool, target: Node3D) -> ProjectileFx:
	var fx := ProjectileFx.new()
	fx.kind = k
	fx.strong = is_strong
	fx._from = from
	fx._to = to
	fx._target = target
	fx._arc = clampf(from.distance_to(to) * 0.035, 0.08, 0.8) if k == Kind.ARROW else 0.0
	parent.add_child(fx)
	fx.position = from
	fx._build()
	var t := fx.create_tween()
	t.tween_method(fx._step, 0.0, 1.0, dur)
	t.tween_callback(fx._arrive)
	return fx


## Server projectile: straight flight from `from` along the horizontal `dir`; no homing, no stop at the cast target.
static func launch(parent: Node3D, k: Kind, from: Vector3, dir: Vector3, speed: float, range_m: float, is_strong: bool) -> ProjectileFx:
	var fx := ProjectileFx.new()
	fx.kind = k
	fx.strong = is_strong
	fx._from = from
	fx._to = from + dir * range_m
	fx._dir = dir
	fx._speed = speed
	fx._range = range_m
	parent.add_child(fx)
	fx.position = from
	fx._build()
	if k == Kind.ARROW:
		fx.global_transform.basis = Basis.looking_at(dir, Vector3.UP)
	return fx


func _process(delta: float) -> void:
	if _speed <= 0.0 or _ended:
		return
	_flown = minf(_flown + _speed * delta, _range)
	position = _from + _dir * _flown
	if _flown >= _range and not has_meta("waiting"):
		set_meta("waiting", true)
		get_tree().create_timer(1.5).timeout.connect(_expire)


func _expire() -> void:
	if is_instance_valid(self) and not _ended:
		finish(position, "range", null)


## Ends a server projectile at `at` (`why`: hit / blocked / range); `target` is the node hit.
func finish(at: Vector3, why: String, target: Node3D) -> void:
	if _ended:
		return
	_ended = true
	position = at
	_to = at
	if why == "range":
		if _trail != null:
			_trail.emitting = false
		var t := create_tween()
		t.tween_property(_body, "scale", Vector3.ONE * 0.001, 0.25)
		t.tween_callback(queue_free)
		return
	_target = target if why == "hit" else null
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
	_last = _from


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


func _pos_at(f: float) -> Vector3:
	return _from.lerp(_to, f) + Vector3(0, sin(PI * f) * _arc, 0)


func _step(f: float) -> void:
	var p := _pos_at(f)
	position = p
	var d := _pos_at(minf(f + 0.02, 1.0)) - p
	if kind == Kind.ARROW and d.length_squared() > 0.000001:
		global_transform.basis = Basis.looking_at(d.normalized(), Vector3.UP)


func _arrive() -> void:
	var at := _to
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
