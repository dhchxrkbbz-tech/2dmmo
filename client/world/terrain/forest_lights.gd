class_name ForestLights
extends Node3D
## Warm light pools of the forest map (D-58): a small pool of real OmniLights moves to the nearest lamp-like props
## (lanterns, glowing giant mushrooms); every other one stays emissive only. Lights fade in and out when the nearest set
## changes, lanterns flicker a little. Pool size = the quality preset's `lights`.

const REFRESH_S := 0.25
const FADE_RATE := 4.0
## prop id -> [height m, energy, range m, colour, flicker]
const SOURCES := {
	"lantern_post": [3.3, 3.2, 12.0, Color(1.0, 0.7, 0.38), 0.12],
	"capital_lamp": [0.0, 2.4, 10.0, Color(1.0, 0.7, 0.38), 0.1],
	"capital_lamp_big": [0.0, 4.0, 16.0, Color(1.0, 0.72, 0.4), 0.08],
	"forest_shroom_giant_a": [2.6, 1.3, 11.0, Color(0.35, 0.8, 1.0), 0.0],
	"forest_shroom_giant_b": [2.6, 1.3, 11.0, Color(0.55, 0.5, 1.0), 0.0],
}

var _sources: Array = []  ## {pos: Vector3, spec: Array}
var _pool: Array = []  ## {light: OmniLight3D, src: int, e: float, want: bool}
var _focus := Vector3.ZERO
var _acc := REFRESH_S
var _t := 0.0


func setup(d: TerrainData) -> void:
	for ob: Dictionary in d.objects:
		if SOURCES.has(ob.id):
			var spec: Array = SOURCES[ob.id]
			_sources.append({"pos": Vector3(ob.pos[0], float(ob.get("y", 0.0)) + float(spec[0]), ob.pos[1]), "spec": spec})


func set_count(n: int) -> void:
	while _pool.size() > n:
		var p: Dictionary = _pool.pop_back()
		(p.light as OmniLight3D).queue_free()
	while _pool.size() < n:
		var l := OmniLight3D.new()
		l.omni_attenuation = 1.3
		l.shadow_enabled = false
		l.visible = false
		add_child(l)
		_pool.append({"light": l, "src": -1, "e": 0.0, "want": false})


func follow(pos: Vector3) -> void:
	_focus = pos


func _process(delta: float) -> void:
	if _pool.is_empty():
		return
	_t += delta
	_acc += delta
	if _acc >= REFRESH_S:
		_acc = 0.0
		_assign()
	for p: Dictionary in _pool:
		var l: OmniLight3D = p.light
		p.e = move_toward(p.e, 1.0 if p.want else 0.0, FADE_RATE * delta)
		if p.src < 0 or p.e <= 0.0 and not p.want:
			l.visible = false
			p.src = -1
			continue
		var spec: Array = _sources[p.src].spec
		var flick := 1.0 + float(spec[4]) * sin(_t * 9.0 + p.src * 1.7) * sin(_t * 3.1 + p.src)
		l.light_energy = float(spec[1]) * p.e * flick
		l.visible = true


## The nearest sources get a pool light (a free one, or one whose source dropped out and has faded away).
func _assign() -> void:
	var order := range(_sources.size())
	order.sort_custom(func(a: int, b: int) -> bool:
		return _sources[a].pos.distance_squared_to(_focus) < _sources[b].pos.distance_squared_to(_focus))
	var want := order.slice(0, _pool.size())
	for p: Dictionary in _pool:
		p.want = p.src in want
	for s: int in want:
		if _pool.any(func(p: Dictionary) -> bool: return p.src == s):
			continue
		for p: Dictionary in _pool:
			if p.src < 0:
				var spec: Array = _sources[s].spec
				var l: OmniLight3D = p.light
				l.position = _sources[s].pos
				l.light_color = spec[3]
				l.omni_range = spec[2]
				p.src = s
				p.e = 0.0
				p.want = true
				break
