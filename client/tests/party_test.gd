extends SceneTree
## Unit test: party state and frames. godot --headless --path client -s res://tests/party_test.gd

var _fails := 0


class FakeNet:
	extends Node
	var log := []

	func request_errors(t: String, d: Dictionary, _cb: Callable, _ttl: int = 0) -> void:
		log.append([t, d])


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _m(cid: int, cname: String, extra: Dictionary = {}) -> Dictionary:
	var m := {"char_id": cid, "name": cname, "class": "warrior", "level": 5, "online": true, "hp": 80, "hp_max": 100, "region": "greenvale"}
	m.merge(extra, true)
	return m


func _run() -> void:
	var p := PartyState.new()
	p.my_char_id = 1
	var changes := [0]
	var updates := [0]
	var invites := []
	p.changed.connect(func() -> void: changes[0] += 1)
	p.updated.connect(func() -> void: updates[0] += 1)
	p.invited.connect(func(party: int, from: String) -> void: invites.append([party, from]))
	_check(not p.in_party() and not p.is_leader(), "starts outside a party")
	p.on_invite({"party": 4, "from": "Ann"})
	_check(invites == [[4, "Ann"]] and p.invite.party == 4 and not p.invite_expired(), "invite stored and announced")
	p.invite["expires_ms"] = Time.get_ticks_msec() - 1
	_check(p.invite_expired(), "invite expires")
	p.apply_party({"id": 4.0, "leader": 1.0, "members": [_m(1, "Me", {"pos": [1.5, 2.0]}), _m(2, "Bob", {"online": false})]})
	_check(p.in_party() and p.id == 4 and p.is_leader() and p.invite.is_empty() and changes[0] == 1, "joining clears the matching invite; float ids cast")
	_check(p.is_member(2) and p.is_member_name("bob") and not p.is_member(9) and not p.is_member_name("Zed"), "membership lookups")
	p.apply_update({"id": 4, "members": [{"char_id": 2, "hp": 30, "hp_max": 100, "region": "ember_wastes", "pos": [10.0, -4.0]}, {"char_id": 1, "hp": 90, "hp_max": 100, "region": "greenvale"}]})
	_check(updates[0] == 1 and p.member(2).hp == 30 and p.member(2).pos == Vector2(10, -4) and not p.member(1).has("pos"), "update merges hp and drops a missing pos")
	_check(is_equal_approx(PartyState.hp_fraction(p.member(2)), 0.3), "hp fraction")
	p.apply_update({"id": 99, "members": [{"char_id": 2, "hp": 1, "hp_max": 100, "region": "x"}]})
	_check(p.member(2).hp == 30, "update for another party ignored")
	_check(p.positions() == [Vector2(10, -4)] and p.positions([2]).is_empty(), "positions skip me and known entities")

	var net := FakeNet.new()
	root.add_child(net)
	var f := PartyFrames.new()
	root.add_child(f)
	f.setup(p, net)
	var errs := []
	f.toast = func(t: String) -> void: errs.append(t)
	p.apply_party({"id": 4, "leader": 1, "members": [_m(1, "Me"), _m(2, "Bob", {"online": false}), _m(3, "Cy", {"class": "cleric"})]})
	_check(f.visible and f.shown_names() == ["Me", "Bob", "Cy"], "frames shown in server order")
	_check(f._raid_btn.visible, "leader sees the raid button")
	f.kick(2)
	f.promote(3)
	f.raid_convert()
	f.leave()
	_check(net.log == [["party_kick", {"char_id": 2}], ["party_promote", {"char_id": 3}], ["raid_convert", {}], ["party_leave", {}]], "leader actions send the right messages")
	f._frame_input(_click(MOUSE_BUTTON_RIGHT), 2, "Bob")
	_check(f.menu.is_open() and f.menu.entry_labels().size() == 2, "RMB on a frame opens Promote / Kick for the leader")
	f.menu.close()
	f._frame_input(_click(MOUSE_BUTTON_RIGHT), 1, "Me")
	_check(not f.menu.is_open(), "no menu on myself")
	_check(PartyFrames.class_color("cleric") != PartyFrames.class_color("warrior") and PartyFrames.class_color("?") == PartyFrames.DEFAULT_COLOR, "class colours")

	p.apply_party({"id": 4, "leader": 3, "members": [_m(1, "Me"), _m(2, "Bob"), _m(3, "Cy")]})
	_check(not f._raid_btn.visible, "no raid button for a plain member")
	f._frame_input(_click(MOUSE_BUTTON_RIGHT), 2, "Bob")
	_check(not f.menu.is_open(), "no leader menu for a plain member")

	var members := []
	for i in 10:
		members.append(_m(i + 1, "P%d" % (i + 1), {"group": 1 if i < 5 else 2}))
	p.apply_party({"id": 4, "leader": 1, "raid": true, "members": members})
	_check(f._body.get_child_count() == 2 and f._body.get_child(0).get_child_count() == 5 and f._body.get_child(1).get_child_count() == 5, "raid: two columns of five frames")
	_check(f._title.text == "Raid" and not f._raid_btn.visible, "raid title, convert button hidden")
	p.apply_party({"id": null})
	_check(not f.visible and not p.in_party(), "leaving hides the frames")

	var prompt := PartyInvitePrompt.new()
	root.add_child(prompt)
	prompt.setup(p, net)
	p.on_invite({"party": 7, "from": "Dee"})
	_check(prompt.visible, "invite shows the prompt")
	net.log.clear()
	prompt.accept()
	_check(net.log == [["party_accept", {"party": 7}]] and not prompt.visible and p.invite.is_empty(), "accept answers and hides")
	p.on_invite({"party": 8, "from": "Eve"})
	prompt.decline()
	_check(net.log[-1] == ["party_decline", {"party": 8}], "decline answers")

	_check(MapModel.dot_color("party") != MapModel.dot_color("player") and MapModel.dot_color("hostile") != MapModel.dot_color("mob"), "party and hostile map colours")
	quit(1 if _fails > 0 else 0)


func _click(button: int) -> InputEventMouseButton:
	var e := InputEventMouseButton.new()
	e.pressed = true
	e.button_index = button
	return e
