class_name AudioBuses
extends RefCounted
## Master -> Music / SFX bus layout (default_bus_layout.tres; created here when the layout is missing).

const NAMES := ["Master", "Music", "SFX"]


static func ensure() -> void:
	for n in ["Music", "SFX"]:
		if AudioServer.get_bus_index(n) < 0:
			AudioServer.add_bus()
			var i := AudioServer.bus_count - 1
			AudioServer.set_bus_name(i, n)
			AudioServer.set_bus_send(i, "Master")


## Volume slider value 0..1 -> bus; 0 mutes.
static func set_linear(bus: String, value: float) -> void:
	var i := AudioServer.get_bus_index(bus)
	if i < 0:
		return
	AudioServer.set_bus_mute(i, value <= 0.001)
	AudioServer.set_bus_volume_db(i, linear_to_db(clampf(value, 0.001, 1.0)))
