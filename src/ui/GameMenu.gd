class_name OmnyxGameMenu
extends Control

## Story-mode menu with dedicated Quest, Map and Settings screens.
##
## Q / M / O open the matching page directly; Esc closes. The screen is drawn at
## the 640x360 logical size and never asks the player to use a mouse.

signal closed
signal save_requested
signal text_speed_changed(index: int)
signal fullscreen_changed(enabled: bool)

const PAGES := ["QUEST", "MAP", "SETTINGS"]
const TEXT_SPEEDS := ["SLOW", "NORMAL", "FAST"]

const HEADER_H := 40.0
const RAIL_W := 148.0
const CONTENT := Rect2(158, 50, 466, 266)

const INK := Color("080b10")
const PANEL := Color(0.025, 0.04, 0.065, 0.98)
const RAIL := Color(0.015, 0.025, 0.045, 0.98)
const LINE := Color("38566b")
const CYAN := Color("55d6e8")
const GOLD := Color("f2c14e")
const BONE := Color("e8e4f2")
const MUTED := Color("8da9b8")
const ROSE := Color("d45c6e")
const GREEN := Color("6fbf73")

var active := false
var page := "QUEST"

var story: OmnyxStoryDirector
var current_map: OmnyxMap
var current_location := ""
var visited: Array = []
var text_speed_index := 1
var fullscreen := false

var _row := 0
var _scroll := 0
var _notice := ""
var _notice_timer := 0.0


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	hide()


func set_context(
	story_ref: OmnyxStoryDirector,
	map_ref: OmnyxMap,
	location_label: String,
	visited_entries: Array,
	speed_index: int,
	fullscreen_on: bool
) -> void:
	story = story_ref
	current_map = map_ref
	current_location = location_label
	visited = visited_entries
	text_speed_index = clampi(speed_index, 0, TEXT_SPEEDS.size() - 1)
	fullscreen = fullscreen_on


func open_page(page_id: String) -> void:
	page = page_id if PAGES.has(page_id) else "QUEST"
	_row = 0
	_scroll = 0
	_notice = ""
	_notice_timer = 0.0
	active = true
	show()
	queue_redraw()


func close() -> void:
	if not active:
		return
	active = false
	hide()
	closed.emit()


func notify(text: String) -> void:
	_notice = text
	_notice_timer = 2.6
	queue_redraw()


func _process(delta: float) -> void:
	if not active:
		return
	if _notice_timer > 0.0:
		_notice_timer = maxf(0.0, _notice_timer - delta)
		queue_redraw()

	if Input.is_action_just_pressed("menu_back"):
		close()
		return
	if Input.is_action_just_pressed("quest") and page != "QUEST":
		page = "QUEST"
		_row = 0
		queue_redraw()
	elif Input.is_action_just_pressed("map_screen") and page != "MAP":
		page = "MAP"
		_row = 0
		queue_redraw()
	elif Input.is_action_just_pressed("settings_screen") and page != "SETTINGS":
		page = "SETTINGS"
		_row = 0
		queue_redraw()

	if Input.is_action_just_pressed("move_up"):
		_move_selection(-1)
	elif Input.is_action_just_pressed("move_down"):
		_move_selection(1)

	if page == "SETTINGS":
		_handle_settings()


func _move_selection(direction: int) -> void:
	if page == "SETTINGS":
		_row = wrapi(_row + direction, 0, 4)
	else:
		var limit := maxi(1, _scroll_limit())
		_scroll = clampi(_scroll + direction, 0, limit)
	queue_redraw()


func _handle_settings() -> void:
	if Input.is_action_just_pressed("move_left"):
		if _row == 0:
			text_speed_index = wrapi(text_speed_index - 1, 0, TEXT_SPEEDS.size())
			text_speed_changed.emit(text_speed_index)
		elif _row == 1:
			fullscreen = not fullscreen
			fullscreen_changed.emit(fullscreen)
		queue_redraw()
	elif Input.is_action_just_pressed("move_right"):
		if _row == 0:
			text_speed_index = wrapi(text_speed_index + 1, 0, TEXT_SPEEDS.size())
			text_speed_changed.emit(text_speed_index)
		elif _row == 1:
			fullscreen = not fullscreen
			fullscreen_changed.emit(fullscreen)
		queue_redraw()

	if Input.is_action_just_pressed("menu_confirm"):
		if _row == 1:
			fullscreen = not fullscreen
			fullscreen_changed.emit(fullscreen)
		elif _row == 2:
			save_requested.emit()
		elif _row == 3:
			close()
		queue_redraw()


func _scroll_limit() -> int:
	if page == "MAP":
		return maxi(0, visited.size() - 7)
	if page == "QUEST" and story != null:
		return maxi(0, story.completed_beats().size() - 7)
	return 0


func _draw() -> void:
	if not active:
		return
	var font := ThemeDB.fallback_font

	draw_rect(Rect2(0, 0, size.x, size.y), INK)
	draw_rect(Rect2(0, 0, size.x, HEADER_H), Color(0.035, 0.055, 0.085, 0.98))
	draw_line(Vector2(0, HEADER_H), Vector2(size.x, HEADER_H), LINE, 1.0)
	draw_string(font, Vector2(18, 26), "OMNYX", HORIZONTAL_ALIGNMENT_LEFT, 120, 16, CYAN)
	draw_string(font, Vector2(104, 25), "STORY MODE", HORIZONTAL_ALIGNMENT_LEFT, 130, 9, MUTED)
	draw_string(
		font,
		Vector2(300, 25),
		_page_title(),
		HORIZONTAL_ALIGNMENT_RIGHT,
		322,
		11,
		GOLD
	)

	_draw_rail(font)
	_draw_content(font)

	draw_rect(Rect2(0, size.y - 24, size.x, 24), Color(0.02, 0.035, 0.055, 1.0))
	draw_line(Vector2(0, size.y - 24), Vector2(size.x, size.y - 24), LINE, 1.0)
	draw_string(
		font,
		Vector2(16, size.y - 8),
		"W/S  SELECT     A/D  CHANGE     E  CONFIRM     ESC  CLOSE",
		HORIZONTAL_ALIGNMENT_LEFT,
		460,
		8,
		MUTED
	)
	if _notice_timer > 0.0 and _notice != "":
		draw_string(
			font,
			Vector2(480, size.y - 8),
			_notice,
			HORIZONTAL_ALIGNMENT_RIGHT,
			144,
			8,
			GREEN
		)


func _draw_rail(font: Font) -> void:
	draw_rect(Rect2(0, HEADER_H, RAIL_W, size.y - HEADER_H - 24), RAIL)
	draw_line(Vector2(RAIL_W, HEADER_H), Vector2(RAIL_W, size.y - 24), LINE, 1.0)

	var entries := [
		["QUEST", "Q", "MAIN STORY"],
		["MAP", "M", "PLACES"],
		["SETTINGS", "O", "OPTIONS"],
	]
	var y := 78.0
	for entry in entries:
		var selected: bool = page == entry[0]
		var box := Rect2(10, y - 20, RAIL_W - 20, 42)
		if selected:
			draw_rect(box, Color(0.06, 0.12, 0.16, 0.98))
			draw_line(box.position, box.position + Vector2(0, box.size.y), CYAN, 2.0)
		draw_string(
			font,
			box.position + Vector2(12, 16),
			str(entry[0]),
			HORIZONTAL_ALIGNMENT_LEFT,
			box.size.x - 20,
			11,
			BONE if selected else MUTED
		)
		draw_string(
			font,
			box.position + Vector2(12, 31),
			str(entry[2]),
			HORIZONTAL_ALIGNMENT_LEFT,
			box.size.x - 20,
			8,
			CYAN if selected else Color("546777")
		)
		draw_string(
			font,
			box.position + Vector2(box.size.x - 21, 19),
			str(entry[1]),
			HORIZONTAL_ALIGNMENT_RIGHT,
			16,
			10,
			GOLD
		)
		y += 56.0

	draw_string(
		font,
		Vector2(16, size.y - 44),
		"ONE PATH.",
		HORIZONTAL_ALIGNMENT_LEFT,
		RAIL_W - 30,
		8,
		Color("546777")
	)
	draw_string(
		font,
		Vector2(16, size.y - 34),
		"ONE PURPOSE.",
		HORIZONTAL_ALIGNMENT_LEFT,
		RAIL_W - 30,
		8,
		Color("546777")
	)


func _draw_content(font: Font) -> void:
	draw_rect(CONTENT, PANEL)
	draw_rect(CONTENT, LINE, false, 1.0)
	match page:
		"MAP":
			_draw_map_page(font)
		"SETTINGS":
			_draw_settings_page(font)
		_:
			_draw_quest_page(font)


func _draw_quest_page(font: Font) -> void:
	if story == null:
		draw_string(font, CONTENT.position + Vector2(18, 32), "NO STORY DATA", HORIZONTAL_ALIGNMENT_LEFT, 400, 12, ROSE)
		return

	var x := CONTENT.position.x + 18.0
	var y := CONTENT.position.y + 24.0
	draw_string(font, Vector2(x, y), story.title.to_upper(), HORIZONTAL_ALIGNMENT_LEFT, 430, 12, BONE)
	draw_string(
		font,
		Vector2(x, y + 16),
		story.progress_text(),
		HORIZONTAL_ALIGNMENT_LEFT,
		220,
		8,
		MUTED
	)
	draw_string(
		font,
		Vector2(x + 300, y + 16),
		"ARC I",
		HORIZONTAL_ALIGNMENT_RIGHT,
		130,
		8,
		GOLD
	)

	var card := Rect2(x, y + 28, 426, 64)
	draw_rect(card, Color(0.045, 0.075, 0.105, 0.95))
	draw_rect(card, Color(0.22, 0.40, 0.48, 0.9), false, 1.0)
	draw_line(card.position, card.position + Vector2(0, card.size.y), GOLD, 2.0)
	draw_string(font, card.position + Vector2(12, 15), "CURRENT OBJECTIVE", HORIZONTAL_ALIGNMENT_LEFT, 390, 8, GOLD)
	var objective := _clip(story.current_objective(), 396, 10)
	draw_string(font, card.position + Vector2(12, 34), objective, HORIZONTAL_ALIGNMENT_LEFT, 396, 10, BONE)
	if story.index < story.total_beats():
		draw_string(
			font,
			card.position + Vector2(12, 52),
			"Next: " + _clip(story.current_title(), 396, 9),
			HORIZONTAL_ALIGNMENT_LEFT,
			396,
			9,
			MUTED
		)

	var list_y := card.end.y + 18.0
	draw_string(font, Vector2(x, list_y), "STORY BEATS", HORIZONTAL_ALIGNMENT_LEFT, 200, 8, MUTED)
	list_y += 12.0

	var beats: Array = story.beats
	var start := _scroll
	for position in range(start, beats.size()):
		if list_y > CONTENT.end.y - 22.0:
			break
		var beat: Dictionary = beats[position]
		var state := "DONE" if position < story.index else ("NOW" if position == story.index else "NEXT")
		var colour := GREEN if position < story.index else (GOLD if position == story.index else MUTED)
		draw_string(
			font,
			Vector2(x, list_y),
			state,
			HORIZONTAL_ALIGNMENT_LEFT,
			32,
			8,
			colour
		)
		draw_string(
			font,
			Vector2(x + 40, list_y),
			_clip(str(beat.get("title", "")), 370, 9),
			HORIZONTAL_ALIGNMENT_LEFT,
			370,
			9,
			BONE if position == story.index else MUTED
		)
		list_y += 18.0


func _draw_map_page(font: Font) -> void:
	var x := CONTENT.position.x + 18.0
	var y := CONTENT.position.y + 24.0
	draw_string(font, Vector2(x, y), "CURRENT LOCATION", HORIZONTAL_ALIGNMENT_LEFT, 260, 8, MUTED)
	draw_string(font, Vector2(x, y + 18), current_location.to_upper(), HORIZONTAL_ALIGNMENT_LEFT, 260, 12, CYAN)

	draw_string(font, Vector2(x, y + 48), "VISITED PLACES", HORIZONTAL_ALIGNMENT_LEFT, 200, 8, MUTED)
	var list_y := y + 62.0
	var start := _scroll
	for position in range(start, visited.size()):
		if list_y > CONTENT.end.y - 18.0:
			break
		var entry: Dictionary = visited[position]
		var here := str(entry.get("id", "")) == str(current_map.id if current_map != null else "")
		draw_circle(Vector2(x + 4, list_y - 4), 2.5, CYAN if here else Color("546777"))
		draw_string(
			font,
			Vector2(x + 14, list_y),
			_clip(str(entry.get("name", entry.get("id", ""))), 140, 9),
			HORIZONTAL_ALIGNMENT_LEFT,
			140,
			9,
			BONE if here else MUTED
		)
		list_y += 18.0
	if visited.is_empty():
		draw_string(font, Vector2(x + 14, list_y), "No places recorded yet.", HORIZONTAL_ALIGNMENT_LEFT, 160, 9, MUTED)

	_draw_minimap(font, Rect2(x + 196, y + 40, 236, 180))


func _draw_minimap(font: Font, box: Rect2) -> void:
	draw_rect(box, Color(0.01, 0.02, 0.03, 1.0))
	draw_rect(box, LINE, false, 1.0)
	if current_map == null:
		draw_string(font, box.position + Vector2(12, 22), "NO MAP DATA", HORIZONTAL_ALIGNMENT_LEFT, 200, 9, MUTED)
		return
	var usable := box.grow(-10.0)
	var scale := minf(usable.size.x / float(current_map.width), usable.size.y / float(current_map.height))
	var origin := usable.position + (usable.size - Vector2(current_map.width, current_map.height) * scale) * 0.5

	for ty in range(current_map.height):
		for tx in range(current_map.width):
			var index := ty * current_map.width + tx
			var colour := _tile_colour(current_map, index)
			if int(current_map.collision[index]) != 0:
				colour = colour.darkened(0.42)
			draw_rect(
				Rect2(origin + Vector2(tx, ty) * scale, Vector2(scale, scale)),
				colour
			)

	for raw_door in current_map.doors.values():
		draw_rect(
			Rect2(
				origin + Vector2(int(raw_door.get("x", 0)), int(raw_door.get("y", 0))) * scale,
				Vector2(maxf(2.0, scale), maxf(2.0, scale))
			),
			GOLD
		)
	for raw_object in current_map.objects:
		var kind := str(raw_object.get("type", ""))
		var colour := Color(0, 0, 0, 0)
		if kind in ["npc", "companion"]:
			colour = CYAN
		elif kind == "enemy":
			colour = ROSE
		elif kind in ["bed", "campfire"]:
			colour = GREEN
		else:
			continue
		draw_rect(
			Rect2(
				origin + Vector2(int(raw_object.get("x", 0)), int(raw_object.get("y", 0))) * scale,
				Vector2(maxf(2.0, scale), maxf(2.0, scale))
			),
			colour
		)

	draw_string(
		font,
		box.position + Vector2(10, box.size.y - 8),
		"%d x %d   %s" % [current_map.width, current_map.height, current_location.to_upper()],
		HORIZONTAL_ALIGNMENT_LEFT,
		box.size.x - 20,
		8,
		MUTED
	)


func _tile_colour(map: OmnyxMap, index: int) -> Color:
	var value := -1
	if index >= 0 and index < map.ground.size():
		value = int(map.ground[index])
	var name := ""
	if value >= 0 and value < map.palette.size():
		name = str(map.palette[value])
	if name.contains("path") or name.contains("road"):
		return Color("8c7a55")
	if name.contains("grass") or name.contains("moss"):
		return Color("35553a")
	if name.contains("wood"):
		return Color("5e4532")
	if name.contains("wall"):
		return Color("3c414d")
	if name.contains("water"):
		return Color("31556b")
	if name.contains("floor"):
		return Color("4b4a55")
	return Color("26313a")


func _draw_settings_page(font: Font) -> void:
	var x := CONTENT.position.x + 18.0
	var y := CONTENT.position.y + 24.0
	draw_string(font, Vector2(x, y), "SETTINGS", HORIZONTAL_ALIGNMENT_LEFT, 240, 11, BONE)
	draw_string(font, Vector2(x, y + 14), "Story Mode options apply immediately.", HORIZONTAL_ALIGNMENT_LEFT, 400, 8, MUTED)

	var rows := [
		["TEXT SPEED", TEXT_SPEEDS[text_speed_index]],
		["FULLSCREEN", "ON" if fullscreen else "OFF"],
		["SAVE GAME", "WRITE SLOT"],
		["CLOSE MENU", "RETURN"],
	]
	var row_y := y + 44.0
	for position in range(rows.size()):
		var selected := position == _row
		var rect := Rect2(x, row_y - 16, 426, 30)
		if selected:
			draw_rect(rect, Color(0.06, 0.12, 0.16, 0.95))
			draw_line(rect.position, rect.position + Vector2(0, rect.size.y), CYAN, 2.0)
		draw_string(
			font,
			rect.position + Vector2(12, 15),
			str(rows[position][0]),
			HORIZONTAL_ALIGNMENT_LEFT,
			250,
			10,
			BONE
		)
		draw_string(
			font,
			rect.position + Vector2(280, 15),
			str(rows[position][1]),
			HORIZONTAL_ALIGNMENT_RIGHT,
			130,
			9,
			GOLD if selected else MUTED
		)
		if selected and position < 2:
			draw_string(
				font,
				rect.position + Vector2(256, 15),
				"< >",
				HORIZONTAL_ALIGNMENT_LEFT,
				24,
				9,
				CYAN
			)
		row_y += 36.0

	draw_string(
		font,
		Vector2(x, CONTENT.end.y - 14),
		"Text speed changes dialogue and Stage text.",
		HORIZONTAL_ALIGNMENT_LEFT,
		420,
		8,
		MUTED
	)


func _page_title() -> String:
	match page:
		"MAP":
			return "MAP"
		"SETTINGS":
			return "SETTINGS"
		_:
			return "QUEST"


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
