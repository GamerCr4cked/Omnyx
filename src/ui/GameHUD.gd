class_name GameHUD
extends Control

## 640x360 HUD. Three reserved columns keep the objective, location and Tether
## readout from overlapping, which the Python HUD did on short screens.

var objective_text := "EXPLORE - INTERACT - REMEMBER"
var objective_title := "OBJECTIVE"
var objective_progress := ""
var objective_done := 0
var objective_total := 0
var location_text := ""
var prompt_text := ""
var slot_text := ""
var tether := 100.0
var tether_max := 100.0
var dream := 3.0
var dream_max := 3.0
var health := 20.0
var health_max := 20.0
var mana := 10.0
var mana_max := 10.0
var spell_name := ""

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


func clear_message() -> void:
	_message = ""
	_message_timer = 0.0
	queue_redraw()


func _process(delta: float) -> void:
	if _message_timer > 0.0:
		_message_timer = maxf(0.0, _message_timer - delta)
	queue_redraw()


func _draw() -> void:
	var font := OmnyxType.body()
	var width := size.x

	draw_rect(Rect2(0, 0, width, TOP_H), PANEL)
	draw_line(Vector2(0, TOP_H), Vector2(width, TOP_H), LINE, 1.0)

	draw_string(
		font,
		Vector2(10, 16),
		_clip(objective_title, OBJECTIVE_W - 4.0, 10),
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

	if objective_text != "":
		_draw_objective_card(font)

	_draw_vitals(font)

	if _message != "" and _message_timer > 0.0:
		_draw_message(font, width)

	if prompt_text != "":
		_draw_prompt(font, width)

	draw_rect(Rect2(0, size.y - 20, width, 20), PANEL)
	draw_line(Vector2(0, size.y - 20), Vector2(width, size.y - 20), LINE, 1.0)
	var hint := "WASD MOVE   E USE   J STRIKE"
	if spell_name != "":
		hint += "   K  " + spell_name
	else:
		hint += "   K CAST"
	hint += "   Q WAKE   ESC OMNYX"
	draw_string(
		font,
		Vector2(10, size.y - 6),
		hint,
		HORIZONTAL_ALIGNMENT_LEFT,
		width - 152,
		8,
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


## Compact story card in the space the old mood meters used. Keeps the current
## objective readable without stealing camera space.
func _draw_objective_card(font: Font) -> void:
	var rect := Rect2(10, 32, 250, 56)
	draw_rect(rect, PANEL)
	draw_rect(rect, LINE, false, 1.0)
	draw_rect(Rect2(rect.position, Vector2(3, rect.size.y)), CYAN)
	draw_string(font, Vector2(20, 46), "OBJECTIVE", HORIZONTAL_ALIGNMENT_LEFT, 120, 8, GOLD)

	var lines := _wrap(objective_text.to_upper(), 226.0, 9)
	for index in range(mini(lines.size(), 2)):
		draw_string(
			font,
			Vector2(20, 58 + index * 11),
			str(lines[index]),
			HORIZONTAL_ALIGNMENT_LEFT,
			226.0,
			9,
			BONE
		)

	if objective_total > 0:
		var pip_y := rect.end.y - 10.0
		var shown := mini(objective_total, 12)
		for index in range(shown):
			var filled := index < mini(objective_done, objective_total)
			draw_rect(
				Rect2(20 + index * 10.0, pip_y, 6, 4),
				CYAN if filled else Color(0.16, 0.22, 0.30, 1.0)
			)
		if objective_progress != "":
			draw_string(
				font,
				Vector2(rect.position.x + 118, pip_y + 4),
				objective_progress,
				HORIZONTAL_ALIGNMENT_RIGHT,
				122,
				8,
				MUTED
			)


func _wrap(text: String, max_width: float, font_size: int) -> Array:
	var result: Array = []
	var current := ""
	for word in text.split(" ", false):
		var candidate := word if current == "" else current + " " + word
		if current != "" and OmnyxType.body().get_string_size(candidate, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x > max_width:
			result.append(current)
			current = word
		else:
			current = candidate
	if current != "":
		result.append(current)
	return result


func _draw_vitals(font: Font) -> void:
	var rect := Rect2(10, size.y - 52, 222, 28)
	draw_rect(rect, PANEL)
	draw_rect(rect, LINE, false, 1.0)

	draw_string(font, Vector2(18, rect.position.y + 10), "HP", HORIZONTAL_ALIGNMENT_LEFT, 22, 8, MUTED)
	var hp_bar := Rect2(44, rect.position.y + 4, 110, 6)
	draw_rect(hp_bar, INK)
	var hp_fill := int((hp_bar.size.x - 2.0) * clampf(health / maxf(1.0, health_max), 0.0, 1.0))
	if hp_fill > 0:
		draw_rect(Rect2(hp_bar.position + Vector2(1, 1), Vector2(hp_fill, 4)), ROSE)
	draw_string(
		font,
		Vector2(160, rect.position.y + 10),
		"%d/%d" % [int(round(health)), int(round(health_max))],
		HORIZONTAL_ALIGNMENT_LEFT,
		58,
		8,
		BONE
	)

	draw_string(font, Vector2(18, rect.position.y + 21), "MP", HORIZONTAL_ALIGNMENT_LEFT, 22, 8, MUTED)
	var mp_bar := Rect2(44, rect.position.y + 15, 110, 6)
	draw_rect(mp_bar, INK)
	var mp_fill := int((mp_bar.size.x - 2.0) * clampf(mana / maxf(1.0, mana_max), 0.0, 1.0))
	if mp_fill > 0:
		draw_rect(Rect2(mp_bar.position + Vector2(1, 1), Vector2(mp_fill, 4)), CYAN)
	draw_string(
		font,
		Vector2(160, rect.position.y + 21),
		"%d/%d" % [int(round(mana)), int(round(mana_max))],
		HORIZONTAL_ALIGNMENT_LEFT,
		58,
		8,
		BONE
	)


func _draw_message(font: Font, width: float) -> void:
	var text_width := minf(width - 80.0, 420.0)
	var clipped := _clip(_message, text_width, 10)
	var measured := font.get_string_size(clipped, HORIZONTAL_ALIGNMENT_LEFT, -1, 10)
	var box := Rect2(
		(width - measured.x) * 0.5 - 10.0,
		size.y - 86.0,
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
	var box := Rect2((width - measured.x) * 0.5 - 8.0, size.y - 48.0, measured.x + 16.0, 16.0)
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
	var font := OmnyxType.body()
	if font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x <= max_width:
		return text
	var result := text
	while result.length() > 1:
		result = result.left(result.length() - 1)
		if font.get_string_size(result + "...", HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x <= max_width:
			return result + "..."
	return "..."
