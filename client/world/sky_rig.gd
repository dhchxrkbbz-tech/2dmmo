class_name SkyRig
extends Node3D
## Sun/moon, environment and post-processing driven by the world clock and the weather (V-004, D-45, D-46).
## Instances keep the fixed look (`fixed = true`). Quality presets gate SDFGI, volumetric fog, SSAO, glow and
## the number of active night point lights (lights join the "night_light" group; base energy in meta "base_energy").

const REFRESH_S := 0.1
const LIGHT_REFRESH_S := 0.5
const NIGHT_LIGHT_GROUP := "night_light"
const FLASH_SUN := 2.0
const FLASH_AMB := 1.2
const RING_ENERGY := 1.6
const RING_RANGE := 7.0
const RING_HEIGHT := 2.8

var clock := DayCycle.new()
var weather := WeatherState.new()
var fixed := false
var phases: Dictionary = DayCycle.PHASES
var env := Environment.new()
var sun := DirectionalLight3D.new()
var look := {}
var ring := OmniLight3D.new()  ## soft light ring around the own character at night (D-45)
var quality: Dictionary = Quality.preset(Quality.DEFAULT)
var _acc := REFRESH_S
var _light_acc := LIGHT_REFRESH_S


func _ready() -> void:
	env.background_mode = Environment.BG_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.adjustment_enabled = true
	env.fog_enabled = true
	env.fog_sky_affect = 0.0
	env.volumetric_fog_albedo = Color(0.9, 0.92, 1.0)
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	sun.shadow_enabled = true
	LevelBuilder.tune_sun(sun)
	add_child(sun)
	ring.omni_range = RING_RANGE
	ring.omni_attenuation = 1.4
	ring.light_color = Color(1.0, 0.86, 0.66)
	ring.shadow_enabled = false
	ring.visible = false
	add_child(ring)
	apply_quality(quality)
	refresh(Time.get_ticks_msec())


func set_phases(p: Dictionary) -> void:
	phases = p


func on_world_time(d: Dictionary) -> void:
	clock.sync(d, Time.get_ticks_msec())
	_acc = REFRESH_S


func set_fixed(on: bool) -> void:
	fixed = on
	if on:
		weather.reset()
	_acc = REFRESH_S


func apply_quality(q: Dictionary) -> void:
	quality = q
	env.ssao_enabled = bool(q.ssao)
	env.glow_enabled = bool(q.glow)
	env.glow_intensity = 0.6
	env.sdfgi_enabled = bool(q.sdfgi)
	env.sdfgi_use_occlusion = true
	env.volumetric_fog_enabled = bool(q.volfog)
	_light_acc = LIGHT_REFRESH_S


## Moves the ring light above the own character.
func follow(pos: Vector3) -> void:
	ring.global_position = pos + Vector3(0, RING_HEIGHT, 0)


## Ring energy for a night weight; zero when the quality preset has no night lights (Low).
static func ring_energy(night: float, q: Dictionary) -> float:
	return RING_ENERGY * clampf(night, 0.0, 1.0) if int(q.lights) > 0 else 0.0


func _process(delta: float) -> void:
	weather.step(delta)
	_acc += delta
	if _acc >= REFRESH_S or weather.flash > 0.0:
		_acc = 0.0
		refresh(Time.get_ticks_msec())
	_light_acc += delta
	if _light_acc >= LIGHT_REFRESH_S:
		_light_acc = 0.0
		update_lights(get_viewport().get_camera_3d())


## Pure combination of the clock look and the weather; also used by tests.
static func compose(base: Dictionary, w: WeatherState, allow_weather: bool) -> Dictionary:
	var l := base.duplicate()
	if not allow_weather:
		return l
	var dim: float = w.cur.dim
	var lum := clampf((l.sky as Color).get_luminance() / 0.5, 0.15, 1.0)
	var gray := Color(0.45, 0.52, 0.62) * (1.0 - 0.4 * dim) * lum
	l.sky = (l.sky as Color).lerp(gray, clampf(dim * 1.3, 0.0, 1.0))
	l.fog = (l.fog as Color).lerp(gray, clampf(dim * 1.2 + w.cur.fog * 0.6, 0.0, 1.0))
	l.fog_density = float(l.fog_density) + w.cur.fog * 0.035
	l.sun_energy = float(l.sun_energy) * (1.0 - 0.7 * dim) + w.flash * FLASH_SUN
	l.amb_energy = float(l.amb_energy) * (1.0 - 0.25 * dim) + w.flash * FLASH_AMB
	l.saturation = float(l.saturation) * (1.0 - 0.3 * dim - 0.1 * w.cur.snow)
	return l


func refresh(now_ms: int) -> void:
	var base: Dictionary = DayCycle.FIXED if fixed else DayCycle.sample(clock.now(now_ms), phases)
	look = compose(base, weather, not fixed)
	sun.rotation_degrees = Vector3(-float(look.pitch), DayCycle.SUN_YAW, 0.0)
	sun.light_color = look.sun_color
	sun.light_energy = look.sun_energy
	env.background_color = look.sky
	env.ambient_light_color = look.amb_color
	env.ambient_light_energy = look.amb_energy
	var fd: float = look.fog_density
	env.fog_enabled = fd > 0.0005
	env.fog_light_color = look.fog
	env.fog_density = fd
	if env.volumetric_fog_enabled:
		env.volumetric_fog_density = fd * 1.5
		env.volumetric_fog_albedo = (look.fog as Color).lerp(Color.WHITE, 0.5)
	env.adjustment_brightness = look.brightness
	env.adjustment_contrast = look.contrast
	env.adjustment_saturation = look.saturation
	var e := ring_energy(float(look.get("night", 0.0)), quality)
	ring.light_energy = e
	ring.visible = e > 0.02


## Night point lights (torches, windows): nearest `quality.lights` stay on, scaled by the night weight.
func update_lights(cam: Camera3D) -> void:
	var lights := get_tree().get_nodes_in_group(NIGHT_LIGHT_GROUP) if is_inside_tree() else []
	if lights.is_empty():
		return
	var night: float = look.get("night", 0.0)
	var center := cam.global_position if cam != null else Vector3.ZERO
	var items := []
	for l in lights:
		if l is Light3D:
			items.append([(l as Light3D).global_position.distance_squared_to(center), l])
	items.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	var cap := int(quality.lights)
	var shadows := int(quality.light_shadows)
	for i in items.size():
		var l: Light3D = items[i][1]
		if not l.has_meta("base_energy"):
			l.set_meta("base_energy", l.light_energy)
		var on := i < cap and night > 0.05
		l.visible = on
		if on:
			l.light_energy = float(l.get_meta("base_energy")) * night
			l.shadow_enabled = i < shadows
