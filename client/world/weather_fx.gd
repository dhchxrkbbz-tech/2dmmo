class_name WeatherFx
extends Node3D
## GPU rain and snow around the camera plus the wind and wetness shader globals (V-005).
## Reads a WeatherState (stepped by SkyRig); `follow(pos)` moves the emitters; `apply_quality` sets the budgets.

const BOX := Vector3(11.0, 0.0, 11.0)
const HEIGHT := 12.0
const RAIN_FULL := 1.5

var state: WeatherState
var rain: GPUParticles3D
var snow: GPUParticles3D
var rain_max := 1800
var snow_max := 1000
var _last_wind := Vector3(-9, -9, -9)


func setup(s: WeatherState) -> void:
	state = s
	rain = _make(rain_max, 0.7, _rain_mesh(), Vector3(0, -22, 0), 10.0)
	snow = _make(snow_max, 7.0, _snow_mesh(), Vector3(0, -1.0, 0), 0.3)
	rain.name = "Rain"
	snow.name = "Snow"
	add_child(rain)
	add_child(snow)


func apply_quality(q: Dictionary) -> void:
	rain_max = int(q.rain)
	snow_max = int(q.snow)
	rain.amount = maxi(rain_max, 1)
	snow.amount = maxi(snow_max, 1)


func follow(pos: Vector3) -> void:
	global_position = pos + Vector3(0, HEIGHT, 0)


func _process(_dt: float) -> void:
	if state == null:
		return
	var c := state.cur
	rain.amount_ratio = clampf(c.rain / RAIN_FULL, 0.0, 1.0)
	rain.emitting = c.rain > 0.02
	snow.amount_ratio = clampf(c.snow, 0.0, 1.0)
	snow.emitting = c.snow > 0.02
	RenderingServer.global_shader_parameter_set("wetness", clampf(c.wet, 0.0, 1.0))
	if state.received:
		var w := Vector3(c.wind_x, c.wind_z, c.wind_s)
		if not w.is_equal_approx(_last_wind):
			_last_wind = w
			Wind.set_wind(state.wind(), c.wind_s)
			_lean(rain, Vector3(0, -22, 0), 14.0)
			_lean(snow, Vector3(0, -1.0, 0), 3.0)


func _lean(p: GPUParticles3D, g: Vector3, k: float) -> void:
	var m := p.process_material as ParticleProcessMaterial
	m.gravity = g + Vector3(state.cur.wind_x, 0, state.cur.wind_z) * state.cur.wind_s * k


func _make(count: int, life: float, mesh: Mesh, gravity: Vector3, spread_v: float) -> GPUParticles3D:
	var p := GPUParticles3D.new()
	p.amount = maxi(count, 1)
	p.lifetime = life
	p.preprocess = life
	p.emitting = false
	p.local_coords = false
	p.visibility_aabb = AABB(Vector3(-20, -20, -20), Vector3(40, 30, 40))
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var m := ParticleProcessMaterial.new()
	m.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	m.emission_box_extents = Vector3(BOX.x, 0.1, BOX.z)
	m.direction = Vector3(0, -1, 0)
	m.spread = 0.0
	m.initial_velocity_min = spread_v * 0.8 if gravity.y < -5.0 else 0.0
	m.initial_velocity_max = spread_v if gravity.y < -5.0 else 0.4
	m.gravity = gravity
	m.scale_min = 0.7
	m.scale_max = 1.2
	p.process_material = m
	p.draw_pass_1 = mesh
	return p


func _rain_mesh() -> Mesh:
	var q := QuadMesh.new()
	q.size = Vector2(0.018, 0.6)
	q.material = _mat(Color(0.8, 0.86, 1.0, 0.3), BaseMaterial3D.BILLBOARD_FIXED_Y)
	return q


func _snow_mesh() -> Mesh:
	var q := QuadMesh.new()
	q.size = Vector2(0.12, 0.12)
	var m := _mat(Color(1, 1, 1, 0.9), BaseMaterial3D.BILLBOARD_ENABLED)
	m.albedo_texture = _soft_dot()
	q.material = m
	return q


func _mat(c: Color, billboard: int) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.billboard_mode = billboard
	m.albedo_color = c
	return m


static func _soft_dot() -> Texture2D:
	var g := Gradient.new()
	g.set_color(0, Color(1, 1, 1, 1))
	g.set_color(1, Color(1, 1, 1, 0))
	g.set_offset(0, 0.35)
	var t := GradientTexture2D.new()
	t.gradient = g
	t.fill = GradientTexture2D.FILL_RADIAL
	t.fill_from = Vector2(0.5, 0.5)
	t.fill_to = Vector2(1.0, 0.5)
	t.width = 32
	t.height = 32
	return t
