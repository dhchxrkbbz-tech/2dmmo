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
		col["fall"] = GameData.balance().get("fall", {"gravity": 20.0, "terminal_mps": 30.0, "air_control": 0.5})
	return col


## Pushes a circle of radius r out of all obstacles and back inside the bounds. With a floor height `y` the colliders
## that have a height range count when it overlaps the body; without it (NAN) those are skipped.
static func resolve(col: Dictionary, x: float, z: float, r: float, y: float = NAN) -> Array:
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
			for shape in col.terrain.colliders.near(x, z):
				var sh := TerrainColliders.for_body(shape, y)
				if sh.is_empty():
					continue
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


## Floor state of a body on a map with decks: `deck` is the surface id ("" = terrain), `fy` the floor y while on a deck or
## falling, `fall` is [y, vy, top] while airborne off an open edge (empty = grounded).
static func new_body(x: float, z: float) -> Dictionary:
	return {"x": x, "z": z, "deck": "", "fy": 0.0, "fall": []}


static func has_decks(col: Dictionary) -> bool:
	return col.has("terrain") and col.terrain.decks != null


## Floor height under the body (server `Region.y_of`): its deck or fall height, else the terrain.
static func body_floor(col: Dictionary, b: Dictionary) -> float:
	return b.fy if (b.deck != "" or not b.fall.is_empty()) else col.terrain.height(b.x, b.z)


## One tick of a fall (server `_fall`): true when the body touched a surface.
static func fall_tick(col: Dictionary, b: Dictionary) -> bool:
	var cfg: Dictionary = col.fall
	var y: float = b.fall[0]
	var vy := minf(float(b.fall[1]) + float(cfg.gravity) * TICK_DT, float(cfg.terminal_mps))
	var ny := y - vy * TICK_DT
	var t: TerrainData = col.terrain
	var land: Array = t.decks.land(b.x, b.z, y, t.height(b.x, b.z))
	if land[0] < ny:
		b.fall = [ny, vy, b.fall[2]]
		b.fy = ny
		return false
	b.fall = []
	b.deck = land[1]
	b.fy = land[0] if land[1] != "" else 0.0
	return true


## One step toward (tx, tz) on a map with decks (server `Region.walk3`): [x, z, deck, floor y, fell].
static func walk3(col: Dictionary, b: Dictionary, tx: float, tz: float) -> Array:
	if not b.fall.is_empty():
		var rr := resolve(col, tx, tz, PLAYER_RADIUS, b.fy)
		return [rr[0], rr[1], "", b.fy, false]
	var on_deck: bool = b.deck != ""
	var cur: float = b.fy if on_deck else col.terrain.height(b.x, b.z)
	var res: Variant = _attempt(col, b, tx, tz, on_deck, cur)
	if res != null:
		return res
	var best: Array = [b.x, b.z, b.deck, b.fy, false]
	var gain := 1e-9
	for c in [[tx, b.z], [b.x, tz]]:
		var alt: Variant = _attempt(col, b, c[0], c[1], on_deck, cur)
		if alt != null:
			var g := sqrt((alt[0] - b.x) * (alt[0] - b.x) + (alt[1] - b.z) * (alt[1] - b.z))
			if g > gain:
				best = alt
				gain = g
	return best


static func _attempt(col: Dictionary, b: Dictionary, ax: float, az: float, on_deck: bool, cur: float) -> Variant:
	var t: TerrainData = col.terrain
	var rr := resolve(col, ax, az, PLAYER_RADIUS, cur)
	var rx: float = rr[0]
	var rz: float = rr[1]
	if not on_deck and not t.decks.near(rx, rz):
		return [rx, rz, "", 0.0, false] if t.can_step(b.x, b.z, rx, rz, true) else null
	var st: Array = t.decks.step(cur, rx, rz, t.height(rx, rz))
	if not on_deck:
		if st[2] == "":
			return [rx, rz, "", 0.0, false] if t.can_step(b.x, b.z, rx, rz, true) else null
		return [rx, rz, st[2], st[1], false] if st[0] == "walk" else null
	if st[0] == "block":
		return null
	if st[0] == "fall":
		return [rx, rz, "", cur, true]
	return [rx, rz, st[2], st[1] if st[2] != "" else 0.0, false]


## One server tick for the own body on a map with decks: the fall advances, then the input step (`speed` includes every
## multiplier; aloft there is no terrain slowdown, a fall steers with `air_control`). `jy` is the jump height that
## carries into a fall. Returns true when the body touched a surface this tick.
static func step3(col: Dictionary, b: Dictionary, mx: float, mz: float, speed: float, jy: float, simulate: bool) -> bool:
	var landed := false
	if not b.fall.is_empty():
		landed = fall_tick(col, b)
	if not simulate:
		return landed
	var length := sqrt(mx * mx + mz * mz)
	if length > 1.0:
		mx /= length
		mz /= length
	if length <= 0.0:
		return landed
	var aloft: bool = b.deck != "" or not b.fall.is_empty()
	var k: float = 1.0 if aloft else col.terrain.speed_mult(b.x, b.z)
	if not b.fall.is_empty():
		k *= float(col.fall.air_control)
	var w := walk3(col, b, b.x + mx * speed * k * TICK_DT, b.z + mz * speed * k * TICK_DT)
	b.x = w[0]
	b.z = w[1]
	if w[4]:
		b.fall = [w[3] + jy, 0.0, w[3] + jy]
		b.fy = w[3] + jy
		b.deck = ""
	elif b.fall.is_empty():
		b.deck = w[2]
		b.fy = w[3]
	return landed


## Python tuple ordering (gap, sx, sz).
static func _gap_less(a: Array, b: Array) -> bool:
	if a[0] != b[0]:
		return a[0] < b[0]
	if a[1] != b[1]:
		return a[1] < b[1]
	return a[2] < b[2]
