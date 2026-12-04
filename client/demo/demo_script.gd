class_name DemoScript
extends RefCounted
## Loads and validates demo_script.json (V-009): region, start point, camera keypoints, player route, timeline.

const PATH := "res://demo/demo_script.json"
const ACTIONS := ["hud", "camera", "walk", "time", "weather", "shot", "end"]


## {"ok": bool, "err": String, "script": Dictionary}
static func parse(text: String) -> Dictionary:
	var j: Variant = JSON.parse_string(text)
	if not j is Dictionary:
		return {"ok": false, "err": "not a JSON object", "script": {}}
	for f in ["region", "start", "camera", "route", "timeline"]:
		if not j.has(f):
			return {"ok": false, "err": "missing '%s'" % f, "script": {}}
	if (j.camera as Array).size() < 2:
		return {"ok": false, "err": "camera needs at least 2 keys", "script": {}}
	for k in j.camera:
		if not (k is Dictionary and k.get("pos") is Array and (k.pos as Array).size() == 2):
			return {"ok": false, "err": "bad camera key", "script": {}}
	for e in j.timeline:
		if not (e is Dictionary and str(e.get("do", "")) in ACTIONS):
			return {"ok": false, "err": "bad timeline event %s" % str(e), "script": {}}
	return {"ok": true, "err": "", "script": j}


static func load_file(path: String = PATH) -> Dictionary:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return {"ok": false, "err": "cannot open %s" % path, "script": {}}
	return parse(f.get_as_text())
