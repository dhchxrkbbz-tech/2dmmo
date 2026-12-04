class_name MobWalk
extends RefCounted
## Test helper: a raw walker connection leaves haelion_city through the south gate and walks
## to the nearest skeleton spawn in greenvale (obeys the same collision as the server).

const LEGS := [[0.0, -36.0], [0.0, 62.0], [-22.0, 62.0]]  ## city gate, then the greenvale skeleton spawn (straight lines clear of trees)
const CITY_LEGS := 1


static func walk(walker: Node, enter: Dictionary, tree: SceneTree) -> void:
	var st := {"region": str(enter.region), "pos": enter.self.pos, "changed": false}
	walker.on("region_change", func(d: Dictionary) -> void:
		st.region = str(d.region)
		st.pos = d.self.pos
		st.changed = true)
	var shadow := Predictor.new(MoveStep.build(RegionData.load_region(st.region)), RegionData.player_speed(), float(st.pos[0]), float(st.pos[1]))
	for i in LEGS.size():
		var wp: Array = LEGS[i]
		var guard := 0
		while guard < 1200:
			guard += 1
			if st.changed:
				st.changed = false
				shadow.reset(MoveStep.build(RegionData.load_region(st.region)), float(st.pos[0]), float(st.pos[1]))
				if i < CITY_LEGS:
					break
			var d := Vector2(wp[0], wp[1]) - shadow.pos
			if d.length() < 1.0 and i >= CITY_LEGS:
				break
			d = d.normalized() if d.length() > 0.001 else Vector2.DOWN
			var inp := shadow.input(d.x, d.y)
			walker.send("input", {"seq": inp.seq, "move": [inp.mx, inp.mz], "yaw": 0.0, "act": null, "target": null})
			await tree.create_timer(0.05).timeout
