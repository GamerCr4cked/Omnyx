class_name GameHUD
extends Control

## 640x360 HUD. Three reserved columns keep the objective, location and Tether
## readout from overlapping, which the Python HUD did on short screens.

var objective_text := "EXPLORE - INTERACT - REMEMBER"
var location_text := ""
var prompt_text := ""
var slot_text := ""
var tether := 100.0
var tether_max := 100.0
var dream := 5.0
var dream_max := 5.0

var companion_visible := false
var companion_name := ""
var mood_values: Dictionary = {}

var _message := ""
var _message_timer := 0.0

const TOP_H := 24.0
const OBJECTIVE_W := 230.0
const LOCATION_X := 246.0
const LOCATION_W := 172.0
const READOUT_X := 426.0
const READOUT_W := 204.0

const INK := Color("0b0a10")
const PANEL := Color(0.035, 0.055, 0.082, 0.88)
const LINE := Color("38566b")
const CYAN := Color("55d6e8")
const BONE := Color("d8d4e8")
const MUTED := Color("8da9b8")
const GOLD := Color("f2c14e")
const ROSE := Color("d45c6e")
const WARN := Color("e0b84a")


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func show_message(text: String, seconds: float = 3.0) -> void:
	_message = text
	_message_timer = maxf(0.2, seconds)
	queue_redraw()


func _process(delta: float) -> void:
	if _message_timer > 0.0:
		_message_timer = maxf(0.0, _message_timer - delta)
	queue_redraw()


func _draw() -> void:
	var font := ThemeDB.fallback_font
	var width := size.x

	draw_rect(Rect2(0, 0, width, TOP_H), PANEL)
	draw_line(Vector2(0, TOP_H), Vector2(width, TOP_H), LINE, 1.0)

	draw_string(
		font,
		Vector2(10, 16),
		_clip(objective_text, OBJECTIVE_W - 4.0, 10),
		HORIZONTAL_ALIGNMENT_LEFT,
		OBJECTIVE_W - 4.0,
		10,
		BONE
	)
	draw_string(
		font,
		Vector2(LOCATION_X, 16),
		_clip(location_text, LOCATION_W, 10),
		HORIZONTAL_ALIGNMENT_CENTER,
		LOCATION_W,
		10,
		CYAN
	)
	draw_string(
		font,
		Vector2(READOUT_X, 16),
		"TETHER %d   DREAM %d" % [int(round(tether)), int(round(dream))],
		HORIZONTAL_ALIGNMENT_RIGHT,
		READOUT_W,
		10,
		GOLD
	)

	if companion_visible:
		_draw_mood_panel(font)

	if _message != "" and _message_timer > 0.0:
		_draw_message(font, width)

	if prompt_text != "":
		_draw_prompt(font, width)

	draw_rect(Rect2(0, size.y - 20, width, 20), PANEL)
	draw_line(Vector2(0, size.y - 20), Vector2(width, size.y - 20), LINE, 1.0)
	draw_string(
		font,
		Vector2(10, size.y - 6),
		"WASD / ARROWS  MOVE     E  INTERACT / DREAM     Q  WAKE     F11  FULLSCREEN",
		HORIZONTAL_ALIGNMENT_LEFT,
		width - 20,
		9,
		MUTED
	)
	if slot_text != "":
		draw_string(
			font,
			Vector2(width - 132, size.y - 6),
			slot_text,
			HORIZONTAL_ALIGNMENT_RIGHT,
			120,
			9,
			MUTED
		)


func _draw_mood_panel(font: Font) -> void:
	var rect := Rect2(10, 32, 176, 48)
	draw_rect(rect, PANEL)
	draw_rect(rect, LINE, false, 1.0)
	draw_string(font, Vector2(18, 46), companion_name, HORIZONTAL_ALIGNMENT_LEFT, 130, 9, CYAN)

	var rows := [
		["trust", "TRUST", Color("6fbf73")],
		["warmth", "WARM", Color("f2c14e")],
		["tension", "TENSE", ROSE],
	]
	var y := 52.0
	for row in rows:
		var key := str(row[0])
		draw_string(font, Vector2(18, y + 6), str(row[1]), HORIZONTAL_ALIGNMENT_LEFT, 38, 8, MUTED)
		var value := int(mood_values.get(key, 0))
		var bar := Rect2(60, y, 112, 6)
		draw_rect(bar, INK)
		if value > 0:
			draw_rect(Rect2(bar.position, Vector2(bar.size.x * clampf(float(value) / 10.0, 0.0, 1.0), bar.size.y)), row[2])
		draw_string(font, Vector2(176, y + 6), "%d" % value, HORIZONTAL_ALIGNMENT_RIGHT, 8, 8, BONE)
		y += 10.0


func _draw_message(font: Font, width: float) -> void:
	var text_width := minf(width - 80.0, 420.0)
	var clipped := _clip(_message, text_width, 10)
	var measured := font.get_string_size(clipped, HORIZONTAL_ALIGNMENT_LEFT, -1, 10)
	var box := Rect2(
		(width - measured.x) * 0.5 - 10.0,
		size.y - 58.0,
		measured.x + 20.0,
		18.0
	)
	draw_rect(box, Color(0.02, 0.03, 0.05, 0.92))
	draw_rect(box, LINE, false, 1.0)
	draw_string(
		font,
		Vector2(box.position.x + 10.0, box.position.y + 13.0),
		clipped,
		HORIZONTAL_ALIGNMENT_LEFT,
		text_width,
		10,
		BONE
	)


func _draw_prompt(font: Font, width: float) -> void:
	var measured := font.get_string_size(prompt_text, HORIZONTAL_ALIGNMENT_LEFT, -1, 9)
	var box := Rect2((width - measured.x) * 0.5 - 8.0, size.y - 42.0, measured.x + 16.0, 16.0)
	draw_rect(box, Color(0.02, 0.03, 0.05, 0.9))
	draw_rect(box, LINE, false, 1.0)
	draw_string(
		font,
		Vector2(box.position.x + 8.0, box.position.y + 12.0),
		prompt_text,
		HORIZONTAL_ALIGNMENT_LEFT,
		measured.x,
		9,
		WARN
	)


func _clip(text: String, max_width: float, font_size: int) -> String:
	var font := ThemeDB.fallback_font
	if font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x <= max_width:
		return text
	var result := text
	while result.length() > 1:
		result = result.left(result.length() - 1)
		if font.get_string_size(result + "...", HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x <= max_width:
			return result + "..."
	return "..."
