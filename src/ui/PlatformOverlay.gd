class_name OmnyxPlatformOverlay
extends Control

## Platform-level pause menu drawn above every running game.
##
## The Omnyx mark stays in the corner of the screen. Clicking it or pressing Esc
## opens this overlay, which owns the platform-wide actions: resume, display and
## audio settings, leave the game, and quit Omnyx. It never mentions a specific
## game id, so any package gets the same menu.

signal opened
signal closed
signal leave_requested
signal quit_requested

const DEFAULT_SETTINGS_PATH := "user://omnyx_settings.cfg"
const PANEL_SIZE := Vector2(348, 244)
const LOGO_SIZE := Vector2(64, 20)
const ROW_H := 24.0
const ROW_GAP := 6.0
const ROW_TOP := 92.0

const PANEL := Color(0.025, 0.04, 0.065, 0.985)
const LINE := Color("38566b")
const CYAN := Color("55d6e8")
const GOLD := Color("f2c14e")
const BONE := Color("e8e4f2")
const MUTED := Color("8da9b8")
const ROSE := Color("d45c6e")

const ROOT_ITEMS := [
	["resume", "RESUME", "RETURN TO THE GAME"],
	["settings", "SETTINGS", "DISPLAY + AUDIO"],
	["leave", "LEAVE GAME", "SAVE AND RETURN TO LIBRARY"],
	["quit", "QUIT OMNYX", "CLOSE THE PLATFORM"],
]
const SETTINGS_ITEMS := [
	["fullscreen", "FULLSCREEN", "ON"],
	["volume", "MASTER VOLUME", "80%"],
	["back", "BACK", "RETURN TO MENU"],
]

var active := false
var page := "ROOT"
var selected_index := 0
var confirm_action := ""
var hover_index := -1

var game_title := ""
var game_version := ""
var settings_path := DEFAULT_SETTINGS_PATH
var fullscreen := false
var master_volume := 80
var _sfx: OmnyxSfx
var logo_visible := true:
	set(value):
		if logo_visible == value:
			return
		logo_visible = value
		queue_redraw()


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	mouse_filter = Control.MOUSE_FILTER_STOP
	fullscreen = _window_fullscreen()
	_load_settings()
	_apply_audio()
	if fullscreen:
		_apply_window_mode()
	_sfx = OmnyxSfx.new()
	add_child(_sfx)


func _cue(id: String) -> void:
	if _sfx != null:
		_sfx.play(id)


func set_game_info(title: String, version: String) -> void:
	game_title = title
	game_version = version


func open(page_id: String = "ROOT") -> void:
	if active:
		return
	active = true
	page = "SETTINGS" if page_id == "SETTINGS" else "ROOT"
	selected_index = 0
	confirm_action = ""
	hover_index = -1
	fullscreen = _window_fullscreen()
	_cue("chime")
	queue_redraw()
	opened.emit()


func open_settings() -> void:
	if not active:
		open("SETTINGS")
		return
	page = "SETTINGS"
	selected_index = 0
	confirm_action = ""
	queue_redraw()


func close() -> void:
	if not active:
		return
	active = false
	confirm_action = ""
	hover_index = -1
	_cue("cancel")
	queue_redraw()
	closed.emit()


func _process(_delta: float) -> void:
	if not active:
		_update_hover()
		if Input.is_action_just_pressed("menu_back"):
			open()
			return
		if Input.is_action_just_pressed("fullscreen"):
			_toggle_fullscreen()
		return

	_update_hover()

	if Input.is_action_just_pressed("fullscreen"):
		_toggle_fullscreen()
		return
	if Input.is_action_just_pressed("menu_back"):
		_back()
		return
	if Input.is_action_just_pressed("move_up"):
		_move_selection(-1)
	elif Input.is_action_just_pressed("move_down"):
		_move_selection(1)
	elif Input.is_action_just_pressed("move_left"):
		if page == "SETTINGS":
			_change_setting(-1)
	elif Input.is_action_just_pressed("move_right"):
		if page == "SETTINGS":
			_change_setting(1)

	if Input.is_action_just_pressed("menu_confirm"):
		_activate()


func _move_selection(direction: int) -> void:
	var count := _items().size()
	if count <= 0:
		return
	selected_index = wrapi(selected_index + direction, 0, count)
	confirm_action = ""
	_cue("move")
	queue_redraw()


func _change_setting(direction: int) -> void:
	if page != "SETTINGS":
		return
	confirm_action = ""
	if selected_index == 0:
		_toggle_fullscreen()
	elif selected_index == 1:
		master_volume = clampi(master_volume + direction * 10, 0, 100)
		_apply_audio()
		_save_settings()
		_cue("move")
		queue_redraw()


func _activate() -> void:
	var items := _items()
	if selected_index < 0 or selected_index >= items.size():
		return
	var item: Array = items[selected_index]
	var item_id := str(item[0])
	match item_id:
		"resume":
			_cue("confirm")
			close()
		"settings":
			_cue("confirm")
			page = "SETTINGS"
			selected_index = 0
			confirm_action = ""
			queue_redraw()
		"back":
			_cue("cancel")
			page = "ROOT"
			selected_index = 1
			confirm_action = ""
			queue_redraw()
		"fullscreen":
			_toggle_fullscreen()
		"volume":
			pass
		"leave":
			if _request_confirm("leave"):
				_cue("confirm")
				close()
				leave_requested.emit()
		"quit":
			if _request_confirm("quit"):
				_cue("confirm")
				close()
				quit_requested.emit()


func _request_confirm(action_id: String) -> bool:
	if confirm_action != action_id:
		confirm_action = action_id
		_cue("move")
		queue_redraw()
		return false
	confirm_action = ""
	return true


func _back() -> void:
	if confirm_action != "":
		confirm_action = ""
		_cue("cancel")
		queue_redraw()
		return
	if page == "SETTINGS":
		page = "ROOT"
		selected_index = 1
		_cue("cancel")
		queue_redraw()
		return
	close()


func _toggle_fullscreen() -> void:
	fullscreen = not _window_fullscreen()
	_apply_window_mode()
	_save_settings()
	_cue("confirm")
	queue_redraw()


func _items() -> Array:
	if page == "SETTINGS":
		return SETTINGS_ITEMS
	return ROOT_ITEMS


func _item_at(pos: Vector2) -> int:
	var items := _items()
	for index in range(items.size()):
		if _row_rect(index).has_point(pos):
			return index
	return -1


func _update_hover() -> void:
	var hovered := -1
	if active:
		hovered = _item_at(get_local_mouse_position())
	elif logo_visible and _logo_rect().has_point(get_local_mouse_position()):
		hovered = 0
	if hovered != hover_index:
		hover_index = hovered
		queue_redraw()


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		var mouse := event as InputEventMouseButton
		if mouse.button_index != MOUSE_BUTTON_LEFT or not mouse.pressed:
			return
		var click_pos := mouse.position
		if not active:
			if logo_visible and _logo_rect().has_point(click_pos):
				open()
				accept_event()
			return
		var index := _item_at(click_pos)
		if index >= 0:
			selected_index = index
			_activate()
			accept_event()
		elif not _panel_rect().has_point(click_pos):
			close()
			accept_event()


func _logo_rect() -> Rect2:
	return Rect2(size.x - LOGO_SIZE.x - 8.0, 30.0, LOGO_SIZE.x, LOGO_SIZE.y)


func _panel_rect() -> Rect2:
	return Rect2((size - PANEL_SIZE) * 0.5, PANEL_SIZE)


func _row_rect(index: int) -> Rect2:
	var panel := _panel_rect()
	return Rect2(
		panel.position.x + 22.0,
		panel.position.y + ROW_TOP + float(index) * (ROW_H + ROW_GAP),
		panel.size.x - 44.0,
		ROW_H
	)


func _window_fullscreen() -> bool:
	var window := get_window()
	if window == null:
		return fullscreen
	return window.mode == Window.MODE_FULLSCREEN


func _apply_window_mode() -> void:
	if DisplayServer.get_name() == "headless":
		return
	var window := get_window()
	if window == null:
		return
	window.mode = Window.MODE_FULLSCREEN if fullscreen else Window.MODE_WINDOWED


func _load_settings() -> void:
	var config := ConfigFile.new()
	if config.load(settings_path) != OK:
		return
	fullscreen = bool(config.get_value("display", "fullscreen", false))
	master_volume = clampi(int(config.get_value("audio", "master", 80)), 0, 100)


func _save_settings() -> void:
	var base := settings_path.get_base_dir()
	if base != "" and not DirAccess.dir_exists_absolute(base):
		DirAccess.make_dir_recursive_absolute(base)
	var config := ConfigFile.new()
	config.set_value("display", "fullscreen", fullscreen)
	config.set_value("audio", "master", master_volume)
	config.save(settings_path)


func _apply_audio() -> void:
	var bus := AudioServer.get_bus_index("Master")
	if bus < 0:
		return
	AudioServer.set_bus_mute(bus, master_volume <= 0)
	AudioServer.set_bus_volume_db(bus, linear_to_db(clampf(float(master_volume) / 100.0, 0.0001, 1.0)))


func _draw() -> void:
	var font := OmnyxType.body()
	if active:
		_draw_menu(font)
	elif logo_visible:
		_draw_logo(font, _logo_rect(), hover_index == 0)


func _draw_logo(font: Font, rect: Rect2, hot: bool) -> void:
	draw_rect(rect, Color(0.02, 0.03, 0.05, 0.92))
	draw_rect(rect, CYAN if hot else LINE, false, 1.0)
	var centre := rect.position + Vector2(11.0, rect.size.y * 0.5)
	_draw_mark(centre, 5.5, CYAN if hot else MUTED)
	draw_string(
		font,
		rect.position + Vector2(22.0, 14.0),
		"OMNYX",
		HORIZONTAL_ALIGNMENT_LEFT,
		rect.size.x - 26.0,
		8,
		BONE if hot else MUTED
	)


func _draw_mark(centre: Vector2, radius: float, colour: Color) -> void:
	var points := PackedVector2Array()
	for index in range(6):
		var angle := -PI * 0.5 + float(index) * TAU / 6.0
		points.append(centre + Vector2(cos(angle), sin(angle)) * radius)
	points.append(points[0])
	draw_polyline(points, colour, 1.4)
	draw_line(
		centre + Vector2(-radius * 0.45, -radius * 0.55),
		centre + Vector2(radius * 0.45, radius * 0.55),
		GOLD,
		1.2
	)
	draw_circle(centre, 1.4, BONE)


func _draw_menu(font: Font) -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color(0.0, 0.0, 0.0, 0.72))
	var panel := _panel_rect()
	draw_rect(panel, PANEL)
	draw_rect(panel, LINE, false, 1.0)

	_draw_mark(panel.position + Vector2(28.0, 24.0), 8.0, CYAN)
	draw_string(
		font,
		panel.position + Vector2(46.0, 22.0),
		"OMNYX",
		HORIZONTAL_ALIGNMENT_LEFT,
		120.0,
		16,
		CYAN
	)
	draw_string(
		font,
		panel.position + Vector2(46.0, 34.0),
		"PLATFORM MENU",
		HORIZONTAL_ALIGNMENT_LEFT,
		140.0,
		8,
		MUTED
	)
	draw_string(
		font,
		panel.position + Vector2(panel.size.x - 170.0, 22.0),
		game_title.to_upper(),
		HORIZONTAL_ALIGNMENT_RIGHT,
		150.0,
		9,
		BONE
	)
	if game_version != "":
		draw_string(
			font,
			panel.position + Vector2(panel.size.x - 170.0, 34.0),
			"v" + game_version,
			HORIZONTAL_ALIGNMENT_RIGHT,
			150.0,
			8,
			MUTED
		)

	draw_line(
		panel.position + Vector2(16.0, 48.0),
		panel.position + Vector2(panel.size.x - 16.0, 48.0),
		LINE,
		1.0
	)

	draw_string(
		font,
		panel.position + Vector2(22.0, 68.0),
		"SETTINGS" if page == "SETTINGS" else "PAUSED",
		HORIZONTAL_ALIGNMENT_LEFT,
		200.0,
		10,
		GOLD
	)
	var subtitle := "The game is paused. Nothing is lost."
	if page == "SETTINGS":
		subtitle = "These settings are shared by every Omnyx game."
	draw_string(
		font,
		panel.position + Vector2(22.0, 82.0),
		subtitle,
		HORIZONTAL_ALIGNMENT_LEFT,
		panel.size.x - 44.0,
		8,
		MUTED
	)

	var items := _items()
	for index in range(items.size()):
		_draw_row(font, index, items[index])

	_draw_footer(font, panel)


func _draw_row(font: Font, index: int, item: Array) -> void:
	var rect := _row_rect(index)
	var item_id := str(item[0])
	var selected := index == selected_index
	var hot := selected or index == hover_index
	if hot:
		draw_rect(rect, Color(0.06, 0.12, 0.16, 0.98))
		draw_line(rect.position, rect.position + Vector2(0.0, rect.size.y), CYAN, 2.0)

	var label := str(item[1])
	var note := str(item[2])
	var label_colour := BONE if selected else MUTED
	if item_id in ["leave", "quit"]:
		label_colour = ROSE if selected else Color("8a6670")
	if item_id == "fullscreen":
		note = "ON" if fullscreen else "OFF"
	elif item_id == "volume":
		note = "%d%%" % master_volume
	if confirm_action == item_id:
		note = "PRESS E AGAIN"
		label_colour = GOLD

	draw_string(
		font,
		rect.position + Vector2(10.0, 16.0),
		label,
		HORIZONTAL_ALIGNMENT_LEFT,
		160.0,
		10,
		label_colour
	)
	if selected and item_id in ["fullscreen", "volume"]:
		draw_string(
			font,
			rect.position + Vector2(rect.size.x - 178.0, 16.0),
			"< >",
			HORIZONTAL_ALIGNMENT_LEFT,
			24.0,
			8,
			CYAN
		)
	var note_colour := GOLD if selected and item_id in ["fullscreen", "volume"] else MUTED
	if confirm_action == item_id:
		note_colour = GOLD
	draw_string(
		font,
		rect.position + Vector2(rect.size.x - 158.0, 16.0),
		note,
		HORIZONTAL_ALIGNMENT_RIGHT,
		148.0,
		8,
		note_colour
	)


func _draw_footer(font: Font, panel: Rect2) -> void:
	var hint := "W/S SELECT   A/D CHANGE   E CONFIRM   ESC RESUME"
	if page == "SETTINGS":
		hint = "W/S SELECT   A/D CHANGE   E CONFIRM   ESC BACK"
	draw_string(
		font,
		Vector2(panel.position.x + 22.0, panel.end.y - 12.0),
		hint,
		HORIZONTAL_ALIGNMENT_LEFT,
		panel.size.x - 44.0,
		8,
		MUTED
	)
