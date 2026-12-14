extends SceneTree
## Headless unit test of the multi-level walking port (C-075): godot --headless --path client -s res://tests/deck_test.gd
## Runs every case of shared/data/deck_vectors.json and walks the synthetic map of tests/fixtures/deckworld.

const FIXTURE := "res://tests/fixtures/deckworld/%s.json"
const SPEED := 5.0  ## 0.25 m per tick

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _flat_terrain(decks: DeckMap, objects: Array) -> TerrainData:
	var n := 110
	var meta := {"resolution_m": 2.0, "width_px": n, "height_px": n, "size_m": [220.0, 220.0], "origin_m": [0.0, 0.0],
		"height_min": 0.0, "height_max": 1.0, "water_depth_max": 1.0}
	var t := TerrainData.new()
	t._init_from("flat", meta, PackedByteArray(), PackedByteArray(), PackedByteArray(), objects, {}, {}, {}, decks)
	var zeros := PackedByteArray()
	zeros.resize(2 * n * n)
	t._height = zeros
	t._water = zeros
	var slope := PackedByteArray()
	slope.resize(n * n)
	t._slope = slope
	return t


func _col(decks: DeckMap, objects: Array) -> Dictionary:
	return {"circles": [], "boxes": [], "min": [-60.0, -60.0], "max": [160.0, 160.0],
		"terrain": _flat_terrain(decks, objects), "fall": GameData.balance().fall}


func _walk(col: Dictionary, b: Dictionary, tx: float, tz: float, ticks: int = 600) -> float:
	var worst := 0.0
	for _i in ticks:
		var dx: float = tx - b.x
		var dz: float = tz - b.z
		var d := sqrt(dx * dx + dz * dz)
		if d < 0.02:
			break
		var k := minf(1.0, d / 0.25)
		var before := MoveStep.body_floor(col, b)
		MoveStep.step3(col, b, dx / d * k, dz / d * k, SPEED, 0.0, true)
		worst = maxf(worst, absf(MoveStep.body_floor(col, b) - before))
		if not b.fall.is_empty():
			break
	return worst


func _settle(col: Dictionary, b: Dictionary) -> int:
	var n := 0
	while not b.fall.is_empty() and n < 400:
		MoveStep.step3(col, b, 0.0, 0.0, SPEED, 0.0, true)
		n += 1
	return n


func _body(col: Dictionary, x: float, z: float, y: Variant = null) -> Dictionary:
	var b := MoveStep.new_body(x, z)
	if y != null:
		var f: Array = col.terrain.decks.floor_at(x, z, float(y), col.terrain.height(x, z))
		b.deck = f[1]
		b.fy = f[0] if f[1] != "" else 0.0
	return b


func _run() -> void:
	_vectors()
	var decks := DeckMap.from_dict(RegionData.read_json(FIXTURE % "decks"))
	var objects: Array = RegionData.read_json(FIXTURE % "objects").objects
	var col := _col(decks, objects)
	_ramp_and_platform(col)
	_fall_and_bridge(col)
	_house_and_trunk(col)
	_spiral_and_log(col)
	_prediction(col)
	_camera_cut(decks)
	quit(1 if _fails > 0 else 0)


func _vectors() -> void:
	var v := RegionData.read_json(ProjectSettings.globalize_path("res://").path_join("../shared/data/deck_vectors.json"))
	_check(not v.is_empty(), "deck_vectors.json loads")
	var m := DeckMap.from_dict(v.decks)
	_check(v.eps == DeckMap.EPS and v.step_up == DeckMap.STEP_UP and v.step_down == DeckMap.STEP_DOWN, "constants match the vectors")
	var bad := 0
	for c in v.floor:
		var f := m.floor_at(c.x, c.z, c.y, c.get("ground", v.ground_y))
		var want: Variant = c.h
		var sid: Variant = null if f.is_empty() or f[1] == "" else f[1]
		if (want == null) != f.is_empty() or (want != null and absf(f[0] - float(want)) > 0.005) or sid != c.surface:
			bad += 1
			print("  floor mismatch ", c, " got ", f)
	_check(bad == 0, "floor vectors (%d)" % v.floor.size())
	bad = 0
	for c in v.step:
		var s := m.step(c.y, c.x, c.z, v.ground_y)
		if s[0] != c.kind or absf(s[1] - c.h) > 0.005 or (_none_if_empty(s[2])) != c.surface:
			bad += 1
			print("  step mismatch ", c, " got ", s)
	_check(bad == 0, "step vectors (%d)" % v.step.size())
	bad = 0
	for c in v.land:
		var l := m.land(c.x, c.z, c.y, v.ground_y)
		if absf(l[0] - c.h) > 0.005 or _none_if_empty(l[1]) != c.surface:
			bad += 1
			print("  land mismatch ", c, " got ", l)
	_check(bad == 0, "land vectors (%d)" % v.land.size())
	bad = 0
	for c in v.sight:
		if m.sight_blocked(c.from[0], c.from[1], c.from[2], c.to[0], c.to[1], c.to[2]) != c.blocked:
			bad += 1
			print("  sight mismatch ", c)
	_check(bad == 0, "sight vectors (%d)" % v.sight.size())
	bad = 0
	for sid in v.rails:
		var got: Array = m.surfaces[sid].rails
		var want: Array = v.rails[sid]
		if got.size() != want.size():
			bad += 1
			continue
		for i in got.size():
			for k in 8:
				if absf(float(got[i][k + 1]) - float(want[i][k])) > 1e-3:
					bad += 1
	_check(bad == 0, "rail boxes of every surface (%d surfaces)" % v.rails.size())


func _none_if_empty(s: String) -> Variant:
	return null if s == "" else s


func _ramp_and_platform(col: Dictionary) -> void:
	var b := _body(col, -12.0, 15.0)
	var worst := _walk(col, b, 15.0, 15.0)
	_check(b.deck == "plat" and absf(b.fy - 6.0) < 1e-6, "ramp up onto the platform at 6 m (deck %s fy %.2f)" % [b.deck, b.fy])
	_check(worst < 0.1, "no vertical jump on the ramp (worst %.3f)" % worst)
	_walk(col, b, 12.0, 15.0)
	_walk(col, b, -12.0, 15.0)
	_check(b.deck == "" and absf(b.fy) < 1e-6 and absf(b.x + 12.0) < 0.05, "walked back down the ramp to the ground")
	var s := _body(col, 30.0, 15.0)
	_walk(col, s, 15.0, 15.0)
	_check(s.deck == "" and absf(s.x - 15.0) < 0.05, "ground walker passes under the 6 m platform and stays on the ground")
	var w := _body(col, 18.0, 13.0, 6.0)
	for _i in 60:
		MoveStep.step3(col, w, 1.0, 0.0, SPEED, 0.0, true)
	_check(w.deck == "plat" and w.x < 19.55 and w.x > 19.3, "platform rail edge stops the walker (x %.2f)" % w.x)


func _fall_and_bridge(col: Dictionary) -> void:
	var b := _body(col, 12.0, 12.0, 6.0)
	_walk(col, b, 12.0, 7.0)
	_check(not b.fall.is_empty(), "open edge: the walker starts to fall")
	var top: float = b.fall[2]
	var n := _settle(col, b)
	_check(b.fall.is_empty() and b.deck == "" and absf(b.fy) < 1e-6, "lands on the ground (%d ticks, from %.2f)" % [n, top])
	var c := _body(col, 15.0, 12.0, 6.0)
	_walk(col, c, 15.0, 7.0)
	_settle(col, c)
	_check(c.deck == "bridge" and absf(c.fy - 3.0) < 1e-6, "falls onto the bridge crossing under the platform")
	_walk(col, c, 15.0, 25.0)
	_check(c.deck == "bridge" and absf(c.z - 25.0) < 0.05, "walks the bridge from end to end under the platform")
	_check(col.terrain.decks.step(3.0, 15.0, 15.0, 0.0)[0] == "walk", "bridge floor under the platform is a walk step")
	var d := _body(col, 15.0, 3.0, 3.0)
	for _i in 12:
		MoveStep.step3(col, d, 1.0, 0.0, SPEED, 0.0, true)
	_check(not d.fall.is_empty(), "bridge has open sides: leaving it falls")
	var air := _body(col, 15.0, 12.0, 6.0)
	_walk(col, air, 15.0, 8.0)
	var z0: float = air.z
	for _i in 4:
		MoveStep.step3(col, air, 0.0, -1.0, SPEED, 0.0, true)
	_check(absf((z0 - air.z) - 4 * 0.25 * float(col.fall.air_control)) < 1e-6, "air control scales the horizontal speed")
	var first := _body(col, 12.0, 11.0, 6.0)
	_walk(col, first, 12.0, 8.0)
	var y0: float = first.fy
	MoveStep.step3(col, first, 0.0, 0.0, SPEED, 0.0, true)
	var expect: float = y0 - minf(float(col.fall.gravity) * 0.05, float(col.fall.terminal_mps)) * 0.05
	_check(absf(first.fy - expect) < 1e-9, "fall tick: gravity 20 m/s2, 20 Hz")


func _house_and_trunk(col: Dictionary) -> void:
	var b := _body(col, 36.0, 70.0)
	_walk(col, b, 66.0, 70.0)
	_check(b.deck == "hplat", "house ramp leads onto the house platform")
	_walk(col, b, 74.0, 69.0)
	_check(b.deck == "hfloor" and absf(b.x - 74.0) < 0.1, "walks through the 1.4 m doorway into the house")
	var w := _body(col, 66.0, 64.0, 6.0)
	for _i in 40:
		MoveStep.step3(col, w, 1.0, 0.0, SPEED, 0.0, true)
	_check(w.x < 69.65, "wall beside the door stops the walker (x %.2f)" % w.x)
	var g := _body(col, 66.0, 64.0)
	_walk(col, g, 74.0, 64.0)
	_check(g.deck == "" and g.x > 73.9, "ranged wall colliders do not touch a ground walker")
	var r1 := MoveStep.resolve(col, 51.0, 45.0, 0.4, 0.0)
	_check(absf(r1[0] - (50.0 + 1.45 + 0.4)) < 1e-6, "tapered trunk: widest radius over the body on the ground (1.45 m at 0.3 m) (%.3f)" % r1[0])
	var r2 := MoveStep.resolve(col, 50.5, 45.0, 0.4, 6.0)
	_check(absf(r2[0] - (50.0 + 0.4 + 0.4)) < 1e-6, "tapered trunk is thinner 6 m up (%.3f)" % r2[0])
	var r3 := MoveStep.resolve(col, 50.5, 45.0, 0.4, 20.0)
	_check(absf(r3[0] - 50.5) < 1e-9, "trunk range ends above 12 m")
	var r4 := MoveStep.resolve(col, 50.5, 45.0, 0.4)
	_check(absf(r4[0] - 50.5) < 1e-9, "without a floor height ranged colliders are skipped")


func _spiral_and_log(col: Dictionary) -> void:
	var m: DeckMap = col.terrain.decks
	var b := _body(col, 36.0, 80.0)
	var pts: Array = []
	for s in RegionData.read_json(FIXTURE % "decks").surfaces:
		if s.id == "spiral":
			pts = s.pts
	var worst := 0.0
	for p in pts:
		worst = maxf(worst, _walk(col, b, p[0], p[2]))
	_check(b.deck == "spiral" and absf(b.fy - 6.0) < 0.05, "walks the spiral strip up to 6 m (fy %.2f)" % b.fy)
	_check(worst < 0.2, "no vertical jump on the spiral (worst %.3f)" % worst)
	var lg := _body(col, 20.0, 60.0, 2.0)
	_walk(col, lg, 25.0, 60.0)
	_check(absf(lg.fy - 1.5) < 0.02 and m.at(25.0, 60.0)[0][1] == "log", "sagging log: height follows the centreline")


## Server-identical replay: feeding the predictor its own results never moves it (no rubber banding), and a server
## state that differs is adopted and replayed.
func _prediction(col: Dictionary) -> void:
	var p := Predictor.new(col, SPEED, -12.0, 15.0)
	var worst := 0.0
	var prev_y := 0.0
	var hist: Array = []
	for i in 120:
		p.input(1.0, 0.0)
		hist.append([p.x, p.z, null if p.deck == "" else snappedf(p.fy, 0.01)])
		var y := 0.0 if is_nan(p.floor_y()) else p.floor_y()
		worst = maxf(worst, absf(y - prev_y))
		prev_y = y
		if i % 4 == 3:
			var before := [p.x, p.z, p.fy]
			var h: Array = hist[i - 2]
			p.reconcile(i - 1, [h[0], h[1]], h[2], false)
			worst = maxf(worst, absf(before[0] - p.x) + absf(before[1] - p.z) + (absf(before[2] - p.fy) if p.deck != "" else 0.0))
	_check(p.deck == "plat" and worst < 0.1, "prediction up the ramp, reconciled every 4 ticks: no jump (worst %.3f)" % worst)
	var q := Predictor.new(col, SPEED, 12.0, 12.0)
	q.reconcile(0, [12.0, 12.0], 6.0, false)
	_check(q.deck == "plat" and absf(q.fy - 6.0) < 1e-9, "server fy 6 puts the predictor on the platform")
	for _i in 12:
		q.input(0.0, -1.0)
	_check(q.falling(), "predictor falls off the open edge")
	var ticks := 0
	while q.falling() and ticks < 100:
		q.input(0.0, 0.0, false)
		ticks += 1
	_check(not q.falling() and q.deck == "" and q.landed, "predictor lands (%d ticks)" % ticks)
	q.reconcile(q.ack, [q.x, q.z], null, false)
	_check(q.deck == "" and is_nan(q.floor_y()), "server fy null puts it back on the terrain")
	var f := Predictor.new(col, SPEED, 12.0, 8.0)
	f.reconcile(0, [12.0, 8.0], 5.0, true)
	_check(f.falling() and absf(f.fy - 5.0) < 1e-9, "server state fall continues as a fall")


func _camera_cut(decks: DeckMap) -> void:
	_check(decks.segment_blocked(15.0, 15.0, 4.5, 15.0, 15.0, 8.0, 0.4, 0.4), "arm through a deck is cut (from below)")
	_check(not decks.segment_blocked(15.0, 25.0, 4.5, 15.0, 30.0, 8.0, 0.4, 0.4), "arm beside the deck is free")
	_check(decks.segment_blocked(15.0, 15.0, 7.5, 15.0, 15.0, 5.0, 0.4, 0.4), "arm dipping through the floor from above is cut")
