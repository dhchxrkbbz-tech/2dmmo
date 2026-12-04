class_name ChunkRing
extends RefCounted
## Streams the chunks of one layer in a ring around a focus: nearest missing chunk first inside `build_radius`, a built
## chunk is freed once its centre is beyond `free_radius` (hysteresis, no flapping at the border), a level-of-detail change
## rebuilds it. Work per call is bounded by a StreamBudget; a chunk is built at most once while it stays in the ring.
## `build_fn(c: Vector2i, lod: int, old: Variant) -> Variant` returns the chunk's payload (old = previous payload on a
## re-LOD, else null); `free_fn(c: Vector2i, payload: Variant)` releases it.

var chunk_m := 32.0
var origin := Vector2.ZERO
var cols := 0
var rows := 0
var build_radius := 200.0
var free_radius := 260.0
var lod_fn := Callable()  ## dist -> lod; unset = one level
var build_fn := Callable()
var free_fn := Callable()
var builds := 0
var frees := 0
var _recs := {}  ## Vector2i -> [lod, payload]


func setup(size_m: Vector2, origin_m: Vector2, chunk: float, build_r: float, free_r: float) -> ChunkRing:
	origin = origin_m
	chunk_m = chunk
	cols = ceili(size_m.x / chunk)
	rows = ceili(size_m.y / chunk)
	build_radius = build_r
	free_radius = free_r
	return self


func center(c: Vector2i) -> Vector2:
	return origin + Vector2((c.x + 0.5) * chunk_m, (c.y + 0.5) * chunk_m)


## Chunks whose centre lies within build_radius, nearest first, as [Vector2i, lod, dist].
func wanted(focus: Vector2) -> Array:
	var out: Array = []
	var span := ceili((build_radius + chunk_m) / chunk_m)
	var f := focus - origin
	var cx := floori(f.x / chunk_m)
	var cz := floori(f.y / chunk_m)
	for j in range(maxi(cz - span, 0), mini(cz + span + 1, rows)):
		for i in range(maxi(cx - span, 0), mini(cx + span + 1, cols)):
			var c := Vector2i(i, j)
			var d := center(c).distance_to(focus)
			if d <= build_radius:
				out.append([c, lod_fn.call(d) if lod_fn.is_valid() else 0, d])
	out.sort_custom(func(a: Array, b: Array) -> bool: return a[2] < b[2])
	return out


## Frees far chunks, builds / re-LODs missing ones while the budget lasts (always at least one per call, so a slow
## chunk cannot starve the ring). Returns true while work is left.
func update(focus: Vector2, budget: StreamBudget) -> bool:
	for c in _recs.keys():
		if center(c).distance_to(focus) > free_radius:
			free_fn.call(c, _recs[c][1])
			_recs.erase(c)
			frees += 1
	var pending := false
	for w in wanted(focus):
		var c: Vector2i = w[0]
		var rec: Array = _recs.get(c, [])
		if not rec.is_empty() and rec[0] == w[1]:
			continue
		if not budget.allow():
			pending = true
			continue
		var payload: Variant = build_fn.call(c, w[1], rec[1] if not rec.is_empty() else null)
		_recs[c] = [w[1], payload]
		builds += 1
		budget.spent()
	return pending


func has_chunk(c: Vector2i) -> bool:
	return _recs.has(c)


func lod_of(c: Vector2i) -> int:
	return _recs[c][0] if _recs.has(c) else -1


func payload_of(c: Vector2i) -> Variant:
	return _recs[c][1] if _recs.has(c) else null


func chunk_count() -> int:
	return _recs.size()


## Frees everything (the layer is torn down).
func clear() -> void:
	for c in _recs.keys():
		free_fn.call(c, _recs[c][1])
	_recs.clear()
