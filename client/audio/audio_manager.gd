extends Node
## Autoload `AudioManager`: sfx by event name and crossfaded music, both from
## res://assets/audio/manifest.json (its `ambience` section is read by Ambience). Menu music until world_enter, then the
## region's track; a track with a `variant_of` twin (forest_isle_action) takes over in combat at the same playback position.

const MANIFEST := "res://assets/audio/manifest.json"
const ASSET_DIR := "res://assets/audio/"
const VOICES := 12
const MIN_GAP_MS := 40
const CROSSFADE_S := 1.5
const SILENT_DB := -60.0
const ARENA_TRACK := "arena_ring"

var manifest := {"sfx": {}, "music": {}, "ambience": {}}
var current_music := ""

var _base_music := ""  ## the region / zone track; `current_music` is its combat variant while fighting
var _combat := false

var _voices: Array[AudioStreamPlayer] = []
var _next_voice := 0
var _streams := {}
var _last_ms := {}
var _music: Array[AudioStreamPlayer] = []  ## [active, idle]
var _fade: Tween


func _ready() -> void:
	AudioBuses.ensure()
	manifest = load_manifest(MANIFEST)
	for i in VOICES:
		var p := AudioStreamPlayer.new()
		p.bus = "SFX"
		add_child(p)
		_voices.append(p)
	for i in 2:
		var p := AudioStreamPlayer.new()
		p.bus = "Music"
		p.volume_db = SILENT_DB
		add_child(p)
		_music.append(p)
	var net := get_node_or_null("/root/Net")
	if net != null:
		net.on("world_enter", func(d: Dictionary) -> void: play_music(music_for(d)))
		net.on("region_change", func(d: Dictionary) -> void: play_music(music_for(d)))
		net.on("char_list_ok", func(_d: Dictionary) -> void: play_music("menu"))
		net.disconnected.connect(func(_c: int, _r: String) -> void: play_music("menu"))
	play_music("menu")


static func load_manifest(path: String) -> Dictionary:
	var out := {"sfx": {}, "music": {}, "ambience": {}}
	if not FileAccess.file_exists(path):
		push_warning("AudioManager: %s missing" % path)
		return out
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if parsed is Dictionary:
		out["sfx"] = parsed.get("sfx", {})
		out["music"] = parsed.get("music", {})
		out["ambience"] = parsed.get("ambience", {})
	return out


## Track id for a world_enter / region_change payload: the region's own track (instance suffix
## stripped), the arena track inside an arena match, else "" (keep playing what is playing).
func music_for(d: Dictionary) -> String:
	var region := str(d.get("region", "")).split("#")[0]
	if manifest.music.has(region):
		return region
	return ARENA_TRACK if d.has("arena") and manifest.music.has(ARENA_TRACK) else ""


## Zone music: plays the zone's own track when the manifest has one, else keeps the current track.
func play_zone_music(zone_id: String) -> bool:
	return manifest.music.has(zone_id) and play_music(zone_id)


func play_sfx(event: String) -> bool:
	var spec: Dictionary = manifest.sfx.get(event, {})
	if spec.is_empty():
		return false
	var now := Time.get_ticks_msec()
	if now - int(_last_ms.get(event, -MIN_GAP_MS)) < MIN_GAP_MS:
		return false
	var stream := _stream(str(spec.get("file", "")), false)
	if stream == null:
		return false
	_last_ms[event] = now
	var p := _voices[_next_voice]
	_next_voice = (_next_voice + 1) % VOICES
	p.stream = stream
	p.volume_db = float(spec.get("volume_db", 0.0))
	var jitter := float(spec.get("pitch_jitter", 0.0))
	p.pitch_scale = 1.0 + randf_range(-jitter, jitter)
	p.play()
	return true


## Crossfades to the region / zone track `id` (its combat variant while fighting). Empty / unknown ids and the current track are ignored.
func play_music(id: String) -> bool:
	if id == "" or not manifest.music.has(id):
		return false
	_base_music = id
	return _switch(_target_track(), false)


## Combat on / off: crossfades to the variant of the current track (and back) at the same playback position.
func set_combat(on: bool) -> void:
	if on == _combat:
		return
	_combat = on
	_switch(_target_track(), true)


func _target_track() -> String:
	if _combat:
		for id: String in manifest.music:
			if manifest.music[id].get("variant_of", "") == _base_music:
				return id
	return _base_music


func _switch(id: String, keep_position: bool) -> bool:
	var spec: Dictionary = manifest.music.get(id, {})
	if id == "" or id == current_music or spec.is_empty():
		return false
	var stream := _stream(str(spec.get("file", "")), true)
	if stream == null:
		return false
	current_music = id
	var incoming := _music[1]
	var outgoing := _music[0]
	_music = [incoming, outgoing]
	incoming.stream = stream
	incoming.volume_db = SILENT_DB
	incoming.play(outgoing.get_playback_position() if keep_position and outgoing.playing else 0.0)
	if _fade != null:
		_fade.kill()
	_fade = create_tween().set_parallel(true)
	_fade.tween_property(incoming, "volume_db", float(spec.get("volume_db", 0.0)), CROSSFADE_S)
	if outgoing.playing:
		_fade.tween_property(outgoing, "volume_db", SILENT_DB, CROSSFADE_S)
		_fade.chain().tween_callback(outgoing.stop)
	return true


func _stream(file: String, loop: bool) -> AudioStream:
	var key := "%s|%s" % [file, loop]
	if _streams.has(key):
		return _streams[key]
	var path := ASSET_DIR + file
	var s: AudioStream = load(path) if ResourceLoader.exists(path) else null
	if s == null:
		push_warning("AudioManager: cannot load %s" % path)
	elif loop and s is AudioStreamOggVorbis:
		s = s.duplicate()
		(s as AudioStreamOggVorbis).loop = true
	_streams[key] = s
	return s
