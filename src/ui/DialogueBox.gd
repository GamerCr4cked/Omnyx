class_name OmnyxDialogueBox
extends Control

## Keyboard-only story dialogue. One panel for conversations and readable
## objects: speaker portrait, name plate, word-wrapped typewriter text, optional
## branching choices, and an explicit advance control instead of a timed toast.

signal finished

const PANEL := Rect2(16, 206, 608, 138)
const BODY_WIDTH := 512.0
const BODY_SIZE := 11
const BODY_LINE := 15.0
const MAX_BODY_LINES := 3

const INK := Color("080b10")
const PANEL_BG := Color(0.025, 0.04, 0.065, 0.97)
const LINE := Color("38566b")
const CYAN := Color("55d6e8")
const GOLD := Color("f2c14e")
const BONE := Color("e8e4f2")
const MUTED := Color("8da9b8")

var active := false
var session: OmnyxDialogueSession
var speaker_names: Dictionary = {}
var portraits: Dictionary = {}
var player_name := "Traveler"
var chars_per_second := 58.0

@export var font: FontFile

var _style := "dialogue"
var _visible_chars := 0.0
var _line_total := 0
var _choice_index := 0
var _wrapped: Array = []
var _sfx: OmnyxSfx


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	hide()
	if font == null:
		font = load("res://assets/fonts/silkscreen.ttf") as FontFile
	_sfx = OmnyxSfx.new()
	add_child(_sfx)


func _cue(id: String) -> void:
	if _sfx != null:
		_sfx.play(id)


func open(session_ref: OmnyxDialogueSession, style_name: String = "dialogue") -> void:
	session = session_ref
	_style = style_name
	active = true
	_choice_index = 0
	_visible_chars = 0.0
	_refresh_layout()
	show()
	set_process(true)
	queue_redraw()


func close() -> void:
	if not active:
		return
	active = false
	session = null
	hide()
	set_process(false)
	finished.emit()


func set_text_speed(value: float) -> void:
	chars_per_second = maxf(8.0, value)


func reveal_all() -> void:
	_visible_chars = float(_line_total)
	queue_redraw()


func _process(delta: float) -> void:
	if not active or session == null:
		return

	if _visible_chars < float(_line_total):
		_visible_chars = minf(float(_line_total), _visible_chars + delta * chars_per_second)
		queue_redraw()

	var choices: Array = session.current.get("choices", [])
	if not choices.is_empty() and _revealed():
		if Input.is_action_just_pressed("move_up"):
			_choice_index = wrapi(_choice_index - 1, 0, choices.size())
			_cue("move")
			queue_redraw()
		elif Input.is_action_just_pressed("move_down"):
			_choice_index = wrapi(_choice_index + 1, 0, choices.size())
			_cue("move")
			queue_redraw()

	if Input.is_action_just_pressed("dialogue_advance"):
		_advance()


func _advance() -> void:
	if session == null or session.finished:
		close()
		return
	if not _revealed():
		reveal_all()
		_cue("blip")
		return

	var choices: Array = session.current.get("choices", [])
	if not choices.is_empty():
		if not session.advance(_choice_index):
			return
		_cue("confirm")
	else:
		session.advance()
		_cue("blip")

	if session.finished:
		close()
		return
	_choice_index = 0
	_visible_chars = 0.0
	_refresh_layout()
	queue_redraw()


func _revealed() -> bool:
	return _visible_chars >= float(_line_total)


func _refresh_layout() -> void:
	_wrapped.clear()
	_line_total = 0
	if session == null or session.current.is_empty():
		return
	var text := str(session.current.get("text", ""))
	_wrapped = _wrap_text(text, BODY_WIDTH, BODY_SIZE)
	for line in _wrapped:
		_line_total += str(line).length()


func _wrap_text(text: String, max_width: float, font_size: int) -> Array:
	var f: Font = font if font != null else OmnyxType.body()
	var result: Array = []
	for paragraph in text.split("\n"):
		var current := ""
		for word in paragraph.split(" ", false):
			var candidate := word if current == "" else current + " " + word
			if current != "" and f.get_string_size(candidate, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x > max_width:
				result.append(current)
				current = word
			else:
				current = candidate
		result.append(current)
	if result.is_empty():
		result.append("")
	return result


func _draw() -> void:
	if not active or session == null or session.current.is_empty():
		return

	var f := font if font != null else OmnyxType.body()
	var speaker := str(session.current.get("speaker", "narrator"))
	var accent := _accent_for(speaker)
	var name := _speaker_label(speaker)

	draw_rect(Rect2(0, 0, size.x, size.y), Color(0.005, 0.006, 0.015, 0.42))

	draw_rect(PANEL, PANEL_BG)
	draw_rect(PANEL, LINE, false, 1.0)
	draw_line(PANEL.position + Vector2(12, 1), PANEL.position + Vector2(116, 1), accent, 2.0)
	draw_line(
		PANEL.position + Vector2(12, PANEL.size.y - 1),
		PANEL.position + Vector2(PANEL.size.x - 12, PANEL.size.y - 1),
		Color(0.12, 0.20, 0.28, 0.85),
		1.0
	)

	_draw_portrait(speaker, accent)

	var name_rect := Rect2(PANEL.position + Vector2(72, 10), Vector2(210, 21))
	draw_rect(name_rect, Color(0.055, 0.085, 0.115, 0.95))
	draw_line(
		name_rect.position + Vector2(0, name_rect.size.y),
		name_rect.position + Vector2(name_rect.size.x, name_rect.size.y),
		accent,
		1.0
	)
	draw_string(
		f,
		name_rect.position + Vector2(8, 14),
		name,
		HORIZONTAL_ALIGNMENT_LEFT,
		name_rect.size.x - 12,
		10,
		BONE
	)

	var body_origin := PANEL.position + Vector2(72, 39)
	var remaining := int(floor(_visible_chars))
	var line_y := body_origin.y
	var visible_lines := 0
	for raw_line in _wrapped:
		if visible_lines >= MAX_BODY_LINES:
			break
		var line := str(raw_line)
		var shown := line.substr(0, mini(remaining, line.length()))
		draw_string(
			f,
			Vector2(body_origin.x, line_y),
			shown,
			HORIZONTAL_ALIGNMENT_LEFT,
			BODY_WIDTH,
			BODY_SIZE,
			BONE
		)
		remaining -= line.length() + 1
		line_y += BODY_LINE
		visible_lines += 1

	var choices: Array = session.current.get("choices", [])
	if not choices.is_empty() and _revealed():
		_draw_choices(f, choices, body_origin.x, maxf(line_y + 4.0, PANEL.position.y + 72.0))
	else:
		_draw_footer(f, accent)


func _draw_portrait(speaker: String, accent: Color) -> void:
	var frame := Rect2(PANEL.position + Vector2(16, 36), Vector2(48, 48))
	draw_rect(frame, Color(0.01, 0.015, 0.025, 0.9))
	draw_rect(frame, Color(accent.r, accent.g, accent.b, 0.45), false, 1.0)

	if _style == "note":
		_draw_note_icon(frame, accent)
		return
	if speaker in ["", "narrator", "nature"]:
		_draw_rune(frame, accent)
		return

	var portrait = portraits.get(speaker, null)
	if not (portrait is Dictionary):
		_draw_rune(frame, accent)
		return
	var texture: Texture2D = portrait.get("texture", null)
	if texture == null:
		_draw_rune(frame, accent)
		return
	var columns := maxi(1, int(portrait.get("columns", 1)))
	var rows := maxi(1, int(portrait.get("rows", 1)))
	var frame_index := clampi(int(portrait.get("frame", 1)), 0, columns * rows - 1)
	var cell_size := Vector2(texture.get_width() / float(columns), texture.get_height() / float(rows))
	var source := Rect2(
		Vector2(frame_index % columns, int(frame_index / columns)) * cell_size,
		cell_size
	)
	var inner := frame.grow(-4.0)
	draw_texture_rect_region(texture, inner, source)


func _draw_note_icon(frame: Rect2, accent: Color) -> void:
	var page := frame.grow(-11.0)
	draw_rect(page, Color("cabf9a"))
	draw_rect(page, Color("6f644a"), false, 1.0)
	for row in range(3):
		var y := page.position.y + 8.0 + row * 7.0
		draw_line(
			Vector2(page.position.x + 6.0, y),
			Vector2(page.end.x - 6.0, y),
			Color(0.24, 0.22, 0.18, 0.75),
			1.0
		)
	draw_circle(page.position + Vector2(page.size.x - 1.0, 1.0), 4.0, accent)


func _draw_rune(frame: Rect2, accent: Color) -> void:
	var centre := frame.get_center()
	draw_circle(centre, 17.0, Color(0.03, 0.055, 0.075, 0.95))
	draw_arc(centre, 13.0, 0.0, TAU, 24, Color(accent.r, accent.g, accent.b, 0.85), 1.0)
	draw_arc(centre, 8.0, -PI * 0.5, PI * 1.15, 18, Color(accent.r, accent.g, accent.b, 0.55), 1.0)
	draw_circle(centre, 3.0, accent)


func _draw_choices(f: Font, choices: Array, x: float, start_y: float) -> void:
	var row_height := 17.0
	var available := (PANEL.end.y - 24.0) - start_y
	var rows := mini(choices.size(), maxi(1, int(available / row_height)))
	var y := start_y
	for position in range(rows):
		var selected := position == _choice_index
		if selected:
			draw_rect(
				Rect2(Vector2(x - 4.0, y - 11.0), Vector2(BODY_WIDTH + 8.0, row_height - 2.0)),
				Color(0.08, 0.16, 0.20, 0.95)
			)
			draw_line(Vector2(x - 4.0, y - 11.0), Vector2(x - 4.0, y + 3.0), CYAN, 2.0)
		var prefix := "> " if selected else "  "
		draw_string(
			f,
			Vector2(x, y),
			prefix + str(choices[position].get("text", "")),
			HORIZONTAL_ALIGNMENT_LEFT,
			BODY_WIDTH,
			10 if selected else 9,
			BONE if selected else MUTED
		)
		y += row_height
	draw_string(
		f,
		Vector2(PANEL.position.x + PANEL.size.x - 218.0, PANEL.end.y - 8.0),
		"W/S  SELECT     E  CONFIRM",
		HORIZONTAL_ALIGNMENT_RIGHT,
		204,
		8,
		MUTED
	)


func _draw_footer(f: Font, accent: Color) -> void:
	var hint := "E  REVEAL" if not _revealed() else "E / ENTER  CONTINUE"
	draw_string(
		f,
		Vector2(PANEL.position.x + PANEL.size.x - 190.0, PANEL.end.y - 8.0),
		hint,
		HORIZONTAL_ALIGNMENT_RIGHT,
		176,
		8,
		MUTED
	)
	if _revealed():
		var pulse := 0.55 + 0.45 * absf(sin(Time.get_ticks_msec() / 420.0))
		var arrow := PANEL.position + Vector2(PANEL.size.x - 11.0, PANEL.size.y - 13.0)
		draw_colored_polygon(
			PackedVector2Array([
				arrow + Vector2(-4, -3),
				arrow + Vector2(4, -3),
				arrow + Vector2(0, 2),
			]),
			Color(accent.r, accent.g, accent.b, pulse)
		)


func _speaker_label(speaker: String) -> String:
	if speaker in ["", "narrator"]:
		return "NARRATION"
	if speaker == "note":
		return "NOTE"
	if speaker == "nature":
		return "NATURE"
	if speaker_names.has(speaker):
		return str(speaker_names[speaker]).to_upper()
	return speaker.replace("_", " ").to_upper()


func _accent_for(speaker: String) -> Color:
	if speaker in ["", "narrator"]:
		return MUTED
	if speaker == "note":
		return GOLD
	if speaker == "nature":
		return Color("6fbf73")
	return CYAN
