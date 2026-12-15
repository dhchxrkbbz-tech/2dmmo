class_name Ambience
extends Node3D
## Looping ambience of a terrain map from the manifest `ambience` section: point sources (`torch` at lanterns, `stream` along
## the rivers, `waterfall`, `lake_shore` along the lake rim) played by a small pool of AudioStreamPlayer3D per kind that moves
## to the nearest sources in earshot, and the global stereo bed `forest_dusk` on forest maps. Everything plays on the SFX bus,
## so the volume settings apply. A slot fades out before it moves to another source.

const BUS := "SFX"
const SILENT_DB := -60.0
const FADE_DB_S := 45.0
const REFRESH_S := 0.4
const STREAM_STEP := 4  ## every n-th river point is a source
const SHORE_STEP := 5
## kind -> [slots, hearing range m, unit size m, source height m]
const KINDS := {
	"torch": [3, 22.0, 3.0, 3.3],
	"stream": [2, 45.0, 10.0, 1.0],
	"waterfall": [1, 140.0, 40.0, 4.0],
	"lake_shore": [2, 60.0, 20.0, 1.0],
}
const BED := "forest_dusk"

var _specs := {}
var _sources := {}  ## kind -> Array[Vector3]
var _slots: Array = []  ## {player, kind, src, db}
var _bed: AudioStreamPlayer
var _focus := Vector3.ZERO
var _acc := REFRESH_S


## `ambience` = manifest section; sources are read from the map data (lanterns, rivers, waterfalls, lakes).
func setup(d: TerrainData, ambience: Dictionary, bed: bool) -> void:
	_specs = ambience
	for kind in KINDS:
		_sources[kind] = []
	var lamp_h: float = KINDS.torch[3]
	for ob: Dictionary in d.objects:
		if ob.id == "lantern_post":
			_sources.torch.append(Vector3(ob.pos[0], float(ob.get("y", 0.0)) + lamp_h, ob.pos[1]))
	for r: Dictionary in d.water.get("rivers", []):
		var pts: Array = r.points
		for i in range(0, pts.size(), STREAM_STEP):
			_sources.stream.append(Vector3(pts[i][0], float(pts[i][2]) + float(KINDS.stream[3]), pts[i][1]))
	for w: Dictionary in d.water.get("waterfalls", []):
		_sources.waterfall.append(Vector3(w.pos[0], float(w.surface_y) - float(KINDS.waterfall[3]), w.pos[1]))
	for l: Dictionary in d.water.get("lakes", []):
		var poly: Array = l.polygon
		for i in range(0, poly.size(), SHORE_STEP):
			_sources.lake_shore.append(Vector3(poly[i][0], d.height(poly[i][0], poly[i][1]) + float(KINDS.lake_shore[3]), poly[i][1]))
	for kind: String in KINDS:
		if _specs.has(kind) and not _sources[kind].is_empty():
			for i in int(KINDS[kind][0]):
				_slots.append({"player": _player(kind), "kind": kind, "src": -1, "db": SILENT_DB})
	if bed and _specs.has(BED):
		_bed = AudioStreamPlayer.new()
		_bed.bus = BUS
		_bed.stream = _stream(str(_specs[BED].file))
		_bed.volume_db = float(_specs[BED].volume_db)
		_bed.autoplay = true
		add_child(_bed)


func follow(pos: Vector3) -> void:
	_focus = pos


func _stream(file: String) -> AudioStream:
	var s := load("res://assets/audio/" + file) as AudioStream
	if s is AudioStreamOggVorbis:
		s = s.duplicate()
		(s as AudioStreamOggVorbis).loop = true
	return s


func _player(kind: String) -> AudioStreamPlayer3D:
	var p := AudioStreamPlayer3D.new()
	p.bus = BUS
	p.stream = _stream(str(_specs[kind].file))
	p.max_distance = float(KINDS[kind][1])
	p.unit_size = float(KINDS[kind][2])
	p.volume_db = SILENT_DB
	add_child(p)
	return p


func _process(delta: float) -> void:
	_acc += delta
	if _acc >= REFRESH_S:
		_acc = 0.0
		_assign()
	for s: Dictionary in _slots:
		if s.src < 0:
			continue
		var p: AudioStreamPlayer3D = s.player
		var target: float = float(_specs[s.kind].volume_db) if s.want else SILENT_DB
		s.db = move_toward(s.db, target, FADE_DB_S * delta)
		p.volume_db = s.db
		if s.db <= SILENT_DB and not s.want:
			p.stop()
			s.src = -1


## Per kind: the nearest sources within earshot keep or get a slot; a slot whose source dropped out fades away first.
func _assign() -> void:
	for kind: String in KINDS:
		var srcs: Array = _sources[kind]
		var range2: float = pow(float(KINDS[kind][1]), 2.0)
		var near: Array = []
		for i in srcs.size():
			var d2 := (srcs[i] as Vector3).distance_squared_to(_focus)
			if d2 < range2:
				near.append([d2, i])
		near.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
		var mine: Array = _slots.filter(func(s: Dictionary) -> bool: return s.kind == kind)
		var want: Array = near.slice(0, mine.size()).map(func(n: Array) -> int: return n[1])
		for s: Dictionary in mine:
			s["want"] = s.src >= 0 and s.src in want
		for src: int in want:
			if mine.any(func(s: Dictionary) -> bool: return s.src == src):
				continue
			for s: Dictionary in mine:
				if s.src < 0:
					var p: AudioStreamPlayer3D = s.player
					p.global_position = srcs[src]
					s.src = src
					s.want = true
					s.db = SILENT_DB
					p.volume_db = SILENT_DB
					p.play()
					break
