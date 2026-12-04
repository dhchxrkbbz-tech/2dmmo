class_name EnvironmentState
extends RefCounted
## Day time and weather from the server (docs/PROTOCOL.md 6.17). Data and signals only: lighting and weather visuals
## (V-004 / V-005) listen to the signals; applying wind to the shaders is their job, not this class's.

signal time_synced(t: float)
signal weather_changed(weather: Dictionary)  ## the 6.17 `weather` payload
signal indoor_changed(indoor: bool)  ## instance (dungeon / arena): no weather shown

const PHASES_DEFAULT := {"dawn": 0.125, "day": 0.1875, "dusk": 0.8125, "night": 0.875}

var day_s := 7200.0
var weather := {}  ## last `weather` payload ({} until one arrives)
var indoor := false
var phases := PHASES_DEFAULT
var _t := 0.5
var _server_ms := 0.0
var _has_time := false
var _net: Node


func attach(net: Node) -> void:
	_net = net
	net.on("world_time", _on_time)
	net.on("weather", _on_weather)
	net.on("region_change", apply_enter)
	var b: Dictionary = RegionData.read_json("res://data/balance.json").get("world", {})
	phases = b.get("phases", PHASES_DEFAULT)


func detach() -> void:
	if _net != null:
		_net.off("world_time", _on_time)
		_net.off("weather", _on_weather)
		_net.off("region_change", apply_enter)
		_net = null


## world_enter / region_change payload: instances have no weather.
func apply_enter(d: Dictionary) -> void:
	var now_indoor := str(d.get("instance", "")) != ""
	if now_indoor != indoor:
		indoor = now_indoor
		indoor_changed.emit(indoor)
	weather = {}  # the server sends the new zone's weather right after region_change


func _on_time(d: Dictionary) -> void:
	apply_time(float(d.t), float(d.get("day_s", day_s)), float(d.server_ms))


func apply_time(t: float, day_len_s: float, server_ms: float) -> void:
	_t = t
	day_s = day_len_s
	_server_ms = server_ms
	_has_time = true
	time_synced.emit(time_at(server_ms))


func _on_weather(d: Dictionary) -> void:
	weather = d
	weather_changed.emit(d)


## Day fraction 0..1 (0 = midnight, 0.5 = noon) at a unix time in ms; the server clock is trusted (no skew correction).
func time_at(unix_ms: float) -> float:
	if not _has_time:
		return _t
	return fposmod(_t + (unix_ms - _server_ms) / 1000.0 / day_s, 1.0)


func time_now() -> float:
	return time_at(Time.get_unix_time_from_system() * 1000.0)


## "dawn" | "day" | "dusk" | "night" for a day fraction (night wraps over midnight).
func phase_at(t: float) -> String:
	if t >= float(phases.night) or t < float(phases.dawn):
		return "night"
	if t < float(phases.day):
		return "dawn"
	if t < float(phases.dusk):
		return "day"
	return "dusk"


func kind() -> String:
	return "clear" if indoor else str(weather.get("kind", "clear"))


func intensity() -> float:
	return 0.0 if indoor else float(weather.get("intensity", 0.0))


func season() -> String:
	return str(weather.get("season", "summer"))


func wind_dir() -> Vector2:
	var w: Array = weather.get("wind", {}).get("dir", [1.0, 0.0])
	return Vector2(float(w[0]), float(w[1]))


func wind_strength() -> float:
	return float(weather.get("wind", {}).get("strength", 0.0))
