class_name World
extends Node3D
## In-world scene: level, isometric camera, WASD + mouse aim, prediction/reconciliation of
## the own player, interpolation of everything else (D-06).

const INPUT_DT := 0.05
const BODY_TURN_RATE := 18.0
const MAX_CATCHUP := 2
const SNAP_DIST := 3.0
const BLINK_HIDE_S := 0.12
const DUST_BURST := {"amount": 10, "life": 0.5, "size": 0.5, "speed": 1.6, "dir": Vector3.UP, "spread": 80.0, "gravity": Vector3(0, -1.0, 0),
	"color": Color(0.7, 0.62, 0.5, 0.6), "end_color": Color(0.7, 0.62, 0.5), "additive": false, "sphere": 0.3}
const BLINK_BURST := {"amount": 24, "life": 0.45, "size": 0.35, "speed": 3.0, "dir": Vector3.UP, "spread": 180.0,
	"color": Color(0.6, 0.85, 1.0, 0.9), "end_color": Color(0.5, 0.4, 1.0), "sphere": 0.4}
const SMOOTH_RATE := 25.0
const FAR_ANIM_DIST := 16.0

var enter_data: Dictionary = {}
var predictor: Predictor
var my_id := 0
var views := {}  ## entity id -> EntityView
var loots := {}  ## loot entity id -> LootView
const S050_INPUT := true  ## server accepts `jump` / `dodge_dir` (S-050, 6b616f5): Space jumps; false = legacy Space dodge
var camera: ThirdCamera
var crosshair: Crosshair
var aim_preview := AimPreview.new()
var _focused := true  ## window focus as last seen (a launch without focus never captured the mouse)
var mouse_look := true  ## Tab: captured mouse orbits the camera; off = free cursor for menus
var _dtap := DoubleTap.new()
var _dodge_dir: Variant = null  ## Vector2 world direction of a double-tap dodge awaiting its input
var _jump_count := 0  ## key presses of Space (S050_INPUT), a new value per press, repeated on every input
var _projs := {}  ## proj id -> ProjectileFx
var _proj_src := {}  ## proj id -> caster entity id
var _last_ab := {}  ## caster id -> last cast ability key (projectile strength)
var jump_arc := JumpArc.new()  ## predicted own jump height above the terrain
var sky: SkyRig
var occluders := OccluderFade.new()
var prop_physics := PropPhysics.new()
var _was_dodge := false
var stamina := Stamina.new()
var sprint_override := false  ## demo/smoke: act as if Shift is held
var _sprinting := false
var _blink_t := -9.0  ## clock of the last predicted own blink
var _blink_from := Vector3.ZERO
var weather_fx: WeatherFx
var net: Node  ## connection; defaults to the Net autoload
var combat: CombatState
var actions := ActionBuffer.new()
var hud: Hud
var move_override := Vector2.INF  ## demo: scripted ground move direction (INF = keyboard)
var cam_free := false  ## demo: someone else places the camera
var state := PlayerState.new()
var char_panel: CharacterPanel
var inventory_panel: InventoryPanel
var npc_panel: NpcWindow
var craft_panel: CraftPanel
var quests: QuestState
var quest_log: QuestLog
var quest_tracker: QuestTracker
var teleport_panel: TeleportPanel
var minimap: Minimap
var chat_box: ChatBox
var friends_panel: FriendsPanel
var trade_window: TradeWindow
var trade_prompt: TradePrompt
var player_menu: PlayerMenu
var settings_menu: SettingsMenu
var help_panel: HelpPanel
var tip_card: TipCard
var party := PartyState.new()
var party_frames: PartyFrames
var party_prompt: PartyInvitePrompt
var arena := ArenaState.new()
var arena_panel: ArenaPanel
var arena_overlay: ArenaOverlay
var _talk_id := -1
var _last_gold := -1  ## gold after the previous change; -1 until the first inventory sync
var _players := {}  ## entity id -> true for other players (RMB menu hover)
var _names := {}  ## entity id -> character name (EntState.name of players)
var _char_ids := {}  ## entity id -> character id (EntState.char_id of players)
const RING_MAX_RADIUS := 150.0  ## larger explore zones are shown on the map only
var _pvp := {}  ## entity id -> bool from the `pvp` delta (absent = false); true for PvP-flagged players

var _region := {}
var _quest_shapes := {}  ## area zone id -> {pos, radius} of the current region's terrain map
var zone_state := ZoneState.new()
var _held_snaps := SnapBuffer.new()
var boss_state := BossState.new()
var boss_bar: BossBar
var dungeon_state := DungeonState.new()
var dungeon_panel: DungeonPanel
var _telegraphs: Array = []
var raid_state := RaidState.new()
var _mark_fx: Array = []
var _teams := {}  ## entity id -> arena team
var _level: Node3D
var _terrain: TerrainData  ## null in regions without a terrain map
var _terrain_world: TerrainWorld
var environment := EnvironmentState.new()
var _interp := {}  ## entity id -> EntityInterp
var _acc := 0.0
var _clock := 0.0
var _yaw := 0.0  ## aim direction (cursor)
var _facing := FacingRule.from_balance(RegionData.read_json("res://data/balance.json"))
var _my_state := "idle"
var _last_move := Vector2.ZERO
var _server_pos: Variant = null
var _vis_pos := Vector2.ZERO
var _aim_point: Variant = null  ## mouse ground point (Vector2), null before the first aim
var _dodge_lock := 0  ## inputs left in the local dodge window: no attack/cast is sent and the roll stays on screen
var _lock_inputs := 0  ## inputs the server will drop (dodge/cast lock) that were not yet seen in a snapshot
var _server_tick := 0
var _tick_clock := 0.0
var _own_hp := 0
var _own_hp_max := 1
var _level_seen := 0
var _loot_pos := {}  ## loot entity id -> Vector2
var _npc_pos := {}  ## npc entity id -> Vector2
var _quest_marks: Node3D
var _hover_loot := -1
var _suppress_attack := false  ## LMB was spent on a loot click; no auto-attack until released
var _pickup_ms := -ERROR_WINDOW_MS

const ERROR_WINDOW_MS := 1500
const NPC_LEAVE_MARGIN := 1.5
const PLAYER_HOVER_RADIUS := 1.2


func setup(data: Dictionary) -> void:
	enter_data = data


func _ready() -> void:
	if net == null:
		net = get_node("/root/Net")
	var region := RegionData.load_region(str(enter_data.get("region", "")))
	if region.is_empty():
		push_error("World: region data missing for '%s' (run client/sync_data.bat)" % enter_data.get("region", "?"))
		return
	my_id = int(enter_data.you)
	var me: Dictionary = enter_data.get("self", {})
	var start: Array = region.spawn
	if me.has("pos"):
		start = me.pos
	_yaw = float(me.get("yaw", 0.0))
	predictor = Predictor.new(MoveStep.build(region), RegionData.player_speed(), float(start[0]), float(start[1]))
	_server_tick = int(enter_data.get("tick", 0))
	_own_hp = int(me.get("hp", 0))
	_own_hp_max = int(me.get("hp_max", 1))
	stamina = Stamina.from_balance(GameData.balance())
	jump_arc = JumpArc.from_balance(GameData.balance())
	stamina.apply(me)
	combat = CombatState.new(me.get("abilities", []), GameData.abilities(), GameData.balance())
	_add_lighting()
	get_viewport().mesh_lod_threshold = LevelBuilder.MESH_LOD_THRESHOLD
	camera = ThirdCamera.new()
	add_child(camera)
	camera.current = true
	camera.ground_fn = func(p: Vector2) -> float: return float(EntityView.ground_fn.call(p)) if EntityView.ground_fn.is_valid() else 0.0
	_set_region(region, start)
	hud = Hud.new()
	add_child(hud)
	hud.setup(combat)
	add_child(aim_preview)
	crosshair = Crosshair.new()
	hud.add_child(crosshair)
	char_panel = CharacterPanel.new()
	hud.add_child(char_panel)
	char_panel.setup(state, net)
	inventory_panel = InventoryPanel.new()
	hud.add_child(inventory_panel)
	inventory_panel.setup(state, net)
	quests = QuestState.new()
	npc_panel = NpcWindow.new()
	hud.add_child(npc_panel)
	npc_panel.setup(state, net, quests)
	craft_panel = CraftPanel.new()
	npc_panel.craft_page().add_child(craft_panel)
	craft_panel.setup(state, net, npc_panel.show_message)
	npc_panel.craft_hook = craft_panel.show_recipes
	npc_panel.refresh_requested.connect(func() -> void: talk(npc_panel.npc_id))
	quest_log = QuestLog.new()
	hud.add_child(quest_log)
	quest_log.setup(quests, net)
	quest_tracker = QuestTracker.new()
	hud.add_child(quest_tracker)
	quest_tracker.setup(quests)
	_quest_marks = Node3D.new()
	add_child(_quest_marks)
	quests.changed.connect(_refresh_quest_world)
	inventory_panel.pick_hook = npc_panel.pick
	teleport_panel = TeleportPanel.new()
	hud.add_child(teleport_panel)
	teleport_panel.setup(state, net)
	teleport_panel.failed.connect(hud.show_message)
	minimap = Minimap.new()
	hud.add_child(minimap)
	minimap.setup_mini()
	_set_map_region()
	state.waypoint_discovered.connect(func(id: String) -> void: hud.show_message("Waypoint discovered: %s" % Travel.pretty(id)))
	chat_box = ChatBox.new()
	hud.add_child(chat_box)
	chat_box.setup(state, net, hud.show_message)
	chat_box.set_identity(str(me.get("name", "")), int(me.get("id", -1)))
	chat_box.chat.line_added.connect(_on_chat_line)
	friends_panel = FriendsPanel.new()
	hud.add_child(friends_panel)
	friends_panel.setup(state, net)
	friends_panel.friends.request_received.connect(func(n: String) -> void: hud.show_message("%s sent you a friend request (O)" % n))
	friends_panel.friends.became_friend.connect(func(n: String) -> void: hud.show_message("%s is now your friend" % n))
	trade_window = TradeWindow.new()
	hud.add_child(trade_window)
	trade_window.setup(state, net)
	trade_window.toast = hud.show_message
	trade_prompt = TradePrompt.new()
	hud.add_child(trade_prompt)
	trade_prompt.setup(net, trade_window.trade)
	trade_prompt.toast = hud.show_message
	settings_menu = SettingsMenu.new()
	hud.add_child(settings_menu)
	settings_menu.setup(state, net)
	help_panel = HelpPanel.new()
	hud.add_child(help_panel)
	help_panel.setup()
	tip_card = TipCard.new()
	hud.add_child(tip_card)
	tip_card.setup(GameData.tips(), int(me.get("id", -1)))
	party.changed.connect(func() -> void:
		if party.in_party():
			tip_card.trigger("first_party"))
	player_menu = PlayerMenu.new()
	hud.add_child(player_menu)
	player_menu.add_entry("Trade", _menu_trade)
	player_menu.add_entry("Add friend", func(_e: int, n: String) -> void: friends_panel.add_by_name(n))
	player_menu.add_entry("Whisper", func(_e: int, n: String) -> void: chat_box.focus_input("/w %s " % n))
	player_menu.add_entry("Invite to party", _menu_invite)
	party.my_char_id = int(me.get("id", -1))
	party_frames = PartyFrames.new()
	hud.add_child(party_frames)
	party_frames.setup(party, net)
	party_frames.toast = hud.show_message
	party_prompt = PartyInvitePrompt.new()
	hud.add_child(party_prompt)
	party_prompt.setup(party, net)
	party_prompt.toast = hud.show_message
	party.attach(net)
	friends_panel.whisper_hook = func(n: String) -> void: chat_box.focus_input("/w %s " % n)
	friends_panel.trade_hook = trade_window.request_trade
	chat_box.name_click = func(n: String, cid: int, at: Vector2) -> void: player_menu.open(-1, n, at, cid)
	state.xp_changed.connect(_refresh_xp)
	state.enhance_done.connect(_on_enhance_done)
	state.craft_done.connect(func(_r: String, _u: Array) -> void: Sfx.play("craft"))
	state.gold_changed.connect(_on_gold_changed)
	state.level_changed.connect(_on_level_changed)
	state.level_changed.connect(func(_l: int) -> void: _refresh_quest_world())
	state.attach(net)
	quests.attach(net)
	state.apply_enter(enter_data)
	_banner_for_region(region, str(enter_data.get("instance", "")))
	tip_card.trigger("first_login")
	boss_bar = BossBar.new()
	hud.add_child(boss_bar)
	dungeon_panel = DungeonPanel.new()
	hud.add_child(dungeon_panel)
	dungeon_panel.enter_pressed.connect(_dungeon_enter)
	dungeon_panel.leave_pressed.connect(_dungeon_leave)
	raid_state.apply_lockouts(enter_data.get("self", {}).get("lockouts", []))
	dungeon_state.set_instance(str(enter_data.get("instance", "")))
	arena_panel = ArenaPanel.new()
	hud.add_child(arena_panel)
	arena_panel.setup(arena, net)
	arena_panel.toast = hud.show_message
	arena_overlay = ArenaOverlay.new()
	hud.add_child(arena_overlay)
	arena_overlay.setup(arena, net, now_tick)
	arena_overlay.toast = hud.show_message
	arena.apply_enter(enter_data)
	arena.attach(net)
	net.on("snap", _on_snap)
	net.on("ev", _on_ev)
	net.on("error", _on_error)
	net.on("region_change", _on_region_change)
	environment.attach(net)
	net.on("world_time", sky.on_world_time)
	net.on("weather", sky.weather.on_weather)
	net.on("npc_dialog", _on_npc_dialog)


func _exit_tree() -> void:
	state.detach()
	quests.detach()
	party.detach()
	arena.detach()
	net.off("snap", _on_snap)
	net.off("ev", _on_ev)
	net.off("error", _on_error)
	net.off("region_change", _on_region_change)
	environment.detach()
	net.off("world_time", sky.on_world_time)
	net.off("weather", sky.weather.on_weather)
	net.off("npc_dialog", _on_npc_dialog)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		if camera != null and not cam_free and (Input.mouse_mode == Input.MOUSE_MODE_CAPTURED or (event.button_mask & MOUSE_BUTTON_MASK_MIDDLE) != 0):
			camera.rotate_by(event.relative.x, event.relative.y)
	elif event is InputEventMouseButton and event.pressed:
		if mouse_look and not cam_free and not _menu_open() and DisplayServer.get_name() != "headless" and Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
			_focused = true
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
			get_viewport().set_input_as_handled()
			return
		get_viewport().gui_release_focus()
		player_menu.close()
		party_frames.menu.close()
		match event.button_index:
			MOUSE_BUTTON_WHEEL_UP:
				if camera != null:
					camera.zoom(-1)
			MOUSE_BUTTON_WHEEL_DOWN:
				if camera != null:
					camera.zoom(1)
			MOUSE_BUTTON_LEFT:
				if not click_pickup() and not click_npc():
					press_act("attack")
			MOUSE_BUTTON_RIGHT:
				if not click_player(event.position):
					press_act("ab1")
	elif event is InputEventKey and event.pressed and not event.echo:
		_tap_dodge(event.physical_keycode)
		match event.physical_keycode:
			KEY_TAB:
				mouse_look = not mouse_look
			KEY_Q:
				press_act("ab2")
			KEY_E:
				press_act("ab3")
			KEY_R:
				press_act("ab4")
			KEY_F:
				press_act("ab5")
			KEY_SPACE:
				if S050_INPUT:
					_press_jump()
				else:
					press_act("dodge")
			KEY_C:
				char_panel.toggle()
			KEY_I:
				inventory_panel.toggle()
			KEY_L:
				quest_log.toggle()
			KEY_M:
				teleport_panel.toggle()
			KEY_Z:
				pickup_nearest()
			KEY_T:
				talk_nearest()
			KEY_ESCAPE:
				_escape()
			KEY_O:
				friends_panel.toggle()
			KEY_F1:
				help_panel.toggle()
			KEY_G:
				dungeon_panel.press()
			KEY_K:
				arena_panel.toggle()
			KEY_ENTER, KEY_KP_ENTER:
				chat_box.toggle()


## Space: a new `jump` counter value per press; the arc is predicted when the server will not drop the press.
func _press_jump() -> void:
	_jump_count += 1
	if _my_state in ["dead", "cast", "dodge", "stun"] or _dodge_lock > 0 or not jump_arc.ready(_clock) or not stamina.can_jump(jump_arc.stamina_cost):
		return
	jump_arc.begin(_clock)
	stamina.spend_jump(jump_arc.stamina_cost)


## Double-tapping W/A/S/D dodges toward that camera-relative direction.
func _tap_dodge(key: int) -> void:
	var local := Vector2.ZERO
	match key:
		KEY_W:
			local = Vector2(1, 0)
		KEY_S:
			local = Vector2(-1, 0)
		KEY_D:
			local = Vector2(0, 1)
		KEY_A:
			local = Vector2(0, -1)
		_:
			_dtap.reset()
			return
	if _dtap.press(key, _clock) and move_override == Vector2.INF:
		var axes := camera.axes()
		_dodge_dir = (axes[0] * local.x + axes[1] * local.y).normalized()
		press_act("dodge")


## Buffers an action for the next input unless it is certain to be ignored (dead, on cooldown).
func press_act(act: String) -> void:
	if _my_state != "dead" and combat.act_ready(act, now_tick()):
		if act == "dodge":
			tip_card.trigger("first_dodge")
		actions.press(act)


## Loot id under the mouse ground point, or -1.
func hovered_loot() -> int:
	return -1 if _aim_point == null else LootPick.hover_id(_loot_pos, _aim_point)


## LMB on loot sends a pickup instead of an attack. Returns true when the click was consumed.
func click_pickup() -> bool:
	var id := hovered_loot()
	if id < 0:
		return false
	_suppress_attack = true
	pickup(id)
	return true


## Esc closes the top-most open panel; with nothing open it opens the settings menu.
func _escape() -> void:
	if player_menu.is_open():
		player_menu.close()
	elif party_frames.menu.is_open():
		party_frames.menu.close()
	elif trade_window.is_open():
		trade_window.cancel()
	elif help_panel.visible:
		help_panel.toggle()
	elif settings_menu.is_open():
		settings_menu.close()
	elif npc_panel.is_open():
		npc_panel.close()
	else:
		for p in [teleport_panel, quest_log, inventory_panel, char_panel, friends_panel, arena_panel]:
			if p.visible:
				p.visible = false
				return
		settings_menu.toggle()


## Other-player entity id under the mouse ground point, or -1.
func hovered_player() -> int:
	if _aim_point == null:
		return -1
	var pos := {}
	for id in _players:
		if views.has(id):
			pos[id] = Vector2(views[id].position.x, views[id].position.z)
	return LootPick.hover_id(pos, _aim_point, PLAYER_HOVER_RADIUS)


## RMB on a player opens the shared player menu instead of casting.
func click_player(at: Vector2) -> bool:
	var id := hovered_player()
	if id < 0:
		return false
	var pname: String = _names.get(id, "")
	player_menu.open(id, pname, at, int(_char_ids.get(id, _char_id_of(pname))))
	return true


## Fallback for a missing EntState.char_id: the character id of a named player from the friends list or the chat log, or -1.
func _char_id_of(pname: String) -> int:
	if pname == "":
		return -1
	var f := friends_panel.friends.find_by_name(pname)
	return int(f.char_id) if not f.is_empty() else chat_box.chat.char_id_of(pname)


func _menu_trade(_entity: int, pname: String, char_id: int) -> void:
	if char_id < 0:
		char_id = _char_id_of(pname)
	if char_id < 0:
		hud.show_message("Cannot trade with %s yet: add them as a friend or wait until they chat." % pname)
		return
	trade_window.request_trade(char_id)


func _menu_invite(_entity: int, pname: String) -> void:
	if pname == "":
		hud.show_message("Cannot invite: this player's name is not known yet.")
		return
	net.request_errors("party_invite", {"name": pname}, func(e: Dictionary) -> void:
		var code := str(e.get("code", ""))
		hud.show_message(PartyFrames.ERRORS.get(code, ErrorText.readable(code, str(e.get("msg", ""))))))
	hud.show_message("Invited %s to the party." % pname)


## Z: picks up the nearest loot within pickup range.
func pickup_nearest() -> void:
	var id := LootPick.nearest_in_range(_loot_pos, predictor.pos, LootPick.pickup_range())
	if id >= 0:
		pickup(id)


func pickup(id: int) -> void:
	_pickup_ms = Time.get_ticks_msec()
	net.send("pickup", {"id": id})


## NPC entity id under the mouse ground point, or -1.
func hovered_npc() -> int:
	return -1 if _aim_point == null else NpcDialog.hover_id(_npc_pos, _aim_point)


## LMB on an NPC opens its dialog instead of attacking. Returns true when the click was consumed.
func click_npc() -> bool:
	var id := hovered_npc()
	if id < 0:
		return false
	_suppress_attack = true
	talk(id)
	return true


## T: talks to the nearest NPC within its interaction radius.
func talk_nearest() -> void:
	var best := -1
	var best_d := INF
	for id in _npc_pos:
		var d: float = (_npc_pos[id] as Vector2).distance_to(predictor.pos)
		if d <= NpcDialog.radius_of(views[id].proto) and d < best_d:
			best_d = d
			best = id
	if best >= 0:
		talk(best)


func talk(id: int) -> void:
	net.request_errors("npc_interact", {"id": id}, func(e: Dictionary) -> void:
		hud.show_message(ErrorText.readable(str(e.get("code", "")), str(e.get("msg", "")))))


## Aims at a ground point (the mouse does this every frame in a windowed run).
func set_aim(point: Vector2) -> void:
	_aim_point = point
	var d := point - predictor.pos
	if d.length() > 0.05:
		_yaw = atan2(d.x, d.y)


## Estimated current server tick.
func now_tick() -> float:
	return float(_server_tick) + (_clock - _tick_clock) * CombatState.TICK_RATE


func _process(delta: float) -> void:
	if predictor == null or hud.is_loading():
		return
	_clock += delta
	_update_mouse_mode()
	_update_aim()
	_update_aim_preview()
	_acc += delta
	var sent := 0
	while _acc >= INPUT_DT:
		_acc -= INPUT_DT
		if sent < MAX_CATCHUP:
			_send_input()
			sent += 1
	weather_fx.follow(Vector3(_vis_pos.x, float(EntityView.ground_fn.call(_vis_pos)) if EntityView.ground_fn.is_valid() else 0.0, _vis_pos.y))
	_update_views(delta)
	_refresh_marks()
	hud.refresh(now_tick(), _own_hp, _own_hp_max, _my_state == "dead")
	hud.set_stamina(stamina.fraction(), _sprinting, delta)
	_update_telegraphs()
	_update_boss()
	_update_raid()
	dungeon_panel.refresh(DungeonState.nearby(str(_region.get("id", "")), _vis_pos), dungeon_state, _clock, party, raid_state, Time.get_unix_time_from_system())
	hud.set_zone(zone_state.label(), zone_state.pvp_on)
	_update_maps()
	_close_far_npc_panel()
	_sync_talk()


func _set_map_region() -> void:
	minimap.set_region(_region)
	teleport_panel.map.set_region(_region)


func _update_maps() -> void:
	var players := []
	var mobs := []
	var npcs := []
	var party_pos := []
	var hostile := []
	var seen := []
	for id in views:
		if id == my_id:
			continue
		var at := Vector2(views[id].position.x, views[id].position.z)
		if _npc_pos.has(id):
			npcs.append({"pos": at, "marker": views[id].marker})
		elif _players.has(id):
			if party.is_member(int(_char_ids.get(id, -1))):
				party_pos.append(at)
				seen.append(int(_char_ids[id]))
			elif relation_of(id) == "foe":
				hostile.append(at)
			else:
				players.append(at)
		elif views[id].state != "dead":
			mobs.append(at)
	party_pos.append_array(party.positions(seen))
	var snap := {"me": _vis_pos, "yaw": _facing.body_yaw, "players": players, "party": party_pos, "hostile": hostile, "mobs": mobs, "npcs": npcs,
		"objectives": quests.objective_points(_quest_shapes)}
	minimap.set_dynamic(snap, state.waypoints)
	teleport_panel.map.set_dynamic(snap, state.waypoints)


func _sync_talk() -> void:
	var want := npc_panel.npc_id if npc_panel.is_open() else -1
	if want == _talk_id:
		return
	if views.has(_talk_id):
		views[_talk_id].set_talking(false)
	_talk_id = want
	if views.has(want):
		views[want].set_talking(true)


func _close_far_npc_panel() -> void:
	if not npc_panel.is_open():
		return
	var id := npc_panel.npc_id
	if not _npc_pos.has(id) or (_npc_pos[id] as Vector2).distance_to(predictor.pos) > NpcDialog.radius_of(views[id].proto) + NPC_LEAVE_MARGIN:
		npc_panel.close()


func _send_input() -> void:
	var m := _read_move()
	var dodge_dir: Variant = _dodge_dir
	_dodge_dir = null
	if not Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT):
		_suppress_attack = false
	var strafe := (Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT) or (Input.mouse_mode == Input.MOUSE_MODE_CAPTURED and Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT))) and _my_state != "dead"
	var held := "attack" if strafe and not _suppress_attack and combat.act_ready("attack", 0.0) else ""
	var act := actions.take(held)
	if act != "" and (_my_state == "dead" or not combat.act_ready(act, now_tick())):
		act = ""
	if _my_state == "dodge" or _dodge_lock > 0:
		act = "" if act != "dodge" else act
	if act == "dodge" and not stamina.can_dodge():
		act = ""
	if act == "dodge" and dodge_dir != null:
		m = dodge_dir
	if FacingRule.blocked_in(_my_state, act):
		act = ""
	if _dodge_lock > 0:
		_dodge_lock -= 1
	if act == "dodge":
		_dodge_lock = combat.lock_ticks("dodge")
	var locked := _lock_inputs > 0 or _my_state in ["dead", "cast", "dodge"] or act == "dodge"
	if _lock_inputs > 0:
		_lock_inputs -= 1
	var can_move := not locked
	var wants_sprint := (sprint_override or (Input.is_physical_key_pressed(KEY_SHIFT) and not get_viewport().gui_get_focus_owner() is LineEdit)) and m.length() > 0.01
	_sprinting = wants_sprint and can_move and _my_state != "swim" and not _facing.slowed() and stamina.can_sprint()
	var r := predictor.input(m.x, m.y, can_move, _facing.speed_mult(_my_state) * _facing.move_mult() * (stamina.sprint_mult if _sprinting else 1.0))
	_last_move = Vector2(r.mx, r.mz)
	stamina.tick(INPUT_DT, _sprinting)
	if act == "dodge":
		stamina.spend_dodge()
		if _own_dodge_style() == "blink":
			_predict_blink(m)
	var target: Variant = null
	if _aim_point != null:
		target = [snappedf(_aim_point.x, 0.01), snappedf(_aim_point.y, 0.01)]
	if act != "":
		_lock_inputs = maxi(_lock_inputs, combat.lock_ticks(act) - (1 if act == "dodge" else 0))
	if not locked:
		var act_yaw := _yaw
		if target != null:
			var td := Vector2(target[0], target[1]) - predictor.pos
			if td.length() > 0.05:
				act_yaw = atan2(td.x, td.y)
		var starts := act != "" and act != "dodge" and _my_state != "swim" and zone_state.kind != "safe" and not (zone_state.kind == "pvp" and not zone_state.pvp_on)
		_facing.step(Vector2(r.mx, r.mz), strafe, starts, _yaw, act_yaw, _act_move_mult(act) if starts else -1.0)
	var msg := {"seq": r.seq, "move": [r.mx, r.mz], "yaw": _yaw, "act": null if act == "" else act, "target": target, "strafe": strafe, "sprint": _sprinting}
	if S050_INPUT:
		msg["jump"] = _jump_count
		if act == "dodge" and dodge_dir != null:
			msg["dodge_dir"] = [snappedf(dodge_dir.x, 0.001), snappedf(dodge_dir.y, 0.001)]
	net.send("input", msg)


## Movement factor of the attack slow window for an act: the ability's / basic attack's `move_mult`, else -1 (balance default).
func _act_move_mult(act: String) -> float:
	var spec: Dictionary
	if act == "attack":
		spec = GameData.classes().get(str(views[my_id].proto) if views.has(my_id) else "", {}).get("basic_attack", {})
	else:
		spec = GameData.abilities().get(combat.ability_id(act), {})
	return float(spec.get("move_mult", -1.0))


func _own_dodge_style() -> String:
	return str(GameData.classes().get(str(views[my_id].proto) if views.has(my_id) else "", {}).get("dodge_style", "roll"))


## Blink: the 6 m jump along the move direction (facing when standing), clamped by the known walkability.
func _predict_blink(m: Vector2) -> void:
	var dir := m if m.length() > 0.05 else Vector2(sin(_yaw), cos(_yaw))
	_blink_from = views[my_id].position
	_blink_t = _clock
	predictor.blink(dir.x, dir.y, float(GameData.balance().get("dodge", {}).get("blink_distance_m", 6.0)))


func _read_move() -> Vector2:
	if move_override != Vector2.INF:
		return move_override
	if get_viewport().gui_get_focus_owner() is LineEdit:
		return Vector2.ZERO
	var fwd := float(Input.is_physical_key_pressed(KEY_W)) - float(Input.is_physical_key_pressed(KEY_S))
	var right := float(Input.is_physical_key_pressed(KEY_D)) - float(Input.is_physical_key_pressed(KEY_A))
	var axes := camera.axes() if camera != null else ThirdCamera.ground_axes()
	var m: Vector2 = axes[0] * fwd + axes[1] * right
	return m.normalized() if m.length() > 1.0 else m


## Aim comes from the crosshair (S-051): `target` is the entity under it, else the ground hit, else null (sky / out
## of range); `yaw` is the camera heading.
func _update_aim() -> void:
	if camera == null or DisplayServer.get_name() == "headless":
		return
	var ray := camera.aim_ray()
	if Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
		var mp := get_viewport().get_mouse_position()
		ray = [camera.project_ray_origin(mp), camera.project_ray_normal(mp)]
	var ents := {}
	for id in views:
		if id != my_id and not loots.has(id):
			ents[id] = views[id].position
	var ent: Variant = ThirdCamera.aim_entity(ray[0], ray[1], ents)
	if ent != null:
		_aim_point = ent[1]
	else:
		var hit: Variant = ThirdCamera.aim_hit(ray[0], ray[1], camera.ground_fn)
		_aim_point = null if hit == null else Vector2(hit.x, hit.z)
	_yaw = camera.yaw
	if Input.mouse_mode != Input.MOUSE_MODE_CAPTURED and _aim_point != null:
		var d: Vector2 = _aim_point - predictor.pos
		if d.length() > 0.75:
			_yaw = atan2(d.x, d.y)


const HELD_ABILITY_KEYS := {KEY_Q: "ab2", KEY_E: "ab3", KEY_R: "ab4", KEY_F: "ab5"}


## Ground preview of the own attack: a ground circle at the aimed point while its ability key is held, else a melee arc
## for the held melee ability or the ready basic attack.
func _update_aim_preview() -> void:
	if not views.has(my_id) or _my_state in ["dead", "swim"] or _menu_open() or DisplayServer.get_name() == "headless":
		aim_preview.hide_preview()
		return
	var held := ""
	for k in HELD_ABILITY_KEYS:
		if Input.is_physical_key_pressed(k):
			held = HELD_ABILITY_KEYS[k]
	if held == "" and Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT) and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		held = "ab1"
	var spec: Dictionary = {}
	if held != "":
		spec = GameData.abilities().get(combat.ability_id(held), {})
	if spec.is_empty() or not combat.act_ready(held, now_tick()):
		held = ""
		spec = GameData.classes().get(str(views[my_id].proto), {}).get("basic_attack", {})
		if not combat.act_ready("attack", now_tick()):
			spec = {}
	var feet: Vector3 = views[my_id].position
	match str(spec.get("shape", "")):
		"melee_arc":
			aim_preview.show_arc(feet, _yaw, float(spec.range), float(spec.get("angle_deg", 90.0)))
		"circle":
			if held == "" or _aim_point == null:
				aim_preview.hide_preview()
				return
			var c := AimPreview.clamp_point(Vector2(feet.x, feet.z), _aim_point, float(spec.get("range", 0.0)))
			aim_preview.show_circle(Vector3(c.x, _gy(c.x, c.y), c.y), float(spec.get("radius", 3.0)))
		_:
			aim_preview.hide_preview()


## Mouse capture follows the Tab preference: released while a menu is open or the window is unfocused, re-captured on
## focus-in and on the first click. The crosshair and the aim use the cursor while it is free.
func _update_mouse_mode() -> void:
	if DisplayServer.get_name() == "headless" or cam_free:
		return
	var want := mouse_look and not _menu_open() and _focused
	var mode := Input.MOUSE_MODE_CAPTURED if want else Input.MOUSE_MODE_VISIBLE
	if Input.mouse_mode != mode:
		Input.mouse_mode = mode
	if crosshair != null:
		crosshair.free_cursor = Input.mouse_mode != Input.MOUSE_MODE_CAPTURED


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_IN or what == NOTIFICATION_WM_WINDOW_FOCUS_IN:
		_focused = true
		if Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
			Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	elif what == NOTIFICATION_APPLICATION_FOCUS_OUT or what == NOTIFICATION_WM_WINDOW_FOCUS_OUT:
		_focused = false


func _menu_open() -> bool:
	for p in [char_panel, inventory_panel, quest_log, teleport_panel, friends_panel, help_panel, dungeon_panel, arena_panel, npc_panel, settings_menu, craft_panel, trade_window]:
		if p != null and p.visible:
			return true
	return chat_box != null and chat_box.is_typing()


func _set_region(region: Dictionary, start: Array) -> void:
	_region = region
	_quest_shapes = Travel.area_shapes(str(region.terrain)) if region.has("terrain") else {}
	if _level != null:
		_level.queue_free()
	_level = LevelBuilder.build(region)
	add_child(_level)
	_terrain_world = _level.get_node_or_null("Terrain") as TerrainWorld
	_terrain = _terrain_world.data if _terrain_world != null else null
	EntityView.ground_fn = Callable() if _terrain == null else func(p: Vector2) -> float: return _terrain.ground(p.x, p.y)
	camera.blocked_fn = Callable() if _terrain == null else func(p: Vector2) -> bool:
		for sh in _terrain.colliders.near(p.x, p.y):
			if TerrainColliders.push(sh, p.x, p.y, ThirdCamera.ARM_MARGIN)[2]:
				return true
		return false
	occluders.bind(_level)
	prop_physics.bind(_level)
	if _terrain_world != null:
		_terrain_world.props_changed.connect(func() -> void:
			occluders.bind(_level)
			prop_physics.bind(_level))
	_server_pos = [float(start[0]), float(start[1])]
	_vis_pos = Vector2(start[0], start[1])
	camera.follow(Vector3(start[0], 0, start[1]))


## Instances and the dev region name themselves; the world's names come from `zone` events.
func _banner_for_region(region: Dictionary, instance: String) -> void:
	if instance != "" or bool(region.get("dev", false)):
		hud.show_banner(Travel.banner_text(region))


func _on_region_change(d: Dictionary) -> void:
	hud.set_loading(true)
	await get_tree().process_frame
	var region := RegionData.load_region(str(d.get("region", "")))
	if region.is_empty():
		push_error("World: region data missing for '%s' (run client/sync_data.bat)" % d.get("region", "?"))
		hud.set_loading(false)
		_held_snaps.drain()
		return
	for id in views.keys() + loots.keys():
		_remove(id)
	_interp.clear()
	enter_data = enter_data.duplicate()
	enter_data["region"] = d.region
	enter_data["you"] = d.you
	enter_data["self"] = d.self
	arena.apply_enter(d)
	my_id = int(d.you)
	var me: Dictionary = d.self
	var start: Array = me.get("pos", region.spawn)
	_yaw = float(me.get("yaw", 0.0))
	_facing.body_yaw = _yaw
	_facing.slow_left = 0
	_my_state = "idle"
	_lock_inputs = 0
	_last_move = Vector2.ZERO
	_own_hp = int(me.get("hp", _own_hp))
	_own_hp_max = int(me.get("hp_max", _own_hp_max))
	stamina.apply(me)
	_hover_loot = -1
	_clear_combat_fx()
	dungeon_state.set_instance(str(d.get("instance", "")))
	sky.set_fixed(str(d.get("instance", "")) != "")
	if str(d.get("instance", "")) != "":
		tip_card.trigger("first_dungeon")
	raid_state.apply_lockouts(me.get("lockouts", []))
	_npc_pos.clear()
	npc_panel.close()
	teleport_panel.close()
	predictor.reset(MoveStep.build(region), float(start[0]), float(start[1]))
	state.apply_enter(enter_data)
	_set_region(region, start)
	_set_map_region()
	_refresh_quest_world()
	zone_state.reset()
	_banner_for_region(region, str(d.get("instance", "")))
	hud.set_loading(false)
	for held in _held_snaps.drain():
		_apply_snap(held)


func _on_snap(d: Dictionary) -> void:
	if hud.is_loading():
		_held_snaps.push(d)
		return
	_apply_snap(d)


func _apply_snap(d: Dictionary) -> void:
	_server_tick = int(d.get("tick", _server_tick))
	_tick_clock = _clock
	stamina.apply(d)
	for e in d.get("ents", []):
		_apply_ent(e)
	for g in d.get("gone", []):
		_remove(int(g))
	predictor.reconcile(int(d.get("ack", 0)), _server_pos)


func _apply_ent(e: Dictionary) -> void:
	var id := int(e.id)
	if e.has("name"):
		_names[id] = str(e.name)
	if e.has("char_id"):
		_char_ids[id] = int(e.char_id)
	if e.has("pvp"):
		_pvp[id] = bool(e.pvp)
	if loots.has(id):
		if e.has("pos"):
			loots[id].position = Vector3(e.pos[0], _gy(e.pos[0], e.pos[1]), e.pos[1])
			_loot_pos[id] = Vector2(e.pos[0], e.pos[1])
		return
	if _npc_pos.has(id):
		return
	if not views.has(id):
		if not e.has("kind"):
			return
		if str(e.kind) == "loot":
			_add_loot(id, e)
			return
		if str(e.kind) == "npc":
			_add_npc(id, e)
			return
		var v := EntityView.new()
		v.swim_mult = _facing.swim_mult
		add_child(v)
		v.setup(str(e.kind), str(e.get("proto", "")))
		v.show_bar = id != my_id
		views[id] = v
		if e.has("team"):
			_teams[id] = int(e.team)
		if id != my_id:
			_interp[id] = EntityInterp.new()
			if str(e.kind) == "player":
				_players[id] = true
	var pos: Variant = null
	if e.has("pos"):
		pos = [float(e.pos[0]), float(e.pos[1])]
	var yaw: Variant = null
	if e.has("yaw"):
		yaw = float(e.yaw)
	if e.has("eq") and e.eq is Dictionary:
		views[id].set_equipment(e.eq)
	if e.has("elite") or e.has("night"):
		views[id].set_mob_flags(e)
	if e.has("hp"):
		views[id].set_hp(int(e.hp), int(e.get("hp_max", views[id].hp_max)))
		if id == my_id:
			_own_hp = int(e.hp)
			_own_hp_max = int(e.get("hp_max", _own_hp_max))
	if id == my_id:
		if pos != null:
			_server_pos = pos
		if e.has("state"):
			_my_state = str(e.state)
			if _my_state == "dead":
				_drop_projs(id)
		return
	_interp[id].add(_clock, null if pos == null else Vector2(pos[0], pos[1]), yaw, float(e.jy) if e.has("jy") else null)
	if e.has("state"):
		views[id].set_state(str(e.state))
		if str(e.state) == "dead":
			_drop_projs(id)


func _add_loot(id: int, e: Dictionary) -> void:
	var info := LootPick.parse(e)
	if not info.has("pos"):
		return
	tip_card.trigger("first_loot")
	var v := LootView.new()
	add_child(v)
	v.setup(info.proto, info.rarity)
	v.position = Vector3(info.pos.x, _gy(info.pos.x, info.pos.y), info.pos.y)
	loots[id] = v
	_loot_pos[id] = info.pos


func _add_npc(id: int, e: Dictionary) -> void:
	if not e.has("pos"):
		return
	var v := EntityView.new()
	add_child(v)
	v.setup("npc", str(e.get("proto", "")))
	v.position = Vector3(e.pos[0], _gy(e.pos[0], e.pos[1]), e.pos[1])
	v.rotation.y = float(e.get("yaw", 0.0))
	views[id] = v
	_npc_pos[id] = Vector2(e.pos[0], e.pos[1])
	v.set_marker(quests.marker(v.proto, state.level))


## Refreshes NPC quest markers and the ground rings of unfinished explore objectives.
func _refresh_quest_world() -> void:
	for id in _npc_pos:
		views[id].set_marker(quests.marker(views[id].proto, state.level))
	for c in _quest_marks.get_children():
		c.queue_free()
	for p in quests.objective_points(_quest_shapes):
		if p.radius <= RING_MAX_RADIUS:
			_quest_marks.add_child(_objective_ring(p.pos, p.radius))


func _objective_ring(at: Vector2, radius: float) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var m := CylinderMesh.new()
	m.top_radius = radius
	m.bottom_radius = radius
	m.height = 0.05
	mi.mesh = m
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(1.0, 0.85, 0.2, 0.22)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mi.material_override = mat
	mi.position = Vector3(at.x, 0.06, at.y)
	return mi


func _on_npc_dialog(d: Dictionary) -> void:
	tip_card.trigger("first_npc")
	npc_panel.open(NpcDialog.parse(d))
	if npc_panel.has_item_services() or npc_panel.services().has("buy"):
		inventory_panel.visible = true


func _on_enhance_done(_uid: String, ok: bool, level: int) -> void:
	Sfx.play("enhance_ok" if ok else "enhance_fail")
	if not views.has(my_id):
		return
	var at: Vector3 = views[my_id].position + Vector3(0, 2.2, 0)
	if ok:
		Vfx.floating_text(self, at, "+%d!" % level, Vfx.COLOR_CRIT, true)
	else:
		Vfx.floating_text(self, at, "Failed", Vfx.COLOR_HURT, false)


func _on_error(d: Dictionary) -> void:
	if Time.get_ticks_msec() - _pickup_ms <= ERROR_WINDOW_MS:
		_pickup_ms = -ERROR_WINDOW_MS
		hud.show_message(ErrorText.readable(str(d.get("code", "")), str(d.get("msg", ""))))


## Jump start: own arc is phase-corrected by the start tick `t`; the view's take-off hook is optional.
func _on_jump(ev: Dictionary) -> void:
	var src := int(ev.get("src", -1))
	if src == my_id:
		jump_arc.confirm(_clock, maxf((now_tick() - float(ev.get("t", now_tick()))) / CombatState.TICK_RATE, 0.0))
	if views.has(src) and views[src].has_method("play_jump"):
		views[src].play_jump()


func _on_ev(d: Dictionary) -> void:
	for ev in d.get("list", []):
		_audio_ev(ev)
		match str(ev.get("k", "")):
			"dmg":
				_on_hit(ev)
				if int(ev.src) == my_id or int(ev.dst) == my_id:
					tip_card.trigger("first_combat")
			"heal":
				if views.has(int(ev.dst)):
					Vfx.floating_text(self, views[int(ev.dst)].position + Vector3(0, 2.2, 0), "+%d" % int(ev.amt), Vfx.COLOR_HEAL, false)
			"jump":
				_on_jump(ev)
			"proj":
				_on_proj(ev)
			"proj_end":
				_on_proj_end(ev)
			"cast":
				_on_cast(ev)
			"telegraph":
				_on_telegraph(ev, float(d.get("tick", now_tick())))
			"boss":
				boss_state.apply(ev)
				if boss_state.reset_flag:
					boss_bar.show_reset(_clock)
			"dungeon":
				_on_dungeon(ev)
			"mark":
				raid_state.apply_mark(ev, float(d.get("tick", now_tick())))
				if my_id in ev.get("targets", []):
					hud.show_message("%s!" % RaidState.MARK_NAMES.get(str(ev.get("kind", "")), "Marked").capitalize())
			"lockout":
				raid_state.apply_lockout(ev)
			"quest":
				if str(ev.get("status", "")) == "active":
					tip_card.trigger("first_quest")
			"death":
				var id := int(ev.id)
				boss_state.clear(id)
				if views.has(id):
					views[id].set_state("dead")
				if id == my_id:
					_my_state = "dead"
					tip_card.trigger("first_death")
			"respawn":
				var id := int(ev.id)
				if views.has(id):
					views[id].set_state("idle")
				if id == my_id:
					_my_state = "idle"
					_lock_inputs = 0
					if ev.has("pos"):
						_server_pos = [float(ev.pos[0]), float(ev.pos[1])]
						predictor.pending.clear()
						predictor.reconcile(predictor.ack, _server_pos)
						_vis_pos = predictor.pos
						camera.follow(Vector3(_vis_pos.x, 0, _vis_pos.y))
			"zone":
				if zone_state.apply_zone(ev) and zone_state.banner_text() != "":
					hud.show_banner(zone_state.banner_text())
				var am := get_node_or_null("/root/AudioManager")
				if am != null:
					am.play_zone_music(zone_state.id)
			"pvp_zone":
				zone_state.apply_pvp(bool(ev.get("on", false)))
			"cd":
				combat.apply_cd(ev, int(d.get("tick", 0)))
			"dodge":
				_on_dodge(ev)


## Dodge flavour per style: leap kicks up dust, blink hides the model for a moment and bursts at both ends.
func _on_dodge(ev: Dictionary) -> void:
	var id := int(ev.get("src", -1))
	if not views.has(id):
		return
	var v: EntityView = views[id]
	var style := str(ev.get("style", "roll"))
	if style == "leap":
		VfxAssets.burst(self, v.position + Vector3(0, 0.1, 0), DUST_BURST)
	elif style == "blink" and ev.has("to"):
		var to := Vector2(float(ev.to[0]), float(ev.to[1]))
		var predicted := id == my_id and _clock - _blink_t < 1.0
		var from := _blink_from if predicted else v.position
		VfxAssets.burst(self, from + Vector3(0, 1.0, 0), BLINK_BURST)
		VfxAssets.burst(self, Vector3(to.x, _gy(to.x, to.y), to.y) + Vector3(0, 1.0, 0), BLINK_BURST)
		v.visible = false
		get_tree().create_timer(BLINK_HIDE_S).timeout.connect(func() -> void:
			if is_instance_valid(v):
				v.visible = true)
		if id != my_id and _interp.has(id):
			_interp[id].snap(_clock, to)
		elif id == my_id and not predicted:
			_server_pos = [to.x, to.y]
			predictor.pending.clear()
			predictor.reconcile(predictor.ack, _server_pos)
			_vis_pos = predictor.pos


## Speech bubble for `say` lines; the speaker's entity is found by character name (EntState.name).
func _on_chat_line(line: Dictionary) -> void:
	if str(line.ch) != "say":
		return
	var id := my_id if int(line.from_id) == int(enter_data.get("self", {}).get("id", -2)) else entity_named(str(line.from))
	if views.has(id):
		ChatBubble.show_on(views[id], str(line.text))


## Entity id of the player called `char_name` (case-insensitive), or -1.
func entity_named(char_name: String) -> int:
	for id in _names:
		if str(_names[id]).to_lower() == char_name.to_lower():
			return id
	return -1


func _on_gold_changed() -> void:
	if _last_gold >= 0 and state.gold > _last_gold:
		Sfx.play("gold")
	_last_gold = state.gold


## Sound effects for own-character events (AOI events only when they involve us).
func _audio_ev(ev: Dictionary) -> void:
	match str(ev.get("k", "")):
		"dmg":
			if int(ev.src) == my_id or int(ev.dst) == my_id:
				Sfx.play("crit" if bool(ev.get("crit", false)) else "hit")
		"heal":
			if int(ev.dst) == my_id:
				Sfx.play("heal")
		"cast":
			if int(ev.src) == my_id and views.has(my_id):
				var key := str(ev.ab)
				var cls := str(views[my_id].proto)
				var spec: Dictionary = GameData.classes().get(cls, {}).get("basic_attack", {}) if key == "attack" else GameData.abilities().get(key, {})
				Sfx.play(Sfx.for_cast(cls, spec))
		"death":
			if int(ev.id) == my_id:
				Sfx.play("death")
		"cd":
			if str(ev.get("ab", "")) == "dodge" and float(ev.get("ready_tick", 0)) > float(_server_tick):
				Sfx.play("dodge")
		"inv":
			if Time.get_ticks_msec() - _pickup_ms <= ERROR_WINDOW_MS:
				Sfx.play("loot_pickup")
		"quest":
			Sfx.play("quest_accept" if str(ev.get("status", "")) == "active" else ("quest_complete" if str(ev.get("status", "")) in ["ready", "completed"] else ""))
		"telegraph":
			Sfx.play("telegraph_warn")
		"boss":
			Sfx.play("boss_phase")
		"mark":
			Sfx.play("telegraph_warn" if my_id in ev.get("targets", []) else "")
		"arena":
			if str(ev.get("state", "")) == "countdown":
				Sfx.play("arena_countdown")


func _refresh_xp() -> void:
	hud.set_xp(state.level, state.xp, state.xp_next)


func _on_level_changed(level: int) -> void:
	_refresh_xp()
	if _level_seen != 0 and level > _level_seen and views.has(my_id):
		Vfx.level_up(self, views[my_id].position)
		Sfx.play("level_up")
		tip_card.trigger("first_level_up")
	_level_seen = level


func _on_hit(ev: Dictionary) -> void:
	var dst := int(ev.dst)
	if not views.has(dst):
		return
	var v: EntityView = views[dst]
	Vfx.hit_flash(v, bool(ev.get("crit", false)))
	v.hit()
	prop_physics.push(Vector2(v.position.x, v.position.z), 1.8, 2.5 + minf(float(ev.get("amt", 0)), 200.0) / 100.0)
	var crit := bool(ev.get("crit", false))
	var color := Vfx.COLOR_CRIT if crit else (Vfx.COLOR_HURT if dst == my_id else Vfx.COLOR_DAMAGE)
	Vfx.floating_text(self, v.position + Vector3(0, 2.2, 0), "%d%s" % [int(ev.amt), "!" if crit else ""], color, crit)


func _on_cast(ev: Dictionary) -> void:
	var src := int(ev.src)
	if not views.has(src):
		return
	var v: EntityView = views[src]
	var key := str(ev.ab)
	_last_ab[src] = key
	var spec: Dictionary
	if key == "attack":
		spec = GameData.classes().get(v.proto, {}).get("basic_attack", {})
	else:
		spec = GameData.abilities().get(key, {})
		v.play_ability(key)
	var t: Array = ev.get("target", [v.position.x, v.position.z])
	var to := Vector3(t[0], v.position.y, t[1])
	Vfx.cast(self, v.position, to, spec, key, v.proto, _view_near(to, src))


## Entity view (other than `skip`) standing within 1.5 m of `p`, or null; arrows stick in it.
func _view_near(p: Vector3, skip: int) -> Node3D:
	var best: Node3D = null
	var best_d := 2.25
	for id in views:
		if id == skip or not is_instance_valid(views[id]):
			continue
		var d := Vector2(views[id].position.x - p.x, views[id].position.z - p.z).length_squared()
		if d < best_d:
			best_d = d
			best = views[id]
	return best


## Arena team of the own character (0/1), -1 outside a match.
func my_team() -> int:
	return arena.team if arena.in_match else int(_teams.get(my_id, -1))


## "foe", "team", "party" or "" for another player's entity (see PvpMarks).
func relation_of(id: int) -> String:
	return PvpMarks.relation(my_team(), int(_teams.get(id, -1)), bool(_pvp.get(id, false)), party.is_member(int(_char_ids.get(id, -1))))


func _refresh_marks() -> void:
	for id in _players:
		if views.has(id) and _names.has(id):
			var rel := relation_of(id)
			views[id].set_mark(str(_names[id]), PvpMarks.name_color(rel), PvpMarks.bar_color(rel))


func _on_telegraph(ev: Dictionary, start_tick: float) -> void:
	var sp := Telegraph.parse(ev, start_tick)
	if sp.is_empty() or Telegraph.is_expired(sp, now_tick()):
		return
	if views.has(sp.src) and views[sp.src].has_method("play_windup"):
		views[sp.src].play_windup(maxf((sp.resolve - now_tick()) / CombatState.TICK_RATE, 0.0))
	var color := Telegraph.color_for(int(_teams.get(sp.src, -1)), my_team())
	var t := TelegraphFx.new()
	add_child(t)
	t.setup(sp, color)
	_telegraphs.append(t)


func _update_telegraphs() -> void:
	var now := now_tick()
	var keep: Array = []
	for t: Telegraph in _telegraphs:
		if is_instance_valid(t) and t.update(now):
			keep.append(t)
	_telegraphs = keep


func _update_boss() -> void:
	if not boss_state.active:
		if boss_bar.reset_shown:
			boss_bar.update(0, 1, boss_state, now_tick(), _clock)
		elif boss_bar.shown:
			boss_bar.hide_boss()
		return
	if not views.has(boss_state.id):
		return
	var v: EntityView = views[boss_state.id]
	if not boss_bar.shown or boss_bar.reset_shown:
		boss_bar.show_boss(v.proto)
	boss_bar.update(v.hp, v.hp_max, boss_state, now_tick(), _clock)


func _clear_combat_fx() -> void:
	for t in _telegraphs:
		if is_instance_valid(t):
			t.queue_free()
	_telegraphs.clear()
	_teams.clear()
	raid_state.clear_marks()
	for f in _mark_fx:
		if is_instance_valid(f):
			f.queue_free()
	_mark_fx.clear()
	boss_state.reset()
	boss_bar.hide_boss()


func _on_dungeon(ev: Dictionary) -> void:
	dungeon_state.apply_event(ev, _clock)
	match str(ev.get("status", "")):
		"cleared":
			hud.show_message("Dungeon cleared!")
		"expelled":
			hud.show_message("You left the party and will be removed in %d s" % int(ev.get("in_s", 30)))


func _update_raid() -> void:
	raid_state.expire(now_tick())
	var marked := {}
	for m in raid_state.marks:
		for t in m.targets:
			var cid := int(_char_ids.get(t, -1))
			if cid >= 0 and (not marked.has(cid) or m.kind != "fixate"):
				marked[cid] = str(m.kind)
	party_frames.set_marks(marked)
	_sync_mark_fx()


func _sync_mark_fx() -> void:
	var want := {}
	for m in raid_state.marks:
		for t in m.targets:
			if views.has(t):
				want["%d:%d:%s" % [m.src, t, m.kind]] = [m, t]
	var keep := []
	for f in _mark_fx:
		var key: String = "%d:%d:%s" % [f.spec.src, f.target_id, f.spec.kind]
		if not want.has(key) or not is_instance_valid(f) or f.spec != want[key][0]:
			if is_instance_valid(f):
				f.queue_free()
			continue
		want.erase(key)
		keep.append(f)
	for key in want:
		var f := MarkFx.new()
		add_child(f)
		f.setup(want[key][0], want[key][1])
		keep.append(f)
	_mark_fx = keep
	for f: MarkFx in _mark_fx:
		var src: Variant = views[f.spec.src].position if views.has(f.spec.src) else null
		f.update(views[f.target_id].position, src, now_tick())


func _dungeon_enter(id: String) -> void:
	net.request_errors("dungeon_enter", {"id": id}, func(e: Dictionary) -> void:
		hud.show_message(Travel.error_text(str(e.get("code", "")), str(e.get("msg", "")))))


func _dungeon_leave() -> void:
	net.request_errors("dungeon_leave", {}, func(e: Dictionary) -> void:
		hud.show_message(Travel.error_text(str(e.get("code", "")), str(e.get("msg", "")))))


func _remove(id: int) -> void:
	_drop_projs(id)
	_last_ab.erase(id)
	if loots.has(id):
		loots[id].queue_free()
		loots.erase(id)
		_loot_pos.erase(id)
	_npc_pos.erase(id)
	_players.erase(id)
	_teams.erase(id)
	boss_state.clear(id)
	_names.erase(id)
	_char_ids.erase(id)
	_pvp.erase(id)
	if views.has(id):
		views[id].queue_free()
		views.erase(id)
	_interp.erase(id)


## Despawns the projectiles of a caster that left or died (the server sends no `proj_end` then).
func _drop_projs(src: int) -> void:
	for pid in _proj_src.keys():
		if _proj_src[pid] == src:
			if is_instance_valid(_projs.get(pid)):
				_projs[pid].queue_free()
			_projs.erase(pid)
			_proj_src.erase(pid)


func _on_proj(ev: Dictionary) -> void:
	var src := int(ev.get("src", -1))
	if not views.has(src):
		return
	var v: EntityView = views[src]
	var p: Array = ev.pos
	var d: Array = ev.dir
	var strong := int(ev.get("pierce", 1)) > 1 or str(_last_ab.get(src, "")) == "smite"
	var pid := int(ev.id)
	var fx := Vfx.projectile(self, Vector3(p[0], v.position.y, p[1]), Vector2(d[0], d[1]), float(ev.get("speed", 20.0)), float(ev.get("range", 20.0)), Vfx.projectile_kind(GameData.mobs().has(v.proto), v.proto), strong)
	_projs[pid] = fx
	_proj_src[pid] = src


func _on_proj_end(ev: Dictionary) -> void:
	var pid := int(ev.get("id", -1))
	var fx: ProjectileFx = _projs.get(pid)
	_projs.erase(pid)
	_proj_src.erase(pid)
	if fx == null or not is_instance_valid(fx):
		return
	var p: Array = ev.pos
	var at := Vector3(p[0], fx.position.y - 1.1, p[1])
	Vfx.projectile_end(fx, at, str(ev.get("why", "range")), _view_near(at, -1))


func _update_loot_labels() -> void:
	_hover_loot = hovered_loot()
	var all := Input.is_key_pressed(KEY_ALT)
	for id in loots:
		loots[id].set_label_visible(all or id == _hover_loot)


## Entity Y: the terrain under (x, z); a swimming body floats on the water surface.
func _gy(x: float, z: float) -> float:
	if _terrain == null:
		return 0.0
	return _terrain.ground(x, z) + maxf(_terrain.depth(x, z) - 1.0, 0.0)


func _update_views(delta: float) -> void:
	if _terrain_world != null:
		_terrain_world.update_focus(Vector3(_vis_pos.x, 0, _vis_pos.y))
		var pts: Array = []
		for id in views:
			var p: Vector3 = views[id].position
			if pts.size() < GrassMaterial.MAX_INTERACTORS and Vector2(p.x, p.z).distance_to(_vis_pos) < 20.0:
				pts.append(p)
		_terrain_world.set_interactors(pts)
	_update_loot_labels()
	if views.has(my_id):
		var target := predictor.pos
		if _vis_pos.distance_to(target) > SNAP_DIST:
			_vis_pos = target
		else:
			_vis_pos = _vis_pos.lerp(target, 1.0 - exp(-SMOOTH_RATE * delta))
		var v: EntityView = views[my_id]
		v.position = Vector3(_vis_pos.x, _gy(_vis_pos.x, _vis_pos.y) + jump_arc.height(_clock), _vis_pos.y)
		v.rotation.y = lerp_angle(v.rotation.y, _facing.body_yaw, 1.0 - exp(-BODY_TURN_RATE * delta))
		v.set_state(_own_anim_state())
		if _my_state == "dodge" and not _was_dodge:
			prop_physics.push(_vis_pos, 1.6, 5.0)
		_was_dodge = _my_state == "dodge"
		if not cam_free:
			camera.follow(v.position, delta)
		sky.follow(v.position)
		occluders.tick(delta, camera.global_position, v.position)
	var focus := Vector3(_vis_pos.x, 0, _vis_pos.y)
	var movers := {my_id: _vis_pos}
	for id in _interp:
		var s: Array = _interp[id].sample(_clock)
		var ev: EntityView = views[id]
		ev.position = Vector3(s[0].x, _gy(s[0].x, s[0].y) + float(s[2]), s[0].y)
		ev.rotation.y = s[1]
		movers[id] = s[0]
		ev.set_far(ev.position.distance_squared_to(focus) > FAR_ANIM_DIST * FAR_ANIM_DIST)
	prop_physics.tick(delta, _vis_pos, movers)


func _own_anim_state() -> String:
	if _my_state != "dead" and (_dodge_lock > 0 or _my_state == "dodge"):
		return "dodge"
	if _my_state in ["attack", "cast", "dead", "swim"]:
		return _my_state
	return "move" if _last_move != Vector2.ZERO else "idle"


func _add_lighting() -> void:
	sky = SkyRig.new()
	sky.set_phases(GameData.balance().get("world", {}).get("phases", DayCycle.PHASES))
	sky.set_fixed(str(enter_data.get("instance", "")) != "")
	add_child(sky)
	weather_fx = WeatherFx.new()
	weather_fx.setup(sky.weather)
	add_child(weather_fx)
	var gs := get_node_or_null("/root/GameSettings")
	if gs != null:
		gs.changed.connect(_apply_quality)
	_apply_quality()


func _apply_quality() -> void:
	var gs := get_node_or_null("/root/GameSettings")
	var q := Quality.preset(int(gs.values.graphics.quality)) if gs != null else Quality.preset(Quality.DEFAULT)
	sky.apply_quality(q)
	weather_fx.apply_quality(q)
	prop_physics.budget = int(q.props)
