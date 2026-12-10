class_name StagePlayer
extends Control

## Keyboard-only Stage scene. Reads the existing Exile stage JSON shot list and
## presents a letterboxed dialogue band with a typewriter reveal. No mouse.

signal finished(stage_id: String, on_complete: Dictionary)

const REVEAL_CHARS_PER_SECOND := 52.0
const PANEL_RECT := Rect2(28, 232, 584, 100)

var active := false

var _stage_id := ""
var _title := ""
var _shots: Array = []
var _shot_index := 0
var _speaker := ""
var _full_text := ""
var _revealed := 0.0
var _on_complete: Dictionary = {}


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	hide()


func play(stage_data: Dictionary) -> void:
	if stage_data.is_empty():
		return
	_stage_id = str(stage_data.get("id", ""))
	_title = str(stage_data.get("title", ""))
	_shots = stage_data.get("shots", [])
	_on_complete = stage_data.get("on_complete", {})
	_shot_index = 0
	if _shots.is_empty():
		finished.emit(_stage_id, _on_complete)
		return
	active = true
	show()
	_start_shot()
	queue_redraw()


func _process(delta: float) -> void:
	if not active:
		return

	if _revealed < float(_full_text.length()):
		_revealed = minf(float(_full_text.length()), _revealed + delta * REVEAL_CHARS_PER_SECOND)
		queue_redraw()

	if Input.is_action_just_pressed("stage_advance"):
		_advance()


func _advance() -> void:
	if _revealed < float(_full_text.length()):
		_revealed = float(_full_text.length())
		queue_redraw()
		return
	_shot_index += 1
	if _shot_index >= _shots.size():
		_finish()
		return
	_start_shot()


func _start_shot() -> void:
	var shot: Dictionary = _shots[_shot_index]
	_speaker = str(shot.get("speaker", "narrator")).to_upper()
	_full_text = str(shot.get("text", ""))
	_revealed = 0.0
	queue_redraw()


func _finish() -> void:
	active = false
	hide()
	finished.emit(_stage_id, _on_complete)


func _draw() -> void:
	var font := ThemeDB.fallback_font
	var width := size.x

	draw_rect(Rect2(0, 0, width, size.y), Color(0.005, 0.005, 0.015, 0.62))
	draw_string(font, Vector2(28, 32), _title.to_upper(), HORIZONTAL_ALIGNMENT_LEFT, 560, 11, Color("55d6e8"))

	draw_rect(PANEL_RECT, Color(0.02, 0.025, 0.04, 0.96))
	draw_rect(PANEL_RECT, Color("38566b"), false, 1.0)
	draw_line(Vector2(44, 250), Vector2(596, 250), Color("55d6e8"), 1.0)

	draw_string(font, Vector2(44, 268), _speaker, HORIZONTAL_ALIGNMENT_LEFT, 520, 10, Color("f2c14e"))

	var shown := _full_text.substr(0, int(_revealed))
	draw_multiline_string(
		font,
		Vector2(44, 288),
		shown,
		HORIZONTAL_ALIGNMENT_LEFT,
		548,
		11,
		4,
		Color("e8e4f2")
	)

	draw_string(
		font,
		Vector2(508, 326),
		"%d / %d   ENTER" % [_shot_index + 1, _shots.size()],
		HORIZONTAL_ALIGNMENT_RIGHT,
		84,
		8,
		Color("8da9b8")
	)
