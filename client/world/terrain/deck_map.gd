class_name DeckMap
extends RefCounted
## Multi-level walkable surfaces (S-060, docs/PROTOCOL.md 3.1): port of server world/decks.py, checked against
## shared/data/deck_vectors.json. The floor at (x, z) for someone standing at height y is the highest surface (deck or
## terrain) at or below y + STEP_UP; a point belongs to a surface inside its outline or within EPS of its boundary.
## Plain 64-bit floats and arrays throughout (Vector2 is 32-bit and would drift from the server).

const EPS := 0.02
const STEP_UP := 0.5
const STEP_DOWN := 0.5
const HEIGHT_TOL := 1e-6
const MITRE_MIN := 0.25
const RAIL_HALF_T := 0.1
const RAIL_H := 1.1
const LOS_BELOW := 0.3
const LOS_THICK := 0.4
const CELL := 4.0
const MARGIN := 0.5
const SAMPLE_STEP := 0.25

var surfaces := {}  ## id -> {"rails": Array, "mat": String, "draw": bool}
var _grid := {}  ## Vector2i -> Array of [id, xz, spec, [x0, z0, x1, z1]]


## Loads `res://data/world/<map>/decks.json`; null when the map has none.
static func load_map(map_id: String) -> DeckMap:
	var d := RegionData.read_json(RegionData.data_path("world/%s/decks.json" % map_id))
	return null if d.is_empty() else from_dict(d)


static func from_dict(d: Dictionary) -> DeckMap:
	var m := DeckMap.new()
	var list: Array = d.get("surfaces", [])
	for sd in list:
		m._add(sd)
	var ids := m.surfaces.keys()
	ids.sort()
	for sid in ids:
		for piece in m.surfaces[sid].pieces:
			m._index(sid, piece[0], piece[1])
	return m


func _add(d: Dictionary) -> void:
	var s := {"pieces": [], "rails": [], "segs": [], "mat": str(d.get("mat", "")),
		"draw": bool(d.get("draw", true))}
	surfaces[str(d.id)] = s
	match str(d.kind):
		"poly":
			_poly(s, d)
		"strip":
			_strip(s, d)
		"mesh":
			_mesh(s, d)


func _poly(s: Dictionary, d: Dictionary) -> void:
	var pts: Array = d.pts
	var plane := _plane(pts)
	var xz: Array = []
	for p in pts:
		xz.append([float(p[0]), float(p[2])])
	s.pieces.append([xz, ["p", plane[0], plane[1], plane[2], plane[3], plane[4]]])
	var edges: Array = d.edges
	for i in edges.size():
		if edges[i] is String and edges[i] == "rail":
			var j := (i + 1) % pts.size()
			_rail(s, xz[i], float(pts[i][1]), xz[j], float(pts[j][1]))


func _strip(s: Dictionary, d: Dictionary) -> void:
	var pts: Array = d.pts
	var quads := strip_sides(pts, float(d.width))
	var left: Array = quads[0]
	var right: Array = quads[1]
	var sides: Array = d.sides
	var ends: Array = d.ends
	for i in pts.size() - 1:
		var a: Array = pts[i]
		var b: Array = pts[i + 1]
		var dx := float(b[0]) - float(a[0])
		var dz := float(b[2]) - float(a[2])
		s.pieces.append([[left[i], left[i + 1], right[i + 1], right[i]],
			["s", float(a[0]), float(a[1]), float(a[2]), dx, dz, dx * dx + dz * dz, float(b[1]) - float(a[1])]])
		if sides[0] is String and sides[0] == "rail":
			_rail(s, left[i], float(a[1]), left[i + 1], float(b[1]))
		if sides[1] is String and sides[1] == "rail":
			_rail(s, right[i], float(a[1]), right[i + 1], float(b[1]))
	var n := pts.size() - 1
	if ends[0] is String and ends[0] == "rail":
		_rail(s, right[0], float(pts[0][1]), left[0], float(pts[0][1]))
	if ends[1] is String and ends[1] == "rail":
		_rail(s, left[n], float(pts[n][1]), right[n], float(pts[n][1]))


func _mesh(s: Dictionary, d: Dictionary) -> void:
	var opened := {}
	for o in d.get("open", []):
		opened["%d,%d" % [int(o[0]), int(o[1])]] = true
	var count := {}
	var keyed: Array = []
	var tris: Array = d.tris
	for ti in tris.size():
		var p: Array = tris[ti]
		var plane := _plane(p)
		var xz: Array = []
		for v in p:
			xz.append([float(v[0]), float(v[2])])
		s.pieces.append([xz, ["p", plane[0], plane[1], plane[2], plane[3], plane[4]]])
		for e in 3:
			var a: Array = xz[e]
			var b: Array = xz[(e + 1) % 3]
			var ka := Vector2i(roundi(a[0] * 100), roundi(a[1] * 100))
			var kb := Vector2i(roundi(b[0] * 100), roundi(b[1] * 100))
			var key := _edge_key(ka, kb)
			count[key] = int(count.get(key, 0)) + 1
			keyed.append([ti, e, key, p])
	for k in keyed:
		if int(count[k[2]]) == 1 and not opened.has("%d,%d" % [k[0], k[1]]):
			var a: Array = k[3][k[1]]
			var b: Array = k[3][(k[1] + 1) % 3]
			_rail(s, [float(a[0]), float(a[2])], float(a[1]), [float(b[0]), float(b[2])], float(b[1]))


static func _edge_key(a: Vector2i, b: Vector2i) -> String:
	var lo := a if (a.x < b.x or (a.x == b.x and a.y <= b.y)) else b
	var hi := b if lo == a else a
	return "%d,%d,%d,%d" % [lo.x, lo.y, hi.x, hi.y]


## Plane through the first vertices that are not collinear in xz: [h0, dh/dx, dh/dz, x0, z0].
static func _plane(p: Array) -> Array:
	var x0 := float(p[0][0])
	var y0 := float(p[0][1])
	var z0 := float(p[0][2])
	for i in range(1, p.size()):
		for j in range(i + 1, p.size()):
			var ux := float(p[i][0]) - x0
			var uy := float(p[i][1]) - y0
			var uz := float(p[i][2]) - z0
			var vx := float(p[j][0]) - x0
			var vy := float(p[j][1]) - y0
			var vz := float(p[j][2]) - z0
			var ny := uz * vx - ux * vz
			if absf(ny) > 1e-9:
				var nx := uy * vz - uz * vy
				var nz := ux * vy - uy * vx
				return [y0, -nx / ny, -nz / ny, x0, z0]
	return [y0, 0.0, 0.0, x0, z0]


## Left and right outline of a strip, mitred at the joints: [left, right], each an Array of [x, z].
static func strip_sides(pts: Array, width: float) -> Array:
	var hw := width / 2.0
	var n := pts.size()
	var norms: Array = []
	for i in n - 1:
		var dx := float(pts[i + 1][0]) - float(pts[i][0])
		var dz := float(pts[i + 1][2]) - float(pts[i][2])
		var dd := sqrt(dx * dx + dz * dz)
		norms.append([-dz / dd, dx / dd])
	var left: Array = []
	var right: Array = []
	for i in n:
		var ox: float
		var oz: float
		if i == 0 or i == n - 1:
			var nn: Array = norms[0 if i == 0 else norms.size() - 1]
			ox = nn[0] * hw
			oz = nn[1] * hw
		else:
			var a: Array = norms[i - 1]
			var b: Array = norms[i]
			var k := hw / maxf(1.0 + a[0] * b[0] + a[1] * b[1], MITRE_MIN)
			ox = (a[0] + b[0]) * k
			oz = (a[1] + b[1]) * k
		var x := float(pts[i][0])
		var z := float(pts[i][2])
		left.append([x + ox, z + oz])
		right.append([x - ox, z - oz])
	return [left, right]


## Rail collider box [1, cx, cz, half_w, half_d, cos, sin, y0, y1] of one edge (same layout as TerrainColliders boxes).
func _rail(s: Dictionary, a: Array, ya: float, b: Array, yb: float) -> void:
	var dx: float = b[0] - a[0]
	var dz: float = b[1] - a[1]
	var n := sqrt(dx * dx + dz * dz)
	if n < 1e-6:
		return
	s.segs.append([Vector3(a[0], ya, a[1]), Vector3(b[0], yb, b[1])])
	s.rails.append([1, (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0, n / 2.0 + RAIL_HALF_T, RAIL_HALF_T, dx / n, -dz / n,
		minf(ya, yb), maxf(ya, yb) + RAIL_H])


func _index(sid: String, xz: Array, spec: Array) -> void:
	var x0 := INF
	var x1 := -INF
	var z0 := INF
	var z1 := -INF
	for p in xz:
		x0 = minf(x0, p[0])
		x1 = maxf(x1, p[0])
		z0 = minf(z0, p[1])
		z1 = maxf(z1, p[1])
	x0 -= EPS
	z0 -= EPS
	x1 += EPS
	z1 += EPS
	var item := [sid, xz, spec, [x0, z0, x1, z1]]
	for i in range(floori((x0 - MARGIN) / CELL), floori((x1 + MARGIN) / CELL) + 1):
		for j in range(floori((z0 - MARGIN) / CELL), floori((z1 + MARGIN) / CELL) + 1):
			var key := Vector2i(i, j)
			if not _grid.has(key):
				_grid[key] = []
			_grid[key].append(item)


## Every rail collider box, surfaces ordered by id.
func rail_boxes() -> Array:
	var out: Array = []
	var ids := surfaces.keys()
	ids.sort()
	for sid in ids:
		out.append_array(surfaces[sid].rails)
	return out


## Every rail edge as [from, to] Vector3 pairs (for drawing; the colliders are `rail_boxes`).
func rail_segments() -> Array:
	var out: Array = []
	for sid in surfaces:
		if surfaces[sid].draw:
			out.append_array(surfaces[sid].segs)
	return out


func near(x: float, z: float) -> bool:
	return _grid.has(Vector2i(floori(x / CELL), floori(z / CELL)))


static func _seg_d2(px: float, pz: float, ax: float, az: float, bx: float, bz: float) -> float:
	var dx := bx - ax
	var dz := bz - az
	var l2 := dx * dx + dz * dz
	var t := 0.0 if l2 < 1e-12 else minf(maxf(((px - ax) * dx + (pz - az) * dz) / l2, 0.0), 1.0)
	var ex := px - (ax + dx * t)
	var ez := pz - (az + dz * t)
	return ex * ex + ez * ez


## Inside the polygon or within EPS of its boundary.
static func _inside(px: float, pz: float, xz: Array) -> bool:
	var inside := false
	var j := xz.size() - 1
	for i in xz.size():
		var ax: float = xz[j][0]
		var az: float = xz[j][1]
		var bx: float = xz[i][0]
		var bz: float = xz[i][1]
		if (az > pz) != (bz > pz) and px < (bx - ax) * (pz - az) / (bz - az) + ax:
			inside = not inside
		j = i
	if inside:
		return true
	j = xz.size() - 1
	for i in xz.size():
		if _seg_d2(px, pz, xz[j][0], xz[j][1], xz[i][0], xz[i][1]) <= EPS * EPS:
			return true
		j = i
	return false


static func _height(spec: Array, x: float, z: float) -> float:
	if spec[0] == "p":
		return spec[1] + spec[2] * (x - spec[4]) + spec[3] * (z - spec[5])
	var t := minf(maxf(((x - spec[1]) * spec[4] + (z - spec[3]) * spec[5]) / spec[6], 0.0), 1.0)
	return spec[2] + spec[7] * t


## [height, id] of every deck surface at (x, z), one entry per surface (its highest), ordered by id.
func at(x: float, z: float) -> Array:
	var found := {}
	for it in _grid.get(Vector2i(floori(x / CELL), floori(z / CELL)), []):
		var bb: Array = it[3]
		if x >= bb[0] and x <= bb[2] and z >= bb[1] and z <= bb[3] and _inside(x, z, it[1]):
			var h := _height(it[2], x, z)
			if not found.has(it[0]) or h > found[it[0]]:
				found[it[0]] = h
	var ids := found.keys()
	ids.sort()
	var out: Array = []
	for sid in ids:
		out.append([found[sid], sid])
	return out


## The floor rule: [height, id or ""] of the highest surface (decks, then the terrain at `ground`) at or below
## y + STEP_UP, a deck winning a tie; an empty array when every surface is higher.
func floor_at(x: float, z: float, y: float, ground: float) -> Array:
	var lim := y + STEP_UP + HEIGHT_TOL
	var best: Array = []
	for hs in at(x, z):
		if hs[0] <= lim and (best.is_empty() or hs[0] > best[0]):
			best = [hs[0], hs[1]]
	if ground <= lim and (best.is_empty() or ground > best[0]):
		best = [ground, ""]
	return best


## Where something falling at height y lands: [height, id or ""], the highest surface at or below y.
func land(x: float, z: float, y: float, ground: float) -> Array:
	var best := [ground, ""]
	for hs in at(x, z):
		if hs[0] <= y + HEIGHT_TOL and hs[0] > best[0]:
			best = [hs[0], hs[1]]
	return best


## A step by someone at height y onto (x, z): ["walk" | "fall" | "block", floor height, id or ""].
func step(y: float, x: float, z: float, ground: float) -> Array:
	var f := floor_at(x, z, y, ground)
	if f.is_empty():
		return ["block", ground, ""]
	return ["walk" if f[0] >= y - STEP_DOWN - HEIGHT_TOL else "fall", f[0], f[1]]


func sight_blocked(x0: float, z0: float, y0: float, x1: float, z1: float, y1: float) -> bool:
	return segment_blocked(x0, z0, y0, x1, z1, y1, LOS_BELOW, LOS_THICK)


## Does a deck floor or underside cut the segment? At each sample a deck whose height lies in
## [lowest height - below, highest height + above] over the sampled step blocks.
func segment_blocked(x0: float, z0: float, y0: float, x1: float, z1: float, y1: float, below: float, above: float) -> bool:
	var dist := sqrt((x1 - x0) * (x1 - x0) + (z1 - z0) * (z1 - z0))
	var n := maxi(1, ceili(dist / SAMPLE_STEP))
	var prev := y0
	for i in range(1, n + 1):
		var t := float(i) / n
		var x := x0 + (x1 - x0) * t
		var z := z0 + (z1 - z0) * t
		var y := y0 + (y1 - y0) * t
		if near(x, z):
			var lo := minf(prev, y) - below
			var hi := maxf(prev, y) + above
			for hs in at(x, z):
				if hs[0] >= lo and hs[0] <= hi:
					return true
		prev = y
	return false
