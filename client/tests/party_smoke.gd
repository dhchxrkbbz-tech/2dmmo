extends SceneTree
## Live test: HAELION_URL=ws://127.0.0.1:17801 godot --headless --path client -s res://tests/party_smoke.gd
## Client A drives the party UI in a World; B..E are bare connections answering on the wire.

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _until(cond: Callable, sec: float = 4.0) -> bool:
	var deadline := Time.get_ticks_msec() + int(sec * 1000)
	while not cond.call() and Time.get_ticks_msec() < deadline:
		await create_timer(0.05).timeout
	return cond.call()


func _req(net: Node, t: String, d: Dictionary) -> Array:
	var box := []
	net.request(t, d, func(rt: String, rd: Dictionary) -> void: box.append([rt, rd]))
	await _until(func() -> bool: return not box.is_empty(), 5.0)
	return box[0] if not box.is_empty() else ["timeout", {}]


func _join(net: Node, cname: String) -> Dictionary:
	net.connect_to_server()
	await _until(func() -> bool: return net.is_ready())
	await _req(net, "register", {"user": "pa%d" % (randi() % 100000000), "pass": "secret123"})
	var r: Array = await _req(net, "char_create", {"name": cname, "class": "warrior"})
	var e: Array = await _req(net, "enter_world", {"char_id": int(r[1].char.id)})
	return {"enter": e[1], "char_id": int(r[1].char.id), "name": cname}


## A bare member: records party / invite messages.
func _bare(cname: String) -> Dictionary:
	var n: Node = load("res://net/net_client.gd").new()
	root.add_child(n)
	var j: Dictionary = await _join(n, cname)
	j["net"] = n
	j["party"] = PartyState.new()
	j.party.attach(n)
	j.party.my_char_id = j.char_id
	return j


func _run() -> void:
	root.size = Vector2i(1280, 720)
	var a: Node = root.get_node("Net")
	var tag := randi() % 100000
	var ja: Dictionary = await _join(a, "Pa%d" % tag)
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(ja.enter)
	world.net = a
	root.add_child(world)
	var names := ["Pb", "Pc", "Pd", "Pe"]
	var bs := []
	for n in names:
		bs.append(await _bare("%s%d" % [n, tag]))
	await _until(func() -> bool: return world.views.has(world.my_id))
	var party: PartyState = world.party
	var frames: PartyFrames = world.party_frames
	_check(not frames.visible, "no frames outside a party")
	_check(world.player_menu.entry_labels().has("Invite to party"), "PlayerMenu has the invite entry")

	var accepted := [0]
	for b in bs:
		b.party.invited.connect(func(pid: int, _from: String) -> void:
			b.net.send("party_accept", {"party": pid})
			accepted[0] += 1)
	world._menu_invite(-1, bs[0].name)
	_check(await _until(func() -> bool: return party.in_party() and party.members.size() == 2), "A invites B: both in the party")
	_check(party.is_leader() and frames.visible and frames.shown_names().size() == 2, "A is the leader, frames show 2 members")
	world._menu_invite(-1, bs[1].name)
	_check(await _until(func() -> bool: return party.members.size() == 3), "C joined")
	world._menu_invite(-1, bs[2].name)
	await create_timer(0.4).timeout
	_check(party.members.size() == 3 and world.hud.message_text() != "", "4th invite refused (party full), toast: '%s'" % world.hud.message_text())

	_check(await _until(func() -> bool: return party.member(bs[0].char_id).get("hp_max", 0) > 1), "member HP arrives")
	_check(await _until(func() -> bool: return world.minimap._snap.get("party", []).size() >= 1), "party members drawn on the minimap")

	var b_ent := -1
	for id in world._char_ids:
		if world._char_ids[id] == bs[0].char_id:
			b_ent = id
	_check(b_ent >= 0 and world.relation_of(b_ent) == "party", "EntState.char_id matches the party member: marked as party")
	_check(await _until(func() -> bool: return world.views[b_ent].mark_label() != null and world.views[b_ent].mark_label().modulate == PvpMarks.NAME_PARTY), "party member name plate is green")

	frames.kick(bs[1].char_id)
	_check(await _until(func() -> bool: return party.members.size() == 2 and not bs[1].party.in_party()), "kick removes C and tells C")
	world._menu_invite(-1, bs[1].name)
	_check(await _until(func() -> bool: return party.members.size() == 3), "C re-invited")
	frames.promote(bs[0].char_id)
	_check(await _until(func() -> bool: return party.leader == bs[0].char_id and not party.is_leader()), "promote hands leadership to B")
	_check(not frames._raid_btn.visible, "no raid button for a non-leader")
	bs[0].net.send("party_promote", {"char_id": ja.char_id})
	_check(await _until(func() -> bool: return party.is_leader()), "B promotes A back")

	frames.leave()
	_check(await _until(func() -> bool: return not party.in_party() and not frames.visible), "leave hides the frames")
	_check(bs[0].party.in_party() and bs[0].party.members.size() == 2, "the rest stay as a party of 2")
	bs[0].net.send("party_invite", {"name": ja.name})
	_check(await _until(func() -> bool: return world.party_prompt.visible), "invite shows the prompt")
	world.party_prompt.accept()
	_check(await _until(func() -> bool: return party.in_party() and party.members.size() == 3 and not world.party_prompt.visible), "accept via the prompt joins")
	bs[0].net.send("party_promote", {"char_id": ja.char_id})
	_check(await _until(func() -> bool: return party.is_leader()), "A leader again")

	frames.raid_convert()
	_check(await _until(func() -> bool: return party.raid and frames._title.text == "Raid"), "raid_convert: frames switch to raid mode")
	world._menu_invite(-1, bs[2].name)
	world._menu_invite(-1, bs[3].name)
	_check(await _until(func() -> bool: return party.members.size() == 5), "raid takes members 4 and 5")
	_check(frames.shown_names().size() == 5 and not frames._raid_btn.visible, "5 compact raid frames")
	_check(await _until(func() -> bool: return party.groups().has(1) and party.groups()[1].size() == 5), "all five in group 1")
	frames.leave()
	_check(await _until(func() -> bool: return not party.in_party()), "A leaves the raid")
	quit(1 if _fails > 0 else 0)
