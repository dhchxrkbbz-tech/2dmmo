class_name DayCycle
extends RefCounted
## Day/night look (D-45): keyframe table sampled by the world time `t` (0 = midnight, 0.5 = noon), plus the
## local clock that advances `t` between `world_time` syncs. All lighting numbers live in KEYS / FIXED.
## Phase-named keys follow balance.world.phases (dawn/day/dusk/night start times).

const PHASES := {"dawn": 0.125, "day": 0.1875, "dusk": 0.8125, "night": 0.875}
const FLOAT_FIELDS := ["pitch", "sun_energy", "amb_energy", "fog_density", "brightness", "contrast", "saturation", "night"]
const COLOR_FIELDS := ["sun_color", "amb_color", "sky", "fog"]

## pitch = sun/moon elevation in degrees below horizontal; night = 0..1 weight for night-only lights.
const KEYS := [
	{"id": "midnight", "at": 0.0, "pitch": 50.0, "sun_color": Color(0.55, 0.65, 1.0), "sun_energy": 0.75, "amb_color": Color(0.42, 0.5, 0.72), "amb_energy": 1.15,
		"sky": Color(0.06, 0.09, 0.2), "fog": Color(0.12, 0.16, 0.28), "fog_density": 0.004, "brightness": 1.05, "contrast": 1.0, "saturation": 0.8, "night": 1.0},
	{"id": "dawn", "at": "dawn", "off": 0.0, "pitch": 12.0, "sun_color": Color(1.0, 0.78, 0.62), "sun_energy": 0.8, "amb_color": Color(0.58, 0.57, 0.64), "amb_energy": 0.6,
		"sky": Color(0.6, 0.58, 0.68), "fog": Color(0.68, 0.66, 0.7), "fog_density": 0.006, "brightness": 1.0, "contrast": 1.0, "saturation": 0.95, "night": 0.6},
	{"id": "day", "at": "day", "off": 0.0, "pitch": 38.0, "sun_color": Color(1.0, 0.9, 0.75), "sun_energy": 1.0, "amb_color": Color(0.75, 0.72, 0.68), "amb_energy": 0.6,
		"sky": Color(0.45, 0.6, 0.72), "fog": Color(0.65, 0.75, 0.85), "fog_density": 0.003, "brightness": 1.0, "contrast": 1.0, "saturation": 1.0, "night": 0.0},
	{"id": "noon", "at": 0.5, "pitch": 62.0, "sun_color": Color(1.0, 0.95, 0.85), "sun_energy": 1.1, "amb_color": Color(0.75, 0.74, 0.72), "amb_energy": 0.65,
		"sky": Color(0.4, 0.6, 0.8), "fog": Color(0.68, 0.78, 0.88), "fog_density": 0.0025, "brightness": 1.0, "contrast": 1.0, "saturation": 1.0, "night": 0.0},
	{"id": "dusk_early", "at": "dusk", "off": -0.0625, "pitch": 34.0, "sun_color": Color(1.0, 0.85, 0.65), "sun_energy": 1.0, "amb_color": Color(0.72, 0.68, 0.64), "amb_energy": 0.6,
		"sky": Color(0.5, 0.58, 0.68), "fog": Color(0.7, 0.72, 0.78), "fog_density": 0.0035, "brightness": 1.0, "contrast": 1.0, "saturation": 1.0, "night": 0.0},
	{"id": "dusk", "at": "dusk", "off": 0.0, "pitch": 14.0, "sun_color": Color(1.0, 0.72, 0.5), "sun_energy": 0.85, "amb_color": Color(0.5, 0.5, 0.64), "amb_energy": 0.55,
		"sky": Color(0.42, 0.4, 0.62), "fog": Color(0.5, 0.5, 0.64), "fog_density": 0.006, "brightness": 1.0, "contrast": 1.0, "saturation": 1.0, "night": 0.4},
	{"id": "dusk_late", "at": "dusk", "off": 0.03, "pitch": 30.0, "sun_color": Color(0.7, 0.62, 0.85), "sun_energy": 0.6, "amb_color": Color(0.4, 0.45, 0.68), "amb_energy": 0.8,
		"sky": Color(0.12, 0.13, 0.32), "fog": Color(0.2, 0.22, 0.38), "fog_density": 0.005, "brightness": 1.0, "contrast": 1.0, "saturation": 0.9, "night": 0.8},
	{"id": "night", "at": "night", "off": 0.0, "pitch": 50.0, "sun_color": Color(0.55, 0.65, 1.0), "sun_energy": 0.75, "amb_color": Color(0.42, 0.5, 0.72), "amb_energy": 1.15,
		"sky": Color(0.06, 0.09, 0.2), "fog": Color(0.12, 0.16, 0.28), "fog_density": 0.004, "brightness": 1.05, "contrast": 1.0, "saturation": 0.8, "night": 1.0},
]
const KEY_END := 1.0
const SUN_YAW := 30.0
const SUN_MAX_ELEV := 62.0  ## noon elevation of the sun arc, degrees
const MOON_MAX_ELEV := 52.0

## Instances and dungeons keep this fixed lighting regardless of the clock.
const FIXED := {"pitch": 55.0, "sun_color": Color(1.0, 0.94, 0.82), "sun_energy": 1.0, "amb_color": Color(0.75, 0.72, 0.68), "amb_energy": 0.6,
	"sky": Color(0.45, 0.6, 0.72), "fog": Color(0.45, 0.6, 0.72), "fog_density": 0.0, "brightness": 1.0, "contrast": 1.0, "saturation": 1.0, "night": 0.0}

## Permanent dusk under the giant canopy (forest_isle, D-58): cool dim ambient, a soft violet key low in the sky, no fog;
## `night` 0.75 lights the lanterns and glowing things.
const FOREST := {"pitch": 24.0, "sun_color": Color(0.62, 0.6, 0.95), "sun_energy": 0.7, "amb_color": Color(0.3, 0.4, 0.56), "amb_energy": 2.1,
	"sky": Color(0.05, 0.07, 0.17), "fog": Color(0.05, 0.07, 0.17), "fog_density": 0.0, "brightness": 1.0, "contrast": 1.06, "saturation": 0.95, "night": 0.75}

## Look tuning table (client/demo/look.json via LookTuning); empty = the built-in KEYS unchanged.
static var tuning := {}

## Sunrise and sunset (world time) from the phase table: halfway through dawn / dusk.
static func rise_set(phases: Dictionary = PHASES) -> Vector2:
	var dawn := float(phases.get("dawn", PHASES.dawn))
	var day := float(phases.get("day", PHASES.day))
	var dusk := float(phases.get("dusk", PHASES.dusk))
	var nt := float(phases.get("night", PHASES.night))
	return Vector2((dawn + day) * 0.5, (dusk + nt) * 0.5)


static func _arc(u: float, max_elev: float) -> Vector3:
	var e := deg_to_rad(max_elev) * sin(PI * u)
	var a := PI * u
	return Vector3(cos(a) * cos(e), sin(e), sin(a) * cos(e))


## Unit vectors toward the sun and the moon at world time `t`: the sun rises in the east (+x), crosses the south (+z) and
## sets in the west; the moon runs the same arc during the night (a full moon, opposite the sun).
static func body_dirs(t: float, phases: Dictionary = PHASES) -> Dictionary:
	t = fposmod(t, 1.0)
	var rs := rise_set(phases)
	var day_len := maxf(rs.y - rs.x, 0.0001)
	var night_len := maxf(1.0 - day_len, 0.0001)
	var u := (t - rs.x) / day_len
	var tn := t if t >= rs.y else t + 1.0
	var um := (tn - rs.y) / night_len
	var sun := _arc(clampf(u, -0.35, 1.35), SUN_MAX_ELEV)
	var moon := _arc(clampf(um, 0.0, 1.0) if t >= rs.y or t < rs.x else -0.3, MOON_MAX_ELEV)
	return {"sun": sun, "moon": moon}


var t0 := 0.5
var day_s := 7200.0
var recv_ms := 0
var hold := false  ## demo: a local time override ignores server `world_time` syncs


func sync(d: Dictionary, now_ms: int) -> void:
	if hold:
		return
	t0 = clampf(float(d.get("t", t0)), 0.0, 1.0)
	day_s = maxf(1.0, float(d.get("day_s", day_s)))
	recv_ms = now_ms


func set_time(t: float, now_ms: int) -> void:
	t0 = fposmod(t, 1.0)
	recv_ms = now_ms


## World time at `now_ms` (local monotonic ms), extrapolated from the last sync.
func now(now_ms: int) -> float:
	return fposmod(t0 + float(now_ms - recv_ms) / 1000.0 / day_s, 1.0)


## [[t, key], ...] with phase-named keys resolved against `phases`, closed by the first key at 1.0.
static func timeline(phases: Dictionary = PHASES) -> Array:
	var out := []
	for k in KEYS:
		var at: Variant = k.at
		var t: float = float(phases.get(at, PHASES.get(at, 0.0))) + float(k.get("off", 0.0)) if at is String else float(at)
		out.append([t, LookTuning.apply(k, tuning)])
	out.append([KEY_END, LookTuning.apply(KEYS[0], tuning)])
	return out


static func sample(t: float, phases: Dictionary = PHASES) -> Dictionary:
	t = fposmod(t, 1.0)
	var tl := timeline(phases)
	var i := 0
	while i < tl.size() - 2 and t >= float(tl[i + 1][0]):
		i += 1
	var t0_: float = tl[i][0]
	var t1_: float = tl[i + 1][0]
	var w := smoothstep(0.0, 1.0, clampf((t - t0_) / maxf(t1_ - t0_, 0.0001), 0.0, 1.0))
	var a: Dictionary = tl[i][1]
	var b: Dictionary = tl[i + 1][1]
	var out := {}
	for f in FLOAT_FIELDS:
		out[f] = lerpf(float(a[f]), float(b[f]), w)
	for f in COLOR_FIELDS:
		out[f] = (a[f] as Color).lerp(b[f], w)
	return out
