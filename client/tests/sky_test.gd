extends SceneTree
## Unit test: day cycle sampler, clock, quality presets, weather blend, sky rig + weather fx wiring.
## godot --headless --path client -s res://tests/sky_test.gd

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _run() -> void:
	var tl := DayCycle.timeline()
	var sorted := true
	for i in tl.size() - 1:
		sorted = sorted and float(tl[i][0]) < float(tl[i + 1][0])
	_check(sorted, "timeline is strictly increasing")
	var noon := DayCycle.sample(0.5)
	var mid := DayCycle.sample(0.0)
	_check(is_equal_approx(noon.pitch, 62.0) and noon.night == 0.0, "noon keyframe")
	_check(mid.night == 1.0 and mid.sun_energy < noon.sun_energy, "midnight is dim and flagged night")
	_check(DayCycle.sample(0.0).sky.is_equal_approx(DayCycle.sample(1.0).sky), "wraps at 1.0")
	var dawn := DayCycle.sample(0.125)
	_check(dawn.sun_color.is_equal_approx(DayCycle.KEYS[1].sun_color), "dawn phase key")
	var a := DayCycle.sample(0.30)
	var b := DayCycle.sample(0.31)
	_check(absf(a.sun_energy - b.sun_energy) < 0.05 and absf(a.pitch - b.pitch) < 2.0, "smooth between keys")
	var shifted := DayCycle.sample(0.2, {"dawn": 0.2, "day": 0.3, "dusk": 0.8, "night": 0.9})
	_check(shifted.sun_color.is_equal_approx(DayCycle.KEYS[1].sun_color), "phases table shifts keys")

	var c := DayCycle.new()
	c.sync({"t": 0.5, "day_s": 7200}, 1000)
	_check(is_equal_approx(c.now(1000 + 3600 * 1000), 0.0) or is_equal_approx(c.now(1000 + 3600 * 1000), 1.0) or c.now(1000 + 3600 * 1000) < 0.0001, "clock advances half a day in 3600 s")
	_check(is_equal_approx(c.now(1000), 0.5), "clock at sync time")

	for i in Quality.PRESETS.size():
		var q := Quality.preset(i)
		_check(q.has_all(["msaa", "shadows", "fx", "ssao", "glow", "sdfgi", "lights", "light_shadows", "rain", "snow"]), "preset %s complete" % Quality.NAMES[i])
	_check(Quality.preset(3).rain > Quality.preset(0).rain and Quality.preset(0).lights == 0, "presets scale")
	_check(Quality.preset(99) == Quality.preset(3), "preset index clamped")
	_check(SettingsStore.sanitize({"graphics": {"quality": 9}}).graphics.quality == 3, "quality setting clamped")

	var w := WeatherState.new()
	w.on_weather({"kind": "rain", "intensity": 0.5, "wind": {"dir": [0, 2], "strength": 0.8}, "fade_s": 10.0})
	_check(w.cur.rain == 0.0, "fade starts from clear")
	w.step(5.0)
	_check(is_equal_approx(w.cur.rain, 0.25), "half-way blend at 5 s (smoothstep 0.5)")
	w.step(10.0)
	_check(is_equal_approx(w.cur.rain, 0.5) and is_equal_approx(w.cur.wind_z, 1.0) and is_equal_approx(w.cur.wind_s, 0.8), "intensity scales, wind normalized")
	w.on_weather({"kind": "clear", "fade_s": 0.0})
	_check(w.cur.rain == 0.0 and w.cur.wet == 0.0, "zero fade is immediate")
	w.on_weather({"kind": "storm", "intensity": 1.0, "fade_s": 0.0})
	var flashed := false
	for i in 1200:
		w.step(0.05)
		flashed = flashed or w.flash > 0.9
	_check(flashed, "storm produces lightning within 60 s")
	w.reset()
	_check(w.cur.rain == 0.0 and w.flash == 0.0 and w.kind == "clear", "reset clears weather")
	w.on_weather({"kind": "snow", "intensity": 0.0, "fade_s": 0.0})
	_check(w.cur.snow == 0.0, "zero intensity means no precipitation")

	var base := DayCycle.sample(0.5)
	var wr := WeatherState.new()
	wr.on_weather({"kind": "storm", "intensity": 1.0, "fade_s": 0.0})
	var look := SkyRig.compose(base, wr, true)
	_check(look.sun_energy < base.sun_energy and (look.sky as Color).get_luminance() < (base.sky as Color).get_luminance(), "storm dims sun and sky")
	_check(SkyRig.compose(base, wr, false) == base, "fixed lighting ignores weather")

	var noon_b := DayCycle.body_dirs(0.5)
	var mid_b := DayCycle.body_dirs(0.0)
	var dusk_b := DayCycle.body_dirs(0.8)
	_check(noon_b.sun.y > 0.85 and noon_b.sun.is_normalized() and noon_b.moon.y < 0.0, "noon: sun high (south), moon below the horizon")
	_check(mid_b.sun.y < -0.3 and mid_b.moon.y > 0.5, "midnight: sun below, moon high")
	_check(DayCycle.body_dirs(0.2).sun.x > 0.0 and DayCycle.body_dirs(0.8).sun.x < 0.0, "sun moves from east (+x) to west (-x)")
	_check(dusk_b.sun.y > 0.0 and DayCycle.body_dirs(0.9).sun.y < 0.0 and DayCycle.body_dirs(0.9).moon.y > 0.0, "after sunset the moon is up")
	_check(DayCycle.body_dirs(0.0).moon.is_equal_approx(DayCycle.body_dirs(1.0).moon), "moon arc wraps at midnight")
	_check(SkyRig.cloud_cover({"dim": 0.0}) < 0.5 and SkyRig.cloud_cover({"dim": 0.65}) == 1.0 and SkyRig.cloud_cover({"dim": 0.3}) > SkyRig.cloud_cover({"dim": 0.0}), "cloud coverage follows the weather dimming")
	_check(SkyRig.clamp_light(Vector3(1, -0.5, 0)).y >= sin(deg_to_rad(SkyRig.MIN_LIGHT_ELEV)) - 0.0001 and SkyRig.clamp_light(Vector3(0, 1, 0)).is_equal_approx(Vector3(0, 1, 0)), "light never shines from below the minimum elevation")
	var rig := SkyRig.new()
	root.add_child(rig)
	rig.on_world_time({"t": 0.0, "day_s": 7200})
	rig.refresh(Time.get_ticks_msec())
	_check(rig.look.night > 0.9 and rig.sun.light_energy < 0.9, "rig at midnight is moonlit")
	rig.set_fixed(true)
	rig.refresh(Time.get_ticks_msec())
	_check(rig.look.sky.is_equal_approx(DayCycle.FIXED.sky), "fixed mode uses FIXED look")
	rig.set_fixed(false)
	rig.apply_quality(Quality.preset(3))
	_check(rig.env.sdfgi_enabled and not rig.env.volumetric_fog_enabled, "ultra enables SDFGI, never volumetric fog")
	rig.apply_quality(Quality.preset(0))
	_check(not rig.env.sdfgi_enabled and not rig.env.ssao_enabled, "low disables them")
	_check(rig.env.fog_mode == Environment.FOG_MODE_DEPTH and rig.env.fog_depth_begin >= 100.0 and rig.env.fog_depth_end >= 500.0, "no scene fog: depth fade starts far and ends at 500 m+")
	_check(rig.env.fog_light_color.is_equal_approx(rig.look.sky) and rig.env.fog_aerial_perspective > 0.9 and rig.env.background_mode == Environment.BG_SKY, "depth fade is tinted with the sky colour (aerial perspective on a physical sky)")
	_check(rig.sky_mat.shader != null and rig.sky_mat.get_shader_parameter("cover") != null, "sky shader is driven by the rig")
	w.on_weather({"kind": "fog", "fade_s": 0.0})
	_check(not w.cur.has("fog"), "weather has no fog field")

	rig.apply_quality(Quality.preset(1))
	var near := OmniLight3D.new()
	near.light_energy = 2.0
	near.add_to_group(SkyRig.NIGHT_LIGHT_GROUP)
	rig.add_child(near)
	var far := []
	for i in 6:
		var l := OmniLight3D.new()
		l.add_to_group(SkyRig.NIGHT_LIGHT_GROUP)
		rig.add_child(l)
		l.position = Vector3(10 + i, 0, 0)
		far.append(l)
	rig.look = DayCycle.sample(0.0)
	rig.update_lights(null)
	var on := 0
	for l in far + [near]:
		on += 1 if l.visible else 0
	_check(on == 4 and near.visible and is_equal_approx(near.light_energy, 2.0), "medium caps night lights at 4, nearest stay on")
	rig.look = DayCycle.sample(0.5)
	rig.update_lights(null)
	_check(not near.visible, "night lights off at noon")

	var fx := WeatherFx.new()
	fx.setup(wr)
	root.add_child(fx)
	fx.apply_quality(Quality.preset(1))
	fx._process(0.016)
	_check(fx.rain.emitting and not fx.snow.emitting and fx.rain.amount == 1000, "storm emits rain only, budget from preset")
	wr.reset()
	fx._process(0.016)
	_check(not fx.rain.emitting, "reset stops rain")
	_check(SkyRig.ring_energy(1.0, Quality.preset(0)) == 0.0 and SkyRig.ring_energy(0.0, Quality.preset(2)) == 0.0 and SkyRig.ring_energy(1.0, Quality.preset(2)) == SkyRig.RING_ENERGY, "light ring: night only, off on Low")
	print("FAILS: %d" % _fails)
	quit(1 if _fails > 0 else 0)
