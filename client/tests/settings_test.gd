extends SceneTree
## Unit test: settings persistence, audio buses, manifest, crossfade, settings menu.
## godot --headless --path client -s res://tests/settings_test.gd

const TMP := "user://settings_test.cfg"

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _run() -> void:
	DirAccess.remove_absolute(ProjectSettings.globalize_path(TMP))
	var d := SettingsStore.load_values(TMP)
	_check(d == SettingsStore.defaults(), "missing file gives the defaults")
	d.graphics.msaa = 2
	d.graphics.shadows = false
	d.graphics.render_scale = 0.75
	d.audio.music = 0.25
	_check(SettingsStore.save_values(d, TMP) == OK, "saved")
	_check(SettingsStore.load_values(TMP) == d, "round trip through ConfigFile")
	var bad := SettingsStore.sanitize({"graphics": {"resolution": 99, "render_scale": 5.0, "msaa": -3}, "audio": {"master": 2.0}})
	_check(bad.graphics.resolution == SettingsStore.RESOLUTIONS.size() - 1 and bad.graphics.render_scale == 1.0 and bad.graphics.msaa == 0 and bad.audio.master == 1.0, "out-of-range values clamped")
	DirAccess.remove_absolute(ProjectSettings.globalize_path(TMP))

	AudioBuses.ensure()
	_check(AudioServer.get_bus_index("Music") >= 0 and AudioServer.get_bus_index("SFX") >= 0, "Music and SFX buses exist")
	_check(AudioServer.get_bus_send(AudioServer.get_bus_index("SFX")) == &"Master", "SFX routes to Master")
	AudioBuses.set_linear("Music", 0.5)
	_check(is_equal_approx(AudioServer.get_bus_volume_db(AudioServer.get_bus_index("Music")), linear_to_db(0.5)), "linear volume maps to dB")
	AudioBuses.set_linear("Music", 0.0)
	_check(AudioServer.is_bus_mute(AudioServer.get_bus_index("Music")), "zero mutes")
	AudioBuses.set_linear("Music", 0.7)

	var am: Node = root.get_node("AudioManager")
	var missing := []
	for ev in am.manifest.sfx:
		if not ResourceLoader.exists(AudioManager_dir() + str(am.manifest.sfx[ev].file)):
			missing.append(ev)
	for tr in am.manifest.music:
		if not ResourceLoader.exists(AudioManager_dir() + str(am.manifest.music[tr].file)):
			missing.append(tr)
	_check(am.manifest.sfx.size() >= 20 and am.manifest.music.has("menu") and missing.is_empty(), "manifest loaded, all files importable %s" % [missing])
	var loops_ok := true
	for tr in am.manifest.music:
		var ms := load(AudioManager_dir() + str(am.manifest.music[tr].file)) as AudioStreamOggVorbis
		loops_ok = loops_ok and ms != null and ms.loop
	for ev in am.manifest.sfx:
		var ss := load(AudioManager_dir() + str(am.manifest.sfx[ev].file)) as AudioStreamOggVorbis
		loops_ok = loops_ok and ss != null and not ss.loop
	_check(loops_ok, "imported music streams loop, sfx do not")
	_check(am.music_for({"region": "greenvale#3"}) == "greenvale" and am.music_for({"region": "arena_x", "arena": {}}) == "arena_ring" and am.music_for({"region": "nowhere"}) == "", "region -> track")
	_check(am.current_music == "menu", "menu music at startup")
	_check(am.play_sfx("hit") and not am.play_sfx("hit"), "sfx plays, immediate repeat throttled")
	_check(not am.play_sfx("no_such_event"), "unknown sfx ignored")
	_check(Sfx.for_cast("warrior", {"shape": "target"}) == "swing" and Sfx.for_cast("warrior", {"shape": "circle"}) == "swing" and Sfx.for_cast("ranger", {"shape": "projectile"}) == "bow_shot" and Sfx.for_cast("mage", {"shape": "projectile"}) == "cast" and Sfx.for_cast("mage", {"shape": "circle"}) == "cast", "cast sound by class and shape")
	_check(am.play_music("greenvale") and not am.play_music("greenvale") and not am.play_music("nope"), "music switch, repeat and unknown ignored")
	var playing := 0
	for c in am.get_children():
		if c is AudioStreamPlayer and c.bus == "Music" and c.playing:
			playing += 1
	_check(playing == 2, "both tracks play during the crossfade")
	await create_timer(1.9).timeout
	playing = 0
	var active_db := -99.0
	for c in am.get_children():
		if c is AudioStreamPlayer and c.bus == "Music" and c.playing:
			playing += 1
			active_db = c.volume_db
	_check(playing == 1 and active_db > -1.0, "after the fade only the new track plays at full level (%.1f dB)" % active_db)

	var gs: Node = root.get_node("GameSettings")
	var menu := SettingsMenu.new()
	root.add_child(menu)
	menu.setup(PlayerState.new(), null)
	_check(not menu.is_open(), "menu hidden initially")
	menu.toggle()
	_check(menu.is_open(), "menu opens")
	menu._sliders["sfx"].value = 0.3
	_check(is_equal_approx(gs.values.audio.sfx, 0.3) and is_equal_approx(AudioServer.get_bus_volume_db(AudioServer.get_bus_index("SFX")), linear_to_db(0.3)), "SFX slider drives the bus")
	gs.set_value("graphics", "shadows", false)
	var sun := DirectionalLight3D.new()
	sun.shadow_enabled = true
	root.add_child(sun)
	_check(not sun.shadow_enabled, "shadows off applies to lights that enter later")
	gs.set_value("graphics", "shadows", true)
	_check(sun.shadow_enabled, "shadows back on restores the authored flag")
	gs.set_value("audio", "sfx", SettingsStore.DEFAULTS.audio.sfx)
	menu.close()
	_check(not menu.is_open(), "menu closes")
	quit(1 if _fails > 0 else 0)


func AudioManager_dir() -> String:
	return "res://assets/audio/"
