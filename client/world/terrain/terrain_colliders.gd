class_name TerrainColliders
extends RefCounted
## Object collision of a terrain map: circles and rotated boxes in a coarse hash grid, plus bush slow zones.
## Exact port of server Colliders / _object_colliders / _push (world/region.py); item order per cell matters.
## circle = [0, x, z, r(, y0, y1)]; box = [1, cx, cz, half_w, half_d, cos, sin(, y0, y1)] (local axes x = (cos, -sin),
## z = (sin, cos)); tapered trunk = [2, x, z, r_max, y0, y1, profile]. A shape with a height range only acts on a body
## whose interval [floor + BODY_LO, floor + BODY_HI] overlaps it. Deck rails come first, like on the server.

const CELL := 4.0
const REACH := 1.2
const BODY_LO := 0.3
const BODY_HI := 1.8

var _solid := {}
var _slow := {}


static func build(objects: Array, rails: Array = []) -> TerrainColliders:
	var c := TerrainColliders.new()
	for r in rails:
		var ex: float = r[3] * absf(r[5]) + r[4] * absf(r[6])
		var ez: float = r[3] * absf(r[6]) + r[4] * absf(r[5])
		c._put(c._solid, r + [true], r[1], r[2], ex + REACH, ez + REACH)
	for ob in objects:
		var col: Variant = ob.get("collision")
		var shapes: Array = col if col is Array else ([col] if col != null else [])
		var x: float = ob.pos[0]
		var z: float = ob.pos[1]
		for sh in shapes:
			var rng: Array = [float(sh.y0), float(sh.y1)] if sh.has("y0") and sh.has("y1") else []
			if sh.shape == "circle":
				if sh.get("solid", true):
					var item: Array = [0, x, z, float(sh.r)] + rng
					var reach := float(sh.r)
					if sh.has("profile") and not rng.is_empty():
						var prof: Array = []
						reach = 0.0
						for pr in sh.profile:
							prof.append([float(pr[0]), float(pr[1])])
							reach = maxf(reach, float(pr[1]))
						item = [2, x, z, reach] + rng + [prof]
					c._put(c._solid, item, x, z, reach + REACH, reach + REACH)
				elif sh.has("slow"):
					c._put(c._slow, [x, z, float(sh.r), float(sh.slow)], x, z, float(sh.r), float(sh.r))
				continue
			if not sh.get("solid", true):
				continue
			var cs := cos(float(ob.yaw))
			var sn := sin(float(ob.yaw))
			var off: Array = sh.get("offset", [0, 0])
			var hw: float = sh.size[0] / 2.0
			var hd: float = sh.size[1] / 2.0
			var bx: float = x + off[0] * cs + off[1] * sn
			var bz: float = z - off[0] * sn + off[1] * cs
			var ex := hw * absf(cs) + hd * absf(sn)
			var ez := hw * absf(sn) + hd * absf(cs)
			c._put(c._solid, [1, bx, bz, hw, hd, cs, sn] + rng, bx, bz, ex + REACH, ez + REACH)
	return c


func _put(grid: Dictionary, item: Array, cx: float, cz: float, ex: float, ez: float) -> void:
	for i in range(floori((cx - ex) / CELL), floori((cx + ex) / CELL) + 1):
		for j in range(floori((cz - ez) / CELL), floori((cz + ez) / CELL) + 1):
			var key := Vector2i(i, j)
			if not grid.has(key):
				grid[key] = []
			grid[key].append(item)


func near(x: float, z: float) -> Array:
	return _solid.get(Vector2i(floori(x / CELL), floori(z / CELL)), [])


func slow(x: float, z: float) -> float:
	var k := 1.0
	for s in _slow.get(Vector2i(floori(x / CELL), floori(z / CELL)), []):
		if (x - s[0]) * (x - s[0]) + (z - s[1]) * (z - s[1]) < s[2] * s[2]:
			k = minf(k, s[3])
	return k


func solid_count() -> int:
	var n := 0
	for k in _solid:
		n += _solid[k].size()
	return n


## Deck rails carry a trailing marker: they stop walkers, but the camera and the picking ray look through them.
static func is_rail(sh: Array) -> bool:
	return sh.size() == 10


## [y0, y1] of a shape with a height range, else an empty array.
static func yrange(sh: Array) -> Array:
	if sh[0] == 1:
		return [sh[7], sh[8]] if sh.size() >= 9 else []
	return [sh[4], sh[5]] if sh.size() >= 6 else []


## Largest radius of a tapering trunk ([[y, r], ...], linear between samples, constant beyond) over heights lo..hi.
static func profile_radius(profile: Array, lo: float, hi: float) -> float:
	var best := maxf(_profile_at(profile, lo), _profile_at(profile, hi))
	for p in profile:
		if p[0] > lo and p[0] < hi:
			best = maxf(best, p[1])
	return best


static func _profile_at(profile: Array, y: float) -> float:
	if y <= profile[0][0]:
		return profile[0][1]
	for i in profile.size() - 1:
		var a: Array = profile[i]
		var b: Array = profile[i + 1]
		if y <= b[0]:
			return a[1] + (b[1] - a[1]) * (y - a[0]) / (b[0] - a[0])
	return profile[profile.size() - 1][1]


## The shape that acts on a body standing at floor `y` (NAN: no floor known, ranged shapes are skipped), or an empty
## array when it does not reach the body. A tapered trunk becomes a circle of its widest radius over the body.
static func for_body(sh: Array, y: float) -> Array:
	var yr := yrange(sh)
	if yr.is_empty():
		return sh
	if is_nan(y) or yr[1] < y + BODY_LO or yr[0] > y + BODY_HI:
		return []
	if sh[0] == 2:
		return [0, sh[1], sh[2], profile_radius(sh[6], y + BODY_LO, y + BODY_HI)]
	return sh


## Pushes a circle of radius r out of one shape: [x, z, hit].
static func push(sh: Array, x: float, z: float, r: float) -> Array:
	if sh[0] == 0:
		var dx: float = x - sh[1]
		var dz: float = z - sh[2]
		var lim: float = sh[3] + r
		var d2 := dx * dx + dz * dz
		if d2 >= lim * lim:
			return [x, z, false]
		var d := sqrt(d2)
		var nx := 1.0
		var nz := 0.0
		if d > 1e-9:
			nx = dx / d
			nz = dz / d
		return [sh[1] + nx * lim, sh[2] + nz * lim, true]
	var cx: float = sh[1]
	var cz: float = sh[2]
	var hx: float = sh[3]
	var hz: float = sh[4]
	var c: float = sh[5]
	var s: float = sh[6]
	var dx2 := x - cx
	var dz2 := z - cz
	var lx := dx2 * c - dz2 * s
	var lz := dx2 * s + dz2 * c
	var px := minf(maxf(lx, -hx), hx)
	var pz := minf(maxf(lz, -hz), hz)
	var ex := lx - px
	var ez := lz - pz
	var e2 := ex * ex + ez * ez
	if e2 >= r * r:
		return [x, z, false]
	if e2 > 1e-12:
		var d2 := sqrt(e2)
		lx = px + ex / d2 * r
		lz = pz + ez / d2 * r
	else:
		var best := [lx + hx, -1, 0]
		for g in [[hx - lx, 1, 0], [lz + hz, 0, -1], [hz - lz, 0, 1]]:
			if MoveStep._gap_less(g, best):
				best = g
		lx += best[1] * (best[0] + r)
		lz += best[2] * (best[0] + r)
	return [cx + lx * c + lz * s, cz - lx * s + lz * c, true]
