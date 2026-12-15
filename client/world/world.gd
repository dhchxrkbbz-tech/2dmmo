class_name World
extends Node3D
## In-world scene: level, 3rd person camera, WASD + target lock, prediction/reconciliation of
## the own player, interpolation of everything else (D-06).

const INPUT_DT := 0.05
const BODY_TURN_RATE := 18.0
const MAX_CATCHUP := 2
const SNAP_DIST := 3.0
const SMOOTH_RATE := 25.0
const ABILITY_KEYS := [KEY_2, KEY_3, KEY_4, KEY_5, KEY_6, KEY_7, KEY_8, KEY_9]  ## ab1..ab8
const NO_PICK := -2
const CHEST_H := 1.1  ## height above the feet where a homing projectile aims
const FAR_ANIM_DIST := 16.0
const FLOOR_EASE := 25.0  ## 1 / s, how fast the drawn floor follows a step
const FLOOR_SNAP := 1.5  ## m, a bigger difference is shown at once
const FLOOR_DONE := 0.01
const NEAR_Y := 3.0  ## arrows stick in an entity this close to the end point vertically
const TARGET_DECK_CLEAR := 0.1  ## a deck this close to the pick ray (above or below) hides the entity behind it

var enter_data: Dictionary = {}
var predictor: Predictor
var my_id := 0
var views := {}  ## entity id -> EntityView
var loots := {}  ## loot entity id -> LootView
var camera: ThirdCamera
var crosshair: Crosshair
var _focused := true  ## window focus as last seen (a launch without focus never captured the mouse)
var mouse_look := true  ## Tab: captured mouse orbits the camera; off = free cursor for menus
var target := TargetState.new()  ## own selection and auto-attack switch (server state in `snap.combat`)
var _jump_count := 0  ## key presses of Space, a new value per press, repeated on every input
var _projs := {}  ## proj id -> ProjectileFx
var _proj_src := {}  ## proj id -> caster entity id
var jump_arc := JumpArc.new()  ## predicted own jump height above the floor
var _server_fy: Variant = null  ## authoritative floor y of the own character on a deck or in a fall (null: terrain)
var _cur_floor := 0.0  ## floor y under the own character as drawn: deck, fall or terrain
var _floor_easing := false  ## the drawn floor is still easing toward a changed floor (a step up or down)
var _combat_until := 0.0  ## clock until which the own character counts as in combat (dealt / took damage, was cast on)
var _out_combat_s := 5.0  ## balance.hp_regen.out_combat_delay_s
var _ent_fy := {}  ## entity id -> floor y on a deck or in a fall (absent: terrain)
var sky: SkyRig
var occluders := OccluderFade.new()
var prop_physics := PropPhysics.new()
var stamina := Stamina.new()
var sprint_override := false  ## demo/smoke: act as if Shift is held
var _sprinting := false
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
var raid_state := RaidState.new()
var _teams := {}  ## entity id -> arena team
var _level: Node3D
var _terrain: TerrainData  ## null in regions without a terrain map
var _terrain_world: TerrainWorld
var _quality := Quality.preset(Quality.DEFAULT)
var environment := EnvironmentState.new()
var _interp := {}  ## entity id -> EntityInterp
var _acc := 0.0
var _clock := 0.0
var _yaw := 0.0  ## camera heading: the `yaw` of every input
var _facing := FacingRule.from_balance(RegionData.read_json("res://data/balance.json"))
var _my_state := "idle"
var _last_move := Vector2.ZERO
var _server_pos: Variant = null
var _vis_pos := Vector2.ZERO
var _aim_point: Variant = null  ## ground point under the crosshair (Vector2), null before the first aim
var _aim_override: Variant = null  ## smoke / demo: a fixed aim point that replaces the cursor while set
var pick_override := NO_PICK  ## demo/smoke: entity id the crosshair "hits" (NO_PICK = real ray)
var _busy_until := 0.0  ## clock until the own swing / cast windup ends; a new ability is held until then, so its predicted lock or slow starts with it
var _lock_inputs := 0  ## inputs the server will drop (cast lock) that were not yet seen in a snapshot
var _server_tick := 0
var _tick_clock := 0.0
var _own_hp := 0
var _own_hp_max := 1
var _level_seen := 0
var _levels := {}  ## player entity id -> level (EntState `level`, `level` events); mobs take it from `proto`
var _ring_id := 0  ## entity id wearing the selection ring
var _loot_pos := {}  ## loot entity id -> Vector2
var _npc_pos := {}  ## npc entity id -> Vector2
var _quest_marks: Node3D
var _hover_loot := -1
var _pickup_ms := -ERROR_WINDOW_MS

const ERROR_WINDOW_MS := 1500
const NPC_LEAVE_MARGIN := 1.5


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
	var start: Array = region.spawn if region.spawn is Array else [0.0, 0.0]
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
	combat = CombatState.new(me.get("loadout", {}).get("bar", me.get("abilities", [])), GameData.abilities())
	_add_lighting()
	get_viewport().mesh_lod_threshold = LevelBuilder.MESH_LOD_THRESHOLD
	camera = ThirdCamera.new()
	add_child(camera)
	camera.current = true
	camera.ground_fn = func(p: Vector2) -> float: return _floor_at(p, _cur_floor)
	_set_region(region, start)
	hud = Hud.new()
	add_child(hud)
	hud.setup(combat)
	hud.set_player(str(me.get("name", "")), int(me.get("level", 1)))
	_out_combat_s = float(GameData.balance().get("hp_regen", {}).get("out_combat_delay_s", 5.0))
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
				if not click_pickup():
					click_target()
			MOUSE_BUTTON_RIGHT:
				click_player(event.position)
	elif event is InputEventKey and event.pressed and not event.echo:
		var slot := ABILITY_KEYS.find(event.physical_keycode)
		if slot >= 0:
			press_act(CombatState.act_name(slot))
			return
		match event.physical_keycode:
			KEY_TAB:
				mouse_look = not mouse_look
			KEY_1:
				toggle_auto()
			KEY_SPACE:
				_press_jump()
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


## Space: a new `jump` counter value per press; the arc is predicted when the server will not drop the press (a cast
## holds the character still and refuses the jump; stamina never refuses it).
func _press_jump() -> void:
	_jump_count += 1
	if _my_state in ["dead", "swim", "fall"] or predictor.falling() or _lock_inputs > 0 or not jump_arc.ready(_clock):
		return
	jump_arc.begin(_clock)
	stamina.spend_jump(jump_arc.stamina_cost)


## Buffers an ability key for the next input unless it is certain to be refused (dead, on cooldown, no target, range).
func press_act(act: String) -> void:
	if _my_state != "dead" and not predictor.falling() and combat.act_ready(act, now_tick()) and _ability_block(act) in ["", "facing"]:
		actions.press(act)


## Key 1: auto-attack on / off.
func toggle_auto() -> void:
	target.toggle_auto()


## Why the ability on `act` would be refused right now ("target", "range", "facing" or ""), from the local view of the target.
func _ability_block(act: String, yaw: float = NAN) -> String:
	var ab := combat.ability_id(act)
	if ab == "":
		return "target"
	return CombatState.use_block(GameData.abilities().get(ab, {}), _target_sel(_facing.body_yaw if is_nan(yaw) else yaw))


## Target data for CombatState.use_block and the HUD: {} without a selection, else friend / player / reach / front.
func _target_sel(yaw: float) -> Dictionary:
	if not target.locked_on() or not views.has(target.id) or not views.has(my_id):
		return {}
	var v: EntityView = views[target.id]
	var at := Vector2(v.position.x, v.position.z)
	return {"friend": not is_hostile(target.id), "player": _players.has(target.id),
		"reach": _reach_to(target.id, at) - v.body_radius(), "front": _facing.in_front(predictor.pos, at, yaw)}


## Distance to an entity at ground position `at`, with the floor height difference when a deck or a fall is involved.
func _reach_to(id: int, at: Vector2) -> float:
	var flat := predictor.pos.distance_to(at)
	if _terrain == null or _terrain.decks == null or (predictor.deck == "" and not predictor.falling() and not _ent_fy.has(id)):
		return flat
	var dy := _cur_floor - (float(_ent_fy[id]) if _ent_fy.has(id) else _gy(at.x, at.y))
	return sqrt(flat * flat + dy * dy)


## True for entities the own character may attack: mobs, and players the PvP rules mark as foes.
func is_hostile(id: int) -> bool:
	if _npc_pos.has(id) or not views.has(id):
		return false
	return relation_of(id) == "foe" if _players.has(id) else true


## Loot id under the mouse ground point, or -1.
func hovered_loot() -> int:
	return -1 if _aim_point == null else LootPick.hover_id(_loot_pos, _aim_point)


## LMB on loot sends a pickup instead of selecting. Returns true when the click was consumed.
func click_pickup() -> bool:
	var id := hovered_loot()
	if id < 0:
		return false
	pickup(id)
	return true


## LMB: selects the entity under the crosshair (an enemy also starts the auto-attack on the server). A click into
## empty space keeps the current selection.
func click_target() -> bool:
	var id := picked_entity()
	if id < 0:
		return false
	target.select(id)
	return true


## Entity under the crosshair (or the free cursor), or -1: ray against the body capsules, not through terrain or props.
func picked_entity() -> int:
	if pick_override != NO_PICK:
		return pick_override
	if camera == null or DisplayServer.get_name() == "headless":
		return -1
	var ray := camera.aim_ray()
	if Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
		var mp := get_viewport().get_mouse_position()
		ray = [camera.project_ray_origin(mp), camera.project_ray_normal(mp)]
	return pick_along(ray[0], ray[1])


## TargetPick against every entity view except the own character and loot.
func pick_along(origin: Vector3, dir: Vector3) -> int:
	var ents := {}
	for id in views:
		if id != my_id and not loots.has(id) and views[id].state != "dead":
			var v: EntityView = views[id]
			ents[id] = {"feet": v.position, "radius": v.body_radius(), "height": v.body_height()}
	var ground := camera.ground_fn if camera != null else Callable()
	var blocked := camera.blocked_fn if camera != null else Callable()
	var decks: DeckMap = null if _terrain == null else _terrain.decks
	var cut := Callable() if decks == null else func(a: Vector3, b: Vector3) -> bool:
		return decks.segment_blocked(a.x, a.z, a.y, b.x, b.z, b.y, TARGET_DECK_CLEAR, TARGET_DECK_CLEAR)
	return TargetPick.pick(origin, dir, ents, ground, blocked, cut)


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
		if not target.clear():
			settings_menu.toggle()


## RMB on a player opens the shared player menu.
func click_player(at: Vector2) -> bool:
	var id := picked_entity()
	if id < 0 or not _players.has(id):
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


## Estimated current server tick.
func now_tick() -> float:
	return float(_server_tick) + (_clock - _tick_clock) * CombatState.TICK_RATE


func _process(delta: float) -> void:
	if predictor == null or hud.is_loading():
		return
	_clock += delta
	_update_mouse_mode()
	_update_aim()
	_acc += delta
	var sent := 0
	while _acc >= INPUT_DT:
		_acc -= INPUT_DT
		if sent < MAX_CATCHUP:
			_send_input()
			sent += 1
	weather_fx.follow(Vector3(_vis_pos.x, _cur_floor, _vis_pos.y))
	_update_views(delta)
	_refresh_marks()
	hud.refresh(now_tick(), _own_hp, _own_hp_max, _my_state == "dead")
	hud.set_stamina(stamina.fraction(), _sprinting, delta)
	hud.set_in_combat(_clock < _combat_until)
	var music := get_node_or_null("/root/AudioManager")
	if music != null:
		music.set_combat(_clock < _combat_until)
	_update_target_ui()
	_update_boss()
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
	var sticky := target.fields()
	var locked_on := target.locked_on()
	var locked := _lock_inputs > 0 or _my_state == "dead"
	if _lock_inputs > 0:
		_lock_inputs -= 1
	var act := actions.take()
	if act != "" and _clock < _busy_until:
		actions.press(act)
		act = ""
	if act != "" and (locked or not _can_act() or FacingRule.blocked_in(_my_state, act) or not combat.act_ready(act, now_tick())
			or _ability_block(act, _facing.next_yaw(m, _yaw, locked_on)) != ""):
		act = ""
	var instant := act != "" and combat.lock_ticks(act) == 0
	var wants_sprint := (sprint_override or (Input.is_physical_key_pressed(KEY_SHIFT) and not get_viewport().gui_get_focus_owner() is LineEdit)) and m.length() > 0.01
	_sprinting = wants_sprint and not locked and _my_state != "swim" and _facing.sprint_allowed(m, _yaw, locked_on) and stamina.can_sprint() and not predictor.falling()
	var mult := _facing.speed_mult(_my_state) * _facing.move_mult(m, _yaw, locked_on) * (stamina.sprint_mult if _sprinting else 1.0)
	var r := predictor.input(m.x, m.y, not locked, mult, jump_arc.height(_clock))
	_last_move = Vector2(r.mx, r.mz)
	stamina.tick(INPUT_DT, _sprinting)
	_facing.step(Vector2(r.mx, r.mz), _yaw, locked_on, locked, instant, _act_move_mult(act) if instant else -1.0)
	if act != "" and not instant:
		_lock_inputs = maxi(_lock_inputs, combat.lock_ticks(act))
	var msg := {"seq": r.seq, "move": [r.mx, r.mz], "yaw": _yaw, "act": null if act == "" else act, "sprint": _sprinting, "jump": _jump_count}
	msg.merge(sticky)
	net.send("input", msg)


## The server drops abilities while swimming and in safe places.
func _can_act() -> bool:
	return _my_state != "swim" and not predictor.falling() and zone_state.kind != "safe" and not (zone_state.kind == "pvp" and not zone_state.pvp_on)


## Movement factor of the slow window an instant ability opens: its `move_mult`, else -1 (balance default).
func _act_move_mult(act: String) -> float:
	return float(GameData.abilities().get(combat.ability_id(act), {}).get("move_mult", -1.0))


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


## The camera heading is the `yaw` of every input; the ground point under the crosshair (or the free cursor) feeds the loot hover.
func _update_aim() -> void:
	if camera == null:
		return
	_yaw = camera.yaw
	if _aim_override != null:
		_aim_point = _aim_override
		return
	if DisplayServer.get_name() == "headless":
		return
	var ray := camera.aim_ray()
	if Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
		var mp := get_viewport().get_mouse_position()
		ray = [camera.project_ray_origin(mp), camera.project_ray_normal(mp)]
	var hit: Variant = ThirdCamera.aim_hit(ray[0], ray[1], camera.ground_fn)
	_aim_point = null if hit == null else Vector2(hit.x, hit.z)


## Smoke / demo: puts the loot-hover ground point somewhere (the mouse does this every frame in a windowed run).
func set_aim(point: Vector2) -> void:
	_aim_override = point
	_aim_point = point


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
	if _terrain_world != null:
		_terrain_world.apply_quality(_quality)
	EntityView.ground_fn = Callable() if _terrain == null else func(p: Vector2) -> float: return _terrain.ground(p.x, p.y)
	EntityView.floor_fn = Callable() if _terrain == null else func(p: Vector2, ref_y: float) -> float: return _floor_at(p, ref_y)
	camera.blocked_fn = Callable() if _terrain == null else func(p: Vector3) -> bool:
		var floor_y := _floor_at(Vector2(p.x, p.z), _cur_floor)
		for sh in _terrain.colliders.near(p.x, p.z):
			var shape := [] if TerrainColliders.is_rail(sh) else TerrainColliders.for_body(sh, floor_y)
			if not shape.is_empty() and TerrainColliders.push(shape, p.x, p.z, ThirdCamera.ARM_MARGIN)[2]:
				return true
		return false
	var decks: DeckMap = null if _terrain == null else _terrain.decks
	camera.cut_fn = Callable() if decks == null else func(a: Vector3, b: Vector3) -> bool:
		return decks.segment_blocked(a.x, a.z, a.y, b.x, b.z, b.y, ThirdCamera.GROUND_CLEAR, ThirdCamera.GROUND_CLEAR)
	_ent_fy.clear()
	_server_fy = null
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
	var start: Array = me.get("pos", region.spawn if region.spawn is Array else [0.0, 0.0])
	_yaw = float(me.get("yaw", 0.0))
	_facing.body_yaw = _yaw
	_facing.slow_left = 0
	_my_state = "idle"
	_lock_inputs = 0
	target.reset()
	_ring_id = 0
	_levels.clear()
	_last_move = Vector2.ZERO
	_own_hp = int(me.get("hp", _own_hp))
	_own_hp_max = int(me.get("hp_max", _own_hp_max))
	stamina.apply(me)
	_hover_loot = -1
	_clear_combat_fx()
	dungeon_state.set_instance(str(d.get("instance", "")))
	_apply_look(region, str(d.get("instance", "")))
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
	if d.has("combat"):
		target.apply(d.combat)
	for e in d.get("ents", []):
		_apply_ent(e)
	for g in d.get("gone", []):
		_remove(int(g))
	predictor.reconcile(int(d.get("ack", 0)), _server_pos, _server_fy, _my_state == "fall")


func _apply_ent(e: Dictionary) -> void:
	var id := int(e.id)
	if e.has("name"):
		_names[id] = str(e.name)
	if e.has("char_id"):
		_char_ids[id] = int(e.char_id)
	if e.has("pvp"):
		_pvp[id] = bool(e.pvp)
	_note_fy(id, e)
	if loots.has(id):
		if e.has("pos"):
			loots[id].position = Vector3(e.pos[0], _floor_of(id, e.pos[0], e.pos[1]), e.pos[1])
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
	if e.has("level"):
		_levels[int(e.id)] = int(e.level)
	if e.has("hp"):
		views[id].set_hp(int(e.hp), int(e.get("hp_max", views[id].hp_max)))
		if id == my_id:
			_own_hp = int(e.hp)
			_own_hp_max = int(e.get("hp_max", _own_hp_max))
	if id == my_id:
		if pos != null:
			_server_pos = pos
		if e.has("fy"):
			_server_fy = e.fy
		if e.has("state"):
			_my_state = str(e.state)
			if _my_state == "dead":
				_drop_projs(id)
		return
	var fy: Variant = null
	if e.has("fy"):
		fy = NAN if e.fy == null else float(e.fy)
	_interp[id].add(_clock, null if pos == null else Vector2(pos[0], pos[1]), yaw, float(e.jy) if e.has("jy") else null, fy)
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
	_note_fy(id, e)
	v.position = Vector3(info.pos.x, _floor_of(id, info.pos.x, info.pos.y), info.pos.y)
	loots[id] = v
	_loot_pos[id] = info.pos


func _add_npc(id: int, e: Dictionary) -> void:
	if not e.has("pos"):
		return
	var v := EntityView.new()
	add_child(v)
	v.setup("npc", str(e.get("proto", "")))
	v.position = Vector3(e.pos[0], _floor_of(id, e.pos[0], e.pos[1]), e.pos[1])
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


## `fall`: a fall ended on a surface; damage shows as a number and a hit reaction.
func _on_fall(ev: Dictionary) -> void:
	var src := int(ev.get("src", -1))
	if not views.has(src):
		return
	var v: EntityView = views[src]
	var dmg := int(ev.get("dmg", 0))
	if dmg > 0:
		v.hit()
		Vfx.number(self, v.position + Vector3(0, 2.2, 0), "-%d" % dmg if src == my_id else "%d" % dmg, Vfx.Num.TAKEN if src == my_id else Vfx.Num.OTHER)
	v.play_land(float(ev.get("from_y", 0.0)) - float(ev.get("to_y", 0.0)))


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
					Vfx.number(self, views[int(ev.dst)].position + Vector3(0, 2.2, 0), "+%d" % int(ev.amt), Vfx.Num.HEAL)
			"jump":
				_on_jump(ev)
			"fall":
				_on_fall(ev)
			"proj":
				_on_proj(ev)
			"proj_end":
				_on_proj_end(ev)
			"cast":
				_on_cast(ev)
			"miss":
				_on_miss(ev)
			"deny":
				_on_deny(ev)
			"level":
				_levels[int(ev.id)] = int(ev.level)
			"boss":
				boss_state.apply(ev)
				if boss_state.reset_flag:
					boss_bar.show_reset(_clock)
			"dungeon":
				_on_dungeon(ev)
			"lockout":
				raid_state.apply_lockout(ev)
			"quest":
				if str(ev.get("status", "")) == "active":
					tip_card.trigger("first_quest")
			"death":
				var id := int(ev.id)
				boss_state.clear(id)
				target.forget(id)
				if views.has(id):
					views[id].set_state("dead")
				if id == my_id:
					_my_state = "dead"
					target.reset()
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
						_server_fy = null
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
				combat.apply_cd(ev)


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
		"inv":
			if Time.get_ticks_msec() - _pickup_ms <= ERROR_WINDOW_MS:
				Sfx.play("loot_pickup")
		"quest":
			Sfx.play("quest_accept" if str(ev.get("status", "")) == "active" else ("quest_complete" if str(ev.get("status", "")) in ["ready", "completed"] else ""))
		"boss":
			Sfx.play("boss_phase")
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
	var src := int(ev.get("src", -1))
	_note_combat(src, dst)
	if not views.has(dst):
		return
	var v: EntityView = views[dst]
	Vfx.hit_flash(v, bool(ev.get("crit", false)))
	v.hit()
	prop_physics.push(Vector2(v.position.x, v.position.z), 1.8, 2.5 + minf(float(ev.get("amt", 0)), 200.0) / 100.0)
	var crit := bool(ev.get("crit", false))
	var kind := Vfx.Num.OTHER
	if dst == my_id:
		kind = Vfx.Num.TAKEN_CRIT if crit else Vfx.Num.TAKEN
	elif src == my_id:
		kind = Vfx.Num.CRIT if crit else Vfx.Num.DEALT
	Vfx.number(self, v.position + Vector3(0, 2.2, 0), "%s%d%s" % ["-" if dst == my_id else "", int(ev.amt), "!" if crit else ""], kind)


## Combat flag for the player frame: the own character dealt or took damage (a dodged hit counts too).
func _note_combat(src: int, dst: int) -> void:
	if src == my_id or dst == my_id:
		_combat_until = _clock + _out_combat_s


## `cast` event (own and others', player and mob): the swing / cast clip starts now so the impact falls on the end of the
## windup, where `dmg` / `miss` / `proj` follow; ground areas and the melee flash are drawn at the windup end.
func _on_cast(ev: Dictionary) -> void:
	var src := int(ev.src)
	if not views.has(src):
		return
	var v: EntityView = views[src]
	var key := str(ev.ab)
	if int(ev.get("dst", -1)) == my_id and src != my_id and is_hostile(src):
		_note_combat(src, my_id)
	var windup := float(ev.get("windup_ms", 0)) / 1000.0
	if src == my_id:
		_busy_until = _clock + windup
	v.start_action(key, windup)
	var spec := _action_spec(v, key)
	if str(spec.get("shape", "target")) == "projectile":
		return
	var from := v.position
	var dst := int(ev.get("dst", src))
	var at: Vector3 = views[dst].position if views.has(dst) else from
	_after(windup, func() -> void: Vfx.cast(self, from, at, spec, key))


## Ability dict of a cast key; the basic attack of a class (or a ranged mob) for "attack".
func _action_spec(v: EntityView, key: String) -> Dictionary:
	if key != "attack":
		return GameData.abilities().get(key, {})
	if GameData.mobs().get(v.proto, {}).has("keep_range_m"):
		return {"shape": "projectile"}
	return GameData.classes().get(v.proto, {}).get("basic_attack", {"shape": "target"})


func _after(seconds: float, action: Callable) -> void:
	if seconds <= 0.0 or not is_inside_tree():
		action.call()
		return
	get_tree().create_timer(seconds).timeout.connect(func() -> void:
		if is_inside_tree():
			action.call())


## `miss`: a dodged hit shows "Dodge" (on the own character) / "Miss" and the defender steps aside; `gone` ends the swing.
func _on_miss(ev: Dictionary) -> void:
	var src := int(ev.get("src", -1))
	var dst := int(ev.get("dst", -1))
	if str(ev.get("why", "")) == "gone":
		if views.has(src):
			views[src].cancel_action()
		return
	if not views.has(dst):
		return
	_note_combat(src, dst)
	var v: EntityView = views[dst]
	Vfx.number(self, v.position + Vector3(0, 2.2, 0), "Dodge" if dst == my_id else "Miss", Vfx.Num.DODGE if dst == my_id else Vfx.Num.MISS)
	v.sidestep(views[src].position if views.has(src) else v.position + Vector3(0, 0, 1))


## `deny`: why the server refused an ability key; the predicted lock / slow of that press is dropped.
func _on_deny(ev: Dictionary) -> void:
	var why := str(ev.get("why", ""))
	hud.show_message(CombatState.REASONS.get(why, why))
	_lock_inputs = 0
	_facing.slow_left = 0


## Entity view (other than `skip`) standing within 1.5 m of `p`, or null; arrows stick in it.
func _view_near(p: Vector3, skip: int) -> Node3D:
	var best: Node3D = null
	var best_d := 2.25
	for id in views:
		if id == skip or not is_instance_valid(views[id]) or absf(views[id].position.y - p.y) > NEAR_Y:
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


## Selection ring, target frame, auto-attack slot and the greyed ability slots, once per frame.
func _update_target_ui() -> void:
	var cur := target.id if views.has(target.id) else 0
	if _ring_id != cur:
		if views.has(_ring_id):
			views[_ring_id].set_selected(null)
		_ring_id = cur
	var blocks := []
	for i in combat.abilities.size():
		blocks.append(_ability_block(CombatState.act_name(i)))
	hud.set_bar_blocks(blocks)
	hud.set_auto(target.auto and cur != 0, target.pause != "")
	if cur == 0:
		hud.set_target({})
		return
	var v: EntityView = views[cur]
	var hostile := is_hostile(cur)
	v.set_selected(PvpMarks.COLOR_HOSTILE if hostile else (Color(0.4, 0.9, 0.5) if _npc_pos.has(cur) else PvpMarks.COLOR_FRIENDLY))
	var level := int(_levels.get(cur, 0))
	if level == 0:
		level = int(GameData.mobs().get(v.proto, {}).get("level", 0))
	hud.set_target({"name": v.display_name(), "level": level, "rank": v.rank, "hp": v.hp, "hp_max": v.hp_max,
		"hostile": hostile, "auto": target.auto, "pause": target.pause})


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
	_teams.clear()
	boss_state.reset()
	boss_bar.hide_boss()


func _on_dungeon(ev: Dictionary) -> void:
	dungeon_state.apply_event(ev, _clock)
	match str(ev.get("status", "")):
		"cleared":
			hud.show_message("Dungeon cleared!")
		"expelled":
			hud.show_message("You left the party and will be removed in %d s" % int(ev.get("in_s", 30)))


func _dungeon_enter(id: String) -> void:
	net.request_errors("dungeon_enter", {"id": id}, func(e: Dictionary) -> void:
		hud.show_message(Travel.error_text(str(e.get("code", "")), str(e.get("msg", "")))))


func _dungeon_leave() -> void:
	net.request_errors("dungeon_leave", {}, func(e: Dictionary) -> void:
		hud.show_message(Travel.error_text(str(e.get("code", "")), str(e.get("msg", "")))))


func _remove(id: int) -> void:
	_drop_projs(id)
	target.forget(id)
	_levels.erase(id)
	_ent_fy.erase(id)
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


## `proj`: a homing projectile from the caster's position toward the target entity; it ends on `proj_end`.
func _on_proj(ev: Dictionary) -> void:
	var src := int(ev.get("src", -1))
	var dst := int(ev.get("dst", -1))
	var p: Array = ev.pos
	var from := Vector3(p[0], _gy(p[0], p[1]), p[1])
	if src == my_id:
		from.y = _cur_floor
	elif _ent_fy.has(src):
		from.y = float(_ent_fy[src])
	var proto: String = views[src].proto if views.has(src) else ""
	var last := [from + Vector3(0, CHEST_H, 0)]
	var goal := func() -> Vector3:
		if views.has(dst) and is_instance_valid(views[dst]):
			last[0] = views[dst].position + Vector3(0, CHEST_H, 0)
		return last[0]
	var kind := Vfx.projectile_kind(GameData.mobs().has(proto), proto)
	var pid := int(ev.id)
	_projs[pid] = Vfx.projectile(self, from, goal, float(ev.get("speed", 20.0)), kind, str(ev.get("ab", "attack")) != "attack")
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


## Remembers the floor y of an entity from an EntState (`fy` only comes with changes; null means back on the terrain).
func _note_fy(id: int, e: Dictionary) -> void:
	if e.has("fy"):
		if e.fy == null:
			_ent_fy.erase(id)
		else:
			_ent_fy[id] = float(e.fy)


## Floor y of an entity at (x, z): its deck or fall height, else the terrain.
func _floor_of(id: int, x: float, z: float) -> float:
	return float(_ent_fy[id]) if _ent_fy.has(id) else _gy(x, z)


## Floor under (x, z) for a body whose floor is at `ref_y`: the deck rule on a map with decks, else the terrain.
func _floor_at(p: Vector2, ref_y: float) -> float:
	if _terrain == null:
		return 0.0
	var g := _terrain.ground(p.x, p.y)
	if _terrain.decks == null or not _terrain.decks.near(p.x, p.y):
		return g
	var f := _terrain.decks.floor_at(p.x, p.y, ref_y, _terrain.height(p.x, p.y))
	if f.is_empty():
		return ref_y
	return g if f[1] == "" else f[0]


## Entity Y: the terrain under (x, z); a swimming body floats on the water surface.
func _gy(x: float, z: float) -> float:
	if _terrain == null:
		return 0.0
	return _terrain.ground(x, z) + maxf(_terrain.depth(x, z) - 1.0, 0.0)


## Own floor y as drawn: the predicted deck or fall height, else the terrain; a change of floor eases in, a fall does not.
func _update_own_floor(delta: float) -> void:
	var aloft := not is_nan(predictor.floor_y())
	var goal := predictor.floor_y() if aloft else _gy(_vis_pos.x, _vis_pos.y)
	_floor_easing = aloft or (_floor_easing and absf(goal - _cur_floor) > FLOOR_DONE)
	if predictor.falling() or not _floor_easing or absf(goal - _cur_floor) > FLOOR_SNAP:
		_cur_floor = goal
	else:
		_cur_floor = lerpf(_cur_floor, goal, 1.0 - exp(-FLOOR_EASE * delta))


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
		_update_own_floor(delta)
		v.floor_y = NAN if is_nan(predictor.floor_y()) else _cur_floor
		v.position = Vector3(_vis_pos.x, _cur_floor + (0.0 if predictor.falling() else jump_arc.height(_clock)), _vis_pos.y)
		v.rotation.y = lerp_angle(v.rotation.y, _facing.body_yaw, 1.0 - exp(-BODY_TURN_RATE * delta))
		v.set_state(_own_anim_state())
		if not cam_free:
			camera.follow(v.position, delta)
		sky.follow(v.position)
		occluders.tick(delta, camera.global_position, v.position)
	var focus := Vector3(_vis_pos.x, 0, _vis_pos.y)
	var ground_at := func(p: Vector2) -> float: return _gy(p.x, p.y)
	var movers := {my_id: _vis_pos}
	for id in _interp:
		var s: Array = _interp[id].sample(_clock, ground_at)
		var ev: EntityView = views[id]
		var fy: float = s[3]
		ev.floor_y = fy
		ev.position = Vector3(s[0].x, (_gy(s[0].x, s[0].y) if is_nan(fy) else fy) + float(s[2]), s[0].y)
		ev.rotation.y = s[1]
		movers[id] = s[0]
		ev.set_far(ev.position.distance_squared_to(focus) > FAR_ANIM_DIST * FAR_ANIM_DIST)
	prop_physics.tick(delta, _vis_pos, movers)


func _own_anim_state() -> String:
	if _my_state in ["dead", "swim"]:
		return _my_state
	if predictor.falling():
		return "fall"
	return "move" if _last_move != Vector2.ZERO else "idle"


func _add_lighting() -> void:
	sky = SkyRig.new()
	sky.set_phases(GameData.balance().get("world", {}).get("phases", DayCycle.PHASES))
	_apply_look(RegionData.load_region(str(enter_data.get("region", ""))), str(enter_data.get("instance", "")))
	add_child(sky)
	weather_fx = WeatherFx.new()
	weather_fx.setup(sky.weather)
	add_child(weather_fx)
	var gs := get_node_or_null("/root/GameSettings")
	if gs != null:
		gs.changed.connect(_apply_quality)
	_apply_quality()


## Instances keep the fixed look; a region with an `environment.fixed_time` (forest_isle) the permanent forest dusk.
func _apply_look(region: Dictionary, instance: String) -> void:
	sky.set_fixed(instance != "")
	sky.set_forest(instance == "" and region.get("environment", {}).has("fixed_time"))


func _apply_quality() -> void:
	var gs := get_node_or_null("/root/GameSettings")
	var q := Quality.preset(int(gs.values.graphics.quality)) if gs != null else Quality.preset(Quality.DEFAULT)
	_quality = q
	sky.apply_quality(q)
	weather_fx.apply_quality(q)
	prop_physics.budget = int(q.props)
	if _terrain_world != null:
		_terrain_world.apply_quality(q)
