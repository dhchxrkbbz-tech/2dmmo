class_name WeatherState
extends RefCounted
## Cross-fading weather parameters from the server `weather` message (D-45). Pure logic: `on_weather` sets a
## target, `step(dt)` advances the fade and the storm lightning timer. Visual nodes only read the values.

## Per kind, scaled by intensity: rain/snow = precipitation 0..1.5, fog = extra fog 0..1, dim = sky/sun darkening,
## wet = ground wetness, storm = lightning weight.
const KINDS := {
	"clear": {},
	"cloudy": {"dim": 0.3, "fog": 0.1},
	"rain": {"rain": 1.0, "dim": 0.4, "fog": 0.25, "wet": 1.0},
	"storm": {"rain": 1.5, "dim": 0.65, "fog": 0.35, "wet": 1.0, "storm": 1.0},
	"fog": {"fog": 1.0, "dim": 0.15},
	"snow": {"snow": 1.0, "dim": 0.25, "fog": 0.3},
}
const FIELDS := ["rain", "snow", "fog", "dim", "wet", "storm", "wind_x", "wind_z", "wind_s"]
const FLASH_DECAY := 3.5

var cur := {}
var from := {}
var to := {}
var fade_s := 0.0
var elapsed := 0.0
var kind := "clear"
var flash := 0.0
var received := false
var hold := false  ## demo: server `weather` messages are ignored unless forced
var rng := RandomNumberGenerator.new()
var _next_strike := 6.0
var _second := -1.0


func _init() -> void:
	for f in FIELDS:
		cur[f] = 0.0
	cur.wind_x = 1.0
	from = cur.duplicate()
	to = cur.duplicate()
	rng.seed = 7


static func target_for(d: Dictionary) -> Dictionary:
	var k := str(d.get("kind", "clear"))
	var spec: Dictionary = KINDS.get(k, {})
	var inten := clampf(float(d.get("intensity", 1.0)), 0.0, 1.0)
	var out := {}
	for f in ["rain", "snow", "fog", "dim", "wet", "storm"]:
		out[f] = float(spec.get(f, 0.0)) * inten
	var w: Dictionary = d.get("wind", {})
	var dir: Array = w.get("dir", [1.0, 0.0])
	var v := Vector2(float(dir[0]), float(dir[1])) if dir.size() >= 2 else Vector2.RIGHT
	v = v.normalized() if v.length() > 0.001 else Vector2.RIGHT
	out.wind_x = v.x
	out.wind_z = v.y
	out.wind_s = clampf(float(w.get("strength", 0.35)), 0.0, 1.0)
	return out


func on_weather(d: Dictionary, force := false) -> void:
	if hold and not force:
		return
	kind = str(d.get("kind", "clear"))
	from = cur.duplicate()
	to = target_for(d)
	fade_s = maxf(0.0, float(d.get("fade_s", 0.0)))
	elapsed = 0.0
	received = true
	if fade_s <= 0.0:
		cur = to.duplicate()


## Back to clear weather at once (entering an instance or arena).
func reset() -> void:
	kind = "clear"
	to = target_for({})
	to.wind_s = cur.wind_s
	cur = to.duplicate()
	from = cur.duplicate()
	fade_s = 0.0
	flash = 0.0


func step(dt: float) -> void:
	if fade_s > 0.0 and elapsed < fade_s:
		elapsed = minf(elapsed + dt, fade_s)
		var w := smoothstep(0.0, 1.0, elapsed / fade_s)
		for f in FIELDS:
			cur[f] = lerpf(from[f], to[f], w)
	_lightning(dt)


func _lightning(dt: float) -> void:
	flash = maxf(0.0, flash - dt * FLASH_DECAY)
	if _second >= 0.0:
		_second -= dt
		if _second < 0.0:
			flash = 0.7
	if cur.storm < 0.3:
		return
	_next_strike -= dt
	if _next_strike <= 0.0:
		flash = 1.0
		_second = rng.randf_range(0.12, 0.25) if rng.randf() < 0.6 else -1.0
		_next_strike = rng.randf_range(5.0, 16.0) / maxf(cur.storm, 0.3)


func wind() -> Vector2:
	return Vector2(cur.wind_x, cur.wind_z)
