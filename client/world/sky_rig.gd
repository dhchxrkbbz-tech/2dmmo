class_name SkyRig
extends Node3D
## Physical sky shader (shaders/sky.gdshader), sun/moon, environment and post-processing driven by the world clock and the weather (V-004, D-45, D-46).
## Instances keep the fixed look (`fixed = true`). There is no scene fog: a sky-tinted depth fade (aerial perspective)
## between AERIAL_BEGIN and AERIAL_END metres blends far terrain and props into the sky colour (C-052).
## Quality presets gate SDFGI, SSAO, glow and
## the number of active night point lights (lights join the "night_light" group; base energy in meta "base_energy").

const REFRESH_S := 0.1
const LIGHT_REFRESH_S := 0.5
const NIGHT_LIGHT_GROUP := "night_light"
const FLASH_SUN := 2.0
const FLASH_AMB := 1.2
const RING_ENERGY := 1.6
const RING_RANGE := 7.0
const RING_HEIGHT := 2.8
const AERIAL_BEGIN := 140.0
const AERIAL_END := 520.0
const AERIAL_CURVE := 1.7
const AERIAL_MAX := 0.92
const SKY_SHADER := preload("res://shaders/sky.gdshader")
const CLEAR_COVER := 0.42
const CLOUD_SPEED := 0.012  ## cloud plane units per second at wind strength 1
const FOREST_SKY_SUN := -0.24  ## sine of the sun elevation the sky shader sees in the forest look
const FOREST_SKY_MOON := 0.55
const SUN_SWITCH := -0.2  ## sun elevation (sine) below which the moon takes over the directional light
const MIN_LIGHT_ELEV := 4.0  ## degrees: the directional light never shines from below this

var clock := DayCycle.new()
var weather := WeatherState.new()
var fixed := false
var forest := false  ## permanent dusk without fog (DayCycle.FOREST), fixed look and no weather like `fixed`
var phases: Dictionary = DayCycle.PHASES
var env := Environment.new()
var sun := DirectionalLight3D.new()
var look := {}
var sky_mat := ShaderMaterial.new()
var sky := Sky.new()
var ring := OmniLight3D.new()  ## soft light ring around the own character at night (D-45)
var quality: Dictionary = Quality.preset(Quality.DEFAULT)
var _cloud_off := Vector2.ZERO
var _acc := REFRESH_S
var _light_acc := LIGHT_REFRESH_S


func _ready() -> void:
	sky_mat.shader = SKY_SHADER
	sky.sky_material = sky_mat
	sky.radiance_size = Sky.RADIANCE_SIZE_64
	sky.process_mode = Sky.PROCESS_MODE_INCREMENTAL
	env.sky = sky
	env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_sky_contribution = 0.6
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.adjustment_enabled = true
	env.fog_enabled = true
	env.fog_mode = Environment.FOG_MODE_DEPTH
	env.fog_depth_begin = AERIAL_BEGIN
	env.fog_depth_end = AERIAL_END
	env.fog_depth_curve = AERIAL_CURVE
	env.fog_density = AERIAL_MAX
	env.fog_sky_affect = 0.0
	env.fog_aerial_perspective = 1.0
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


func is_fixed() -> bool:
	return fixed or forest


## The forest look: fixed, no weather, no aerial fade.
func set_forest(on: bool) -> void:
	forest = on
	env.fog_enabled = not on
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR if on else Environment.AMBIENT_SOURCE_SKY
	if on:
		weather.reset()
	_acc = REFRESH_S


func apply_quality(q: Dictionary) -> void:
	quality = q
	env.ssao_enabled = bool(q.ssao)
	var sq := int(q.get("ssao_q", 2))
	RenderingServer.environment_set_ssao_quality(sq as RenderingServer.EnvironmentSSAOQuality, true, 0.5, 1 if sq < 2 else 2, 20.0 if sq < 2 else 50.0, 80.0 if sq < 2 else 300.0)
	env.glow_enabled = bool(q.glow)
	env.glow_intensity = 0.6
	env.sdfgi_enabled = bool(q.sdfgi)
	env.sdfgi_use_occlusion = true
	RenderingServer.directional_shadow_atlas_set_size(int(q.get("dir_atlas", 4096)), true)
	sun.directional_shadow_max_distance = float(q.get("shadow_m", LevelBuilder.SHADOW_DISTANCE))
	_light_acc = LIGHT_REFRESH_S


## Moves the ring light above the own character.
func follow(pos: Vector3) -> void:
	ring.global_position = pos + Vector3(0, RING_HEIGHT, 0)


## Ring energy for a night weight; zero when the quality preset has no night lights (Low).
static func ring_energy(night: float, q: Dictionary) -> float:
	return RING_ENERGY * clampf(night, 0.0, 1.0) if int(q.lights) > 0 else 0.0


func _process(delta: float) -> void:
	weather.step(delta)
	_cloud_off += weather.wind() * (0.25 + weather.cur.wind_s) * CLOUD_SPEED * delta
	sky_mat.set_shader_parameter("cloud_offset", _cloud_off)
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
	var storm := clampf((dim - 0.3) / 0.4, 0.0, 1.0)
	l.sun_energy = float(l.sun_energy) * (1.0 - 0.7 * dim) * (1.0 - 0.4 * storm) + w.flash * FLASH_SUN
	l.amb_energy = float(l.amb_energy) * (1.0 - 0.25 * dim - 0.15 * storm) + w.flash * FLASH_AMB
	l.saturation = float(l.saturation) * (1.0 - 0.3 * dim - 0.1 * w.cur.snow - 0.3 * storm)
	return l


func refresh(now_ms: int) -> void:
	var base: Dictionary = DayCycle.FOREST if forest else (DayCycle.FIXED if fixed else DayCycle.sample(clock.now(now_ms), phases))
	look = compose(base, weather, not is_fixed())
	_place_bodies(now_ms)
	sun.light_color = look.sun_color
	sun.light_energy = look.sun_energy
	env.background_color = look.sky
	env.ambient_light_color = look.amb_color
	env.ambient_light_energy = look.amb_energy
	env.fog_light_color = look.sky
	env.adjustment_brightness = look.brightness
	env.adjustment_contrast = look.contrast
	env.adjustment_saturation = look.saturation
	var e := ring_energy(float(look.get("night", 0.0)), quality)
	ring.light_energy = e
	ring.visible = e > 0.02


## Sun and moon positions from the world time (fixed looks use the FIXED sun), the directional light follows the
## visible body, and the sky shader gets the weather.
func _place_bodies(now_ms: int) -> void:
	var sun_d: Vector3
	var moon_d: Vector3
	if is_fixed():
		var e := deg_to_rad(float(look.pitch))
		sun_d = Vector3(cos(e) * cos(deg_to_rad(DayCycle.SUN_YAW)), sin(e), cos(e) * sin(deg_to_rad(DayCycle.SUN_YAW)))
		moon_d = -sun_d
	else:
		var b := DayCycle.body_dirs(clock.now(now_ms), phases)
		sun_d = b.sun
		moon_d = b.moon
	var to := sun_d if sun_d.y > SUN_SWITCH else moon_d
	if forest:  # the key light keeps its angle, the sky sits in the afterglow just below the horizon
		sun_d = (Vector3(sun_d.x, 0.0, sun_d.z).normalized() + Vector3(0.0, FOREST_SKY_SUN, 0.0)).normalized()
		moon_d = (Vector3(moon_d.x, 0.0, moon_d.z).normalized() + Vector3(0.0, FOREST_SKY_MOON, 0.0)).normalized()
	to = clamp_light(to)
	sun.global_transform = Transform3D(Basis.looking_at(-to, Vector3.UP), Vector3.ZERO)
	var w := weather.cur
	var dim: float = w.dim
	sky_mat.set_shader_parameter("sun_dir", sun_d)
	sky_mat.set_shader_parameter("moon_dir", moon_d)
	sky_mat.set_shader_parameter("night", clampf(float(look.get("night", 0.0)), 0.0, 1.0))
	sky_mat.set_shader_parameter("cover", cloud_cover(w))
	sky_mat.set_shader_parameter("storm", clampf((dim - 0.3) / 0.4, 0.0, 1.0) if not is_fixed() else 0.0)
	sky_mat.set_shader_parameter("flash", weather.flash)


## Cloud coverage 0..1: a few clouds in clear weather, up to a closed deck in a storm.
static func cloud_cover(w: Dictionary) -> float:
	return clampf(CLEAR_COVER + float(w.dim) * 1.25, 0.0, 1.0)


## Light direction lifted to MIN_LIGHT_ELEV so shadows stay sane at twilight.
static func clamp_light(to: Vector3) -> Vector3:
	var lo := sin(deg_to_rad(MIN_LIGHT_ELEV))
	if to.y >= lo:
		return to.normalized()
	var h := Vector2(to.x, to.z)
	h = Vector2(1, 0) if h.length() < 0.0001 else h.normalized()
	var c := sqrt(1.0 - lo * lo)
	return Vector3(h.x * c, lo, h.y * c)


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
