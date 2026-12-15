class_name Quality
extends RefCounted
## Graphics quality presets (V-004). `msaa` is an index into SettingsStore.MSAA_MODES, `fx` the fx_quality
## shader global, `lights` the cap of active night point lights, `rain`/`snow` the particle budgets, `under` the forest undergrowth density (share of cells kept), `shadow_m` the sun shadow distance, `soft_shadows`/`soft_range` the sun shadow and view range (m, 0 = unlimited) of low plants, `dir_atlas` the sun shadow atlas size, `ssao_q` the RenderingServer SSAO quality (0 very low .. 4 ultra), `tree_shadow_lod` the LOD (0 = own) whose mesh casts the shadow of the nearest giant-tree LOD.

const NAMES := ["Low", "Medium", "High", "Ultra"]
const PRESETS := [
	{"msaa": 0, "shadows": false, "fx": 0, "ssao": false, "glow": false, "sdfgi": false, "lights": 0, "light_shadows": 0, "rain": 400, "snow": 250, "props": 0, "under": 0.0, "shadow_m": 30.0, "tree_shadow_lod": 0, "ssao_q": 0, "soft_shadows": false, "soft_range": 90.0, "dir_atlas": 2048},
	{"msaa": 1, "shadows": true, "fx": 1, "ssao": false, "glow": true, "sdfgi": false, "lights": 4, "light_shadows": 0, "rain": 1000, "snow": 600, "props": 8, "under": 0.5, "shadow_m": 40.0, "tree_shadow_lod": 1, "ssao_q": 0, "soft_shadows": false, "soft_range": 120.0, "dir_atlas": 2048},
	{"msaa": 1, "shadows": true, "fx": 2, "ssao": true, "glow": true, "sdfgi": false, "lights": 8, "light_shadows": 2, "rain": 1800, "snow": 1000, "props": 24, "under": 1.0, "shadow_m": 48.0, "tree_shadow_lod": 1, "ssao_q": 0, "soft_shadows": false, "soft_range": 140.0, "dir_atlas": 2048},
	{"msaa": 2, "shadows": true, "fx": 2, "ssao": true, "glow": true, "sdfgi": true, "lights": 16, "light_shadows": 4, "rain": 3000, "snow": 1600, "props": 48, "under": 1.2, "shadow_m": 60.0, "tree_shadow_lod": 0, "ssao_q": 2, "soft_shadows": true, "soft_range": 0.0, "dir_atlas": 4096},
]
const DEFAULT := 2


static func preset(i: int) -> Dictionary:
	return PRESETS[clampi(i, 0, PRESETS.size() - 1)]
