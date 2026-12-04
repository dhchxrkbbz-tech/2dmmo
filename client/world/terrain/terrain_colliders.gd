class_name TerrainColliders
extends RefCounted
## Object collision of a terrain map: circles and rotated boxes in a coarse hash grid, plus bush slow zones.
## Exact port of server Colliders / _object_colliders / _push (world/region.py); item order per cell matters.
## circle = [0, x, z, r]; box = [1, cx, cz, half_w, half_d, cos, sin] (local axes x = (cos, -sin), z = (sin, cos)).

const CELL := 4.0
const REACH := 1.2

var _solid := {}
var _slow := {}


static func build(objects: Array) -> TerrainColliders:
	var c := TerrainColliders.new()
	for ob in objects:
		var col: Variant = ob.get("collision")
		var shapes: Array = col if col is Array else ([col] if col != null else [])
		var x: float = ob.pos[0]
		var z: float = ob.pos[1]
		for sh in shapes:
			if sh.shape == "circle":
				if sh.get("solid", true):
					c._put(c._solid, [0, x, z, float(sh.r)], x, z, float(sh.r) + REACH, float(sh.r) + REACH)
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
			c._put(c._solid, [1, bx, bz, hw, hd, cs, sn], bx, bz, ex + REACH, ez + REACH)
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
