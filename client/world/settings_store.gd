class_name SettingsStore
extends RefCounted
## Persistent client settings in user://settings.cfg (ConfigFile): defaults, clamping, load/save.

const PATH := "user://settings.cfg"
const RESOLUTIONS := [Vector2i(1280, 720), Vector2i(1600, 900), Vector2i(1920, 1080), Vector2i(2560, 1440)]
const WINDOW_MODES := ["Windowed", "Fullscreen", "Exclusive fullscreen"]
const MSAA_MODES := ["Off", "2x", "4x"]
const SCALE_MIN := 0.5
const DEFAULTS := {
	"graphics": {"window_mode": 0, "resolution": 1, "vsync": true, "shadows": true, "msaa": 1, "render_scale": 1.0, "fsr": false, "quality": 2},
	"audio": {"master": 0.8, "music": 0.7, "sfx": 0.9},
}


static func defaults() -> Dictionary:
	return DEFAULTS.duplicate(true)


## Settings from `path` merged over the defaults; unknown or out-of-range values fall back.
static func load_values(path: String = PATH) -> Dictionary:
	var out := defaults()
	var cfg := ConfigFile.new()
	if cfg.load(path) != OK:
		return out
	for section in out:
		for key in out[section]:
			if cfg.has_section_key(section, key):
				out[section][key] = cfg.get_value(section, key)
	return sanitize(out)


static func save_values(values: Dictionary, path: String = PATH) -> Error:
	var cfg := ConfigFile.new()
	for section in values:
		for key in values[section]:
			cfg.set_value(section, key, values[section][key])
	return cfg.save(path)


static func sanitize(v: Dictionary) -> Dictionary:
	var d := defaults()
	var g: Dictionary = v.get("graphics", {})
	var a: Dictionary = v.get("audio", {})
	var out: Dictionary = d.graphics
	out.window_mode = clampi(int(g.get("window_mode", out.window_mode)), 0, WINDOW_MODES.size() - 1)
	out.resolution = clampi(int(g.get("resolution", out.resolution)), 0, RESOLUTIONS.size() - 1)
	out.vsync = bool(g.get("vsync", out.vsync))
	out.shadows = bool(g.get("shadows", out.shadows))
	out.msaa = clampi(int(g.get("msaa", out.msaa)), 0, MSAA_MODES.size() - 1)
	out.quality = clampi(int(g.get("quality", out.quality)), 0, Quality.NAMES.size() - 1)
	out.fsr = bool(g.get("fsr", out.fsr))
	out.render_scale = clampf(float(g.get("render_scale", out.render_scale)), SCALE_MIN, 1.0)
	var snd: Dictionary = d.audio
	for k in snd:
		snd[k] = clampf(float(a.get(k, snd[k])), 0.0, 1.0)
	return {"graphics": out, "audio": snd}


static func msaa_enum(mode: int) -> int:
	return [Viewport.MSAA_DISABLED, Viewport.MSAA_2X, Viewport.MSAA_4X][clampi(mode, 0, 2)]


static func resolution_label(r: Vector2i) -> String:
	return "%d x %d" % [r.x, r.y]
