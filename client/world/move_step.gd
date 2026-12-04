class_name MoveStep
extends RefCounted
## Exact port of the server movement step (server/src/haelion_server/world/region.py
## `Region.resolve` and world.py `_step`). Keep both in sync (docs/PROTOCOL.md).
## Positions are plain float pairs [x, z] (64-bit); Vector2 is 32-bit and would drift from the server.

const PLAYER_RADIUS := 0.4
const TICK_DT := 0.05


## Collision data from a region JSON: circles [x, z, r], boxes [x0, z0, x1, z1], bounds.
static func build(region: Dictionary) -> Dictionary:
	var circles: Array = []
	var boxes: Array = []
	for ob in region.obstacles:
		var x: float = ob.pos[0]
		var z: float = ob.pos[1]
		if ob.shape == "circle":
			circles.append([x, z, float(ob.radius)])
		else:
			var w: float = ob.size[0]
			var h: float = ob.size[1]
			boxes.append([x - w / 2, z - h / 2, x + w / 2, z + h / 2])
	var col := {
		"circles": circles,
		"boxes": boxes,
		"min": [float(region.bounds.min[0]), float(region.bounds.min[1])],
		"max": [float(region.bounds.max[0]), float(region.bounds.max[1])],
	}
	var terrain: TerrainData = TerrainData.get_map(str(region.terrain)) if region.get("terrain") != null else null
	if terrain != null:
		col["terrain"] = terrain
	return col


## Pushes a circle of radius r out of all obstacles and back inside the bounds.
static func resolve(col: Dictionary, x: float, z: float, r: float) -> Array:
	for _i in 3:
		var moved := false
		for c in col.circles:
			var dx: float = x - c[0]
			var dz: float = z - c[1]
			var lim: float = c[2] + r
			var d2 := dx * dx + dz * dz
			if d2 < lim * lim:
				var d := sqrt(d2)
				var nx := 1.0
				var nz := 0.0
				if d > 1e-9:
					nx = dx / d
					nz = dz / d
				x = c[0] + nx * lim
				z = c[1] + nz * lim
				moved = true
		for b in col.boxes:
			var px := minf(maxf(x, b[0]), b[2])
			var pz := minf(maxf(z, b[1]), b[3])
			var dx: float = x - px
			var dz: float = z - pz
			var d2 := dx * dx + dz * dz
			if d2 >= r * r:
				continue
			if d2 > 1e-12:
				var d := sqrt(d2)
				x = px + dx / d * r
				z = pz + dz / d * r
			else:
				var best := [x - b[0], -1, 0]
				for g in [[b[2] - x, 1, 0], [z - b[1], 0, -1], [b[3] - z, 0, 1]]:
					if _gap_less(g, best):
						best = g
				x += best[1] * (best[0] + r)
				z += best[2] * (best[0] + r)
			moved = true
		if col.has("terrain"):
			for sh in col.terrain.colliders.near(x, z):
				var p := TerrainColliders.push(sh, x, z, r)
				x = p[0]
				z = p[1]
				moved = moved or p[2]
		if not moved:
			break
	return [
		minf(maxf(x, col.min[0] + r), col.max[0] - r),
		minf(maxf(z, col.min[1] + r), col.max[1] - r)]


## One server tick of player movement; the move is clamped to length 1 like the server does.
static func step(col: Dictionary, x: float, z: float, mx: float, mz: float, speed: float) -> Array:
	var length := sqrt(mx * mx + mz * mz)
	if length > 1.0:
		mx /= length
		mz /= length
	if length <= 0.0:
		return [x, z]
	var k: float = col.terrain.speed_mult(x, z) if col.has("terrain") else 1.0
	return move(col, x, z, x + mx * speed * k * TICK_DT, z + mz * speed * k * TICK_DT, PLAYER_RADIUS)


## Walk toward (tx, tz): obstacles push out; terrain that is too steep stops the step, which then slides along the axis
## that still works (server Region.move; the player can swim).
static func move(col: Dictionary, x: float, z: float, tx: float, tz: float, r: float) -> Array:
	var rr := resolve(col, tx, tz, r)
	if not col.has("terrain") or col.terrain.can_step(x, z, rr[0], rr[1], true):
		return rr
	var best := [x, z]
	var gain := 1e-9
	for c in [resolve(col, tx, z, r), resolve(col, x, tz, r)]:
		var g := sqrt((c[0] - x) * (c[0] - x) + (c[1] - z) * (c[1] - z))
		if g > gain and col.terrain.can_step(x, z, c[0], c[1], true):
			best = c
			gain = g
	return best


## Python tuple ordering (gap, sx, sz).
static func _gap_less(a: Array, b: Array) -> bool:
	if a[0] != b[0]:
		return a[0] < b[0]
	if a[1] != b[1]:
		return a[1] < b[1]
	return a[2] < b[2]
