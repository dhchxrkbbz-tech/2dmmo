class_name ChatBubble
extends Label3D
## Speech bubble above an entity's head; fades out and frees itself.

const LIFETIME := 4.0
const FADE := 0.6
const HEIGHT := 3.0
const MAX_CHARS := 80

var _tween: Tween


## Shows `text` above `view`, replacing any earlier bubble on it. Returns the bubble.
static func show_on(view: Node3D, text: String) -> ChatBubble:
	for c in view.get_children():
		if c is ChatBubble:
			c.queue_free()
	var b := ChatBubble.new()
	b.text = text if text.length() <= MAX_CHARS else text.left(MAX_CHARS - 3) + "..."
	view.add_child(b)
	return b


func _init() -> void:
	billboard = BaseMaterial3D.BILLBOARD_ENABLED
	no_depth_test = true
	pixel_size = 0.006
	font_size = 40
	outline_size = 12
	width = 520.0
	autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	modulate = Color(1, 1, 0.85)
	position.y = HEIGHT


func _ready() -> void:
	_tween = create_tween()
	_tween.tween_interval(LIFETIME - FADE)
	_tween.tween_property(self, "modulate:a", 0.0, FADE)
	_tween.tween_callback(queue_free)
