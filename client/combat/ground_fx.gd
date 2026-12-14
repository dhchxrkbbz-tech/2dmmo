class_name GroundFx
extends Node3D
## Area effects on the ground: heal circle (ring decal + rising motes), arrow rain (volley falling into the circle) and a generic pulse.

const RAIN_ARROWS := 18
const FALL_S := 0.32
const VOLLEY_S := 0.9
const HEAL_S := 1.8
const GREEN := Color(0.45, 1.0, 0.55)
const GOLD := Color(1.0, 0.85, 0.35)
const BLUE := Color(0.35, 0.6, 1.0)

var _decal: MeshInstance3D
var _mat: ShaderMaterial


static func heal_circle(parent: Node3D, at: Vector3, radius: float) -> void:
	var fx := _make(parent, at, radius, GREEN, GOLD)
	fx._mat.set_shader_parameter("alpha", 0.0)
	var mote := VfxAssets.emitter({"amount": clampi(int(radius * 12.0), 16, 80), "life": 1.1, "size": 0.18, "speed": 0.5,
		"dir": Vector3.UP, "spread": 8.0, "gravity": Vector3(0, 1.4, 0), "ring_radius": radius * 0.95, "ring_inner": 0.0,
		"color": Color(0.7, 1.0, 0.6, 0.9), "end_color": GOLD, "world_space": true, "shrink": 0.5})
	if VfxAssets.try_acquire(mote):
		fx.add_child(mote)
		mote.emitting = true
		var stop := fx.create_tween()
		stop.tween_interval(HEAL_S - 0.6)
		stop.tween_callback(func() -> void: mote.emitting = false)
	else:
		mote.free()
	var t := fx.create_tween()
	t.tween_property(fx._mat, "shader_parameter/alpha", 1.0, 0.35)
	t.tween_interval(HEAL_S - 0.95)
	t.tween_property(fx._mat, "shader_parameter/alpha", 0.0, 0.6)
	t.tween_callback(fx.queue_free)


static func arrow_rain(parent: Node3D, at: Vector3, radius: float) -> void:
	var fx := _make(parent, at, radius, BLUE, GOLD)
	fx._mat.set_shader_parameter("alpha", 0.0)
	var rng := RandomNumberGenerator.new()
	rng.randomize()
	var arrows: Array[Node3D] = []
	for i in RAIN_ARROWS:
		var a := VfxAssets.arrow_instance()
		if a == null:
			break
		var ang := rng.randf() * TAU
		var r := sqrt(rng.randf()) * radius * 0.92
		var land := Vector3(cos(ang) * r, 0.02, sin(ang) * r)
		var lean := Vector3(rng.randf_range(-0.8, 0.8), 0.0, rng.randf_range(-0.8, 0.8))
		var start := land + Vector3(0, 9.0, 0) - lean * 3.0
		a.visible = false
		fx.add_child(a)
		a.position = start
		a.basis = Basis.looking_at((land - start).normalized(), Vector3.RIGHT)
		arrows.append(a)
		var delay := VOLLEY_S * float(i) / RAIN_ARROWS + rng.randf() * 0.08
		var t := a.create_tween()
		t.tween_interval(delay)
		t.tween_callback(a.set_visible.bind(true))
		t.tween_property(a, "position", land, FALL_S).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
		if i % 3 == 0:
			t.tween_callback(func() -> void:
				VfxAssets.burst(fx, land + Vector3(0, 0.05, 0), {"amount": 6, "life": 0.35, "size": 0.14, "speed": 1.6,
					"spread": 70.0, "gravity": Vector3(0, -5, 0), "color": Color(0.85, 0.8, 0.65, 0.7), "additive": false}))
	var life := VOLLEY_S + FALL_S + 2.0
	var t := fx.create_tween()
	t.tween_property(fx._mat, "shader_parameter/alpha", 0.8, 0.25)
	t.tween_interval(VOLLEY_S + FALL_S - 0.25)
	t.tween_property(fx._mat, "shader_parameter/alpha", 0.0, 0.5)
	t.tween_interval(life - VOLLEY_S - FALL_S - 0.5 - 0.4)
	t.tween_callback(func() -> void:
		for a in arrows:
			if is_instance_valid(a):
				a.create_tween().tween_property(a, "scale", Vector3.ONE * 0.001, 0.4))
	t.tween_interval(0.45)
	t.tween_callback(fx.queue_free)


## Short flash ring of a damaging area (cleave, whirlwind, nova ...).
static func pulse(parent: Node3D, at: Vector3, radius: float, color: Color) -> void:
	var fx := _make(parent, at, radius, color, GOLD)
	fx._mat.set_shader_parameter("alpha", 0.0)
	var t := fx.create_tween()
	t.tween_property(fx._mat, "shader_parameter/alpha", 0.9, 0.1)
	t.tween_property(fx._mat, "shader_parameter/alpha", 0.0, 0.45)
	t.tween_callback(fx.queue_free)


static func _make(parent: Node3D, at: Vector3, radius: float, color: Color, accent: Color) -> GroundFx:
	var fx := GroundFx.new()
	parent.add_child(fx)
	fx.position = Vector3(at.x, at.y + 0.06, at.z)
	fx._decal = MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2.ONE * radius * 2.0
	q.orientation = PlaneMesh.FACE_Y
	fx._decal.mesh = q
	fx._mat = VfxAssets.shader_material("ground")
	fx._mat.set_shader_parameter("color", color)
	fx._mat.set_shader_parameter("accent", accent)
	fx._decal.material_override = fx._mat
	fx._decal.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	fx.add_child(fx._decal)
	return fx
