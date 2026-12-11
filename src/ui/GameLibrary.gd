class_name OmnyxGameLibrary
extends Control

## Keyboard-only library screen. Lists installed games and the catalogue, and
## handles install/update/reset/uninstall through GameLibrary.

signal game_selected(package: OmnyxPackage)
signal closed

const PANEL := Rect2(16, 16, 608, 328)
const ENTRY_H := 64.0
const ENTRY_GAP := 8.0
const LIST_X := 24.0
const LIST_W := 592.0

const INK := Color("080b10")
const PANEL_BG := Color(0.025, 0.04, 0.065, 0.98)
const LINE := Color("38566b")
const CYAN := Color("55d6e8")
const GOLD := Color("f2c14e")
const BONE := Color("e8e4f2")
const MUTED := Color("8da9b8")
const GREEN := Color("6fbf73")
const ROSE := Color("d45c6e")

var active := false
var library: GameLibrary
var entries: Array[Dictionary] = []
var selected_index := 0
var scroll_offset := 0
var mode := "installed"

var _notice := ""
var _notice_timer := 0.0
var _busy := false
var _busy_text := ""

var _actions_open := false
var _action_index := 0
var _action_pkg: OmnyxPackage = null
var _confirm_action := ""


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	hide()


func set_library(lib: GameLibrary) -> void:
	library = lib
	library.library_refreshed.connect(_on_refreshed)
	library.install_started.connect(_on_install_started)
	library.install_finished.connect(_on_install_finished)
	library.update_started.connect(_on_update_started)
	library.update_finished.connect(_on_update_finished)
	library.update_available.connect(_on_update_available)
	library.load_catalogue()
	library.refresh()


func open() -> void:
	active = true
	mode = "installed"
	selected_index = 0
	scroll_offset = 0
	_actions_open = false
	_confirm_action = ""
	show()
	_rebuild_entries()
	library.check_updates()
	queue_redraw()


func close() -> void:
	if not active:
		return
	active = false
	hide()
	closed.emit()


func _on_refreshed() -> void:
	_rebuild_entries()
	queue_redraw()


func _on_install_started(game_id: String) -> void:
	_busy = true
	_busy_text = "INSTALLING " + game_id.to_upper()
	queue_redraw()


func _on_update_started(game_id: String) -> void:
	_busy = true
	_busy_text = "UPDATING " + game_id.to_upper()
	queue_redraw()


func _on_install_finished(game_id: String, success: bool, error: String) -> void:
	_busy = false
	_show_notice("Installed " + game_id if success else "Install failed: " + error, 3.0)
	_rebuild_entries()
	queue_redraw()


func _on_update_finished(game_id: String, success: bool, error: String) -> void:
	_busy = false
	_show_notice("Updated " + game_id if success else "Update failed: " + error, 3.0)
	_rebuild_entries()
	queue_redraw()


func _on_update_available(game_id: String, latest_version: String) -> void:
	_show_notice("%s v%s available" % [game_id, latest_version], 4.0)
	queue_redraw()


func _show_notice(text: String, seconds: float) -> void:
	_notice = text
	_notice_timer = seconds


func _rebuild_entries() -> void:
	entries.clear()
	if library == null:
		return
	if mode == "installed":
		for pkg in library.installed:
			entries.append({"type": "installed", "pkg": pkg, "id": pkg.get_id()})
	else:
		var games: Array = library.catalogue.get("games", [])
		for raw_entry in games:
			var cat: Dictionary = raw_entry
			var game_id := str(cat.get("id", ""))
			if game_id == "":
				continue
			var pkg := library.get_installed(game_id)
			entries.append({"type": "catalogue", "id": game_id, "entry": cat, "pkg": pkg})

	if selected_index >= entries.size():
		selected_index = maxi(0, entries.size() - 1)
	_adjust_scroll()


func _process(delta: float) -> void:
	if not active:
		return
	if _notice_timer > 0.0:
		_notice_timer = maxf(0.0, _notice_timer - delta)
		queue_redraw()

	if _busy:
		return

	if _actions_open:
		_process_actions()
		return

	if Input.is_action_just_pressed("menu_back"):
		close()
		return

	if Input.is_action_just_pressed("move_left") or Input.is_action_just_pressed("move_right"):
		mode = "catalogue" if mode == "installed" else "installed"
		selected_index = 0
		scroll_offset = 0
		_rebuild_entries()
		queue_redraw()
		return

	if Input.is_action_just_pressed("move_up"):
		selected_index = maxi(0, selected_index - 1)
		_adjust_scroll()
		queue_redraw()
		return
	if Input.is_action_just_pressed("move_down"):
		selected_index = mini(entries.size() - 1, selected_index + 1)
		_adjust_scroll()
		queue_redraw()
		return

	if Input.is_action_just_pressed("menu_confirm") and not entries.is_empty():
		_handle_confirm()
		return

	if Input.is_action_just_pressed("menu_cancel"):
		_handle_cancel()


func _process_actions() -> void:
	if Input.is_action_just_pressed("menu_back") or Input.is_action_just_pressed("menu_cancel"):
		_actions_open = false
		_confirm_action = ""
		queue_redraw()
		return
	if Input.is_action_just_pressed("move_up"):
		_action_index = maxi(0, _action_index - 1)
		_confirm_action = ""
		queue_redraw()
		return
	if Input.is_action_just_pressed("move_down"):
		_action_index = mini(3, _action_index + 1)
		_confirm_action = ""
		queue_redraw()
		return
	if Input.is_action_just_pressed("menu_confirm"):
		_run_action()


func _handle_confirm() -> void:
	if selected_index < 0 or selected_index >= entries.size():
		return
	var entry: Dictionary = entries[selected_index]
	if str(entry["type"]) == "installed":
		var pkg: OmnyxPackage = entry["pkg"]
		if pkg != null:
			game_selected.emit(pkg)
	else:
		var pkg: OmnyxPackage = entry["pkg"]
		if pkg != null:
			game_selected.emit(pkg)
		else:
			library.install_game(str(entry["id"]))


func _handle_cancel() -> void:
	if selected_index < 0 or selected_index >= entries.size():
		return
	var entry: Dictionary = entries[selected_index]
	if str(entry["type"]) == "installed":
		var pkg: OmnyxPackage = entry["pkg"]
		if pkg != null:
			_action_pkg = pkg
			_action_index = 0
			_confirm_action = ""
			_actions_open = true
			queue_redraw()


func _run_action() -> void:
	if _action_pkg == null:
		_actions_open = false
		return
	var actions: Array[String] = ["LAUNCH", "UPDATE", "RESET DATA", "UNINSTALL"]
	var action: String = actions[_action_index]
	if action == "RESET DATA" or action == "UNINSTALL":
		if _confirm_action != action:
			_confirm_action = action
			queue_redraw()
			return

	var game_id := _action_pkg.get_id()
	match action:
		"LAUNCH":
			var pkg := _action_pkg
			_actions_open = false
			game_selected.emit(pkg)
		"UPDATE":
			_actions_open = false
			library.update_game(game_id)
		"RESET DATA":
			_actions_open = false
			_confirm_action = ""
			if library.reset_game_data(game_id):
				_show_notice("Save data reset for " + game_id, 3.0)
			else:
				_show_notice("Could not reset save data", 3.5)
			queue_redraw()
		"UNINSTALL":
			_actions_open = false
			_confirm_action = ""
			if library.uninstall_game(game_id):
				_show_notice("Uninstalled " + game_id, 3.0)
			else:
				_show_notice("Could not uninstall " + game_id, 3.5)
			_rebuild_entries()
			queue_redraw()


func _adjust_scroll() -> void:
	var max_visible := int(floor((PANEL.size.y - 72.0) / (ENTRY_H + ENTRY_GAP)))
	if selected_index < scroll_offset:
		scroll_offset = selected_index
	elif selected_index >= scroll_offset + max_visible:
		scroll_offset = selected_index - max_visible + 1


func _draw() -> void:
	if not active:
		return
	var font := ThemeDB.fallback_font

	draw_rect(Rect2(0, 0, size.x, size.y), INK)
	draw_rect(PANEL, PANEL_BG)
	draw_rect(PANEL, LINE, false, 1.0)

	draw_string(font, PANEL.position + Vector2(16, 30), "OMNYX LIBRARY", HORIZONTAL_ALIGNMENT_LEFT, 200, 18, CYAN)
	_draw_tab(font, "INSTALLED", Vector2(PANEL.position.x + 196, PANEL.position.y + 20), mode == "installed")
	_draw_tab(font, "CATALOGUE", Vector2(PANEL.position.x + 300, PANEL.position.y + 20), mode == "catalogue")
	draw_string(font, PANEL.position + Vector2(PANEL.size.x - 188, 30), "A / D  TABS", HORIZONTAL_ALIGNMENT_RIGHT, 172, 10, MUTED)

	draw_line(PANEL.position + Vector2(12, 42), PANEL.position + Vector2(PANEL.size.x - 12, 42), LINE, 1.0)

	var y := PANEL.position.y + 54.0
	var max_visible := int(floor((PANEL.size.y - 72.0) / (ENTRY_H + ENTRY_GAP)))
	var start := scroll_offset
	for i in range(start, mini(entries.size(), start + max_visible)):
		var entry: Dictionary = entries[i]
		_draw_entry(font, entry, i == selected_index, Vector2(LIST_X, y), LIST_W)
		y += ENTRY_H + ENTRY_GAP

	if entries.is_empty():
		var empty_text := "No games installed. Press D for the catalogue." if mode == "installed" else "Catalogue is empty."
		draw_string(font, Vector2(LIST_X + 8, PANEL.position.y + 84), empty_text, HORIZONTAL_ALIGNMENT_LEFT, LIST_W - 16, 12, MUTED)

	draw_line(Vector2(16, size.y - 32), Vector2(size.x - 16, size.y - 32), LINE, 1.0)
	draw_string(font, Vector2(16, size.y - 12), "W/S SELECT   E CONFIRM   Q ACTIONS   A/D TABS   ESC BACK", HORIZONTAL_ALIGNMENT_LEFT, 470, 9, MUTED)

	if _notice_timer > 0.0 and _notice != "":
		draw_string(font, Vector2(360, size.y - 12), _notice, HORIZONTAL_ALIGNMENT_RIGHT, 260, 9, GREEN)

	if _buffered_busy():
		draw_string(font, Vector2(0, 196), _busy_text, HORIZONTAL_ALIGNMENT_CENTER, size.x, 12, GOLD)

	if _actions_open:
		_draw_actions(font)


func _buffered_busy() -> bool:
	return _busy


func _draw_tab(font: Font, label: String, pos: Vector2, selected: bool) -> void:
	draw_string(font, pos, label, HORIZONTAL_ALIGNMENT_LEFT, 100, 11, GOLD if selected else MUTED)


func _draw_entry(font: Font, entry: Dictionary, selected: bool, pos: Vector2, width: float) -> void:
	var rect := Rect2(pos, Vector2(width, ENTRY_H))
	if selected:
		draw_rect(rect, Color(0.06, 0.12, 0.16, 0.95))
		draw_line(rect.position, rect.position + Vector2(0, rect.size.y), CYAN, 2.0)

	var entry_type := str(entry["type"])
	if entry_type == "installed":
		var pkg: OmnyxPackage = entry["pkg"]
		if pkg == null:
			return
		draw_string(font, pos + Vector2(12, 22), str(pkg.manifest.get("title", pkg.get_id())), HORIZONTAL_ALIGNMENT_LEFT, width - 200, 13, BONE)
		draw_string(font, pos + Vector2(12, 42), "v" + pkg.get_version(), HORIZONTAL_ALIGNMENT_LEFT, 90, 9, MUTED)
		draw_string(font, pos + Vector2(96, 42), "INSTALLED", HORIZONTAL_ALIGNMENT_LEFT, 100, 9, GREEN)
		draw_string(font, pos + Vector2(width - 210, 22), "E  PLAY", HORIZONTAL_ALIGNMENT_RIGHT, 190, 9, CYAN)
		draw_string(font, pos + Vector2(width - 210, 42), "Q  UPDATE / RESET / UNINSTALL", HORIZONTAL_ALIGNMENT_RIGHT, 190, 9, MUTED)
	else:
		var cat: Dictionary = entry["entry"]
		var game_id := str(entry["id"])
		var pkg: OmnyxPackage = entry["pkg"]
		var title := str(cat.get("title", game_id))
		draw_string(font, pos + Vector2(12, 22), title, HORIZONTAL_ALIGNMENT_LEFT, width - 200, 13, BONE)
		if pkg != null:
			draw_string(font, pos + Vector2(12, 42), "v" + pkg.get_version() + "  INSTALLED", HORIZONTAL_ALIGNMENT_LEFT, 180, 9, GREEN)
			draw_string(font, pos + Vector2(width - 210, 22), "E  PLAY", HORIZONTAL_ALIGNMENT_RIGHT, 190, 9, CYAN)
		else:
			draw_string(font, pos + Vector2(12, 42), str(cat.get("description", "not installed")), HORIZONTAL_ALIGNMENT_LEFT, width - 210, 9, MUTED)
			draw_string(font, pos + Vector2(width - 210, 22), "E  INSTALL", HORIZONTAL_ALIGNMENT_RIGHT, 190, 9, GOLD)


func _draw_actions(font: Font) -> void:
	var box := Rect2(176, 96, 288, 168)
	draw_rect(box, Color(0.02, 0.03, 0.05, 0.99))
	draw_rect(box, CYAN, false, 1.0)
	var pkg := _action_pkg
	var title := pkg.get_id() if pkg != null else "GAME"
	draw_string(font, box.position + Vector2(16, 26), str(title).to_upper(), HORIZONTAL_ALIGNMENT_LEFT, 200, 13, BONE)
	draw_line(box.position + Vector2(12, 36), box.position + Vector2(box.size.x - 12, 36), LINE, 1.0)

	var actions := ["LAUNCH", "UPDATE", "RESET DATA", "UNINSTALL"]
	for i in range(actions.size()):
		var y := box.position.y + 60.0 + i * 24.0
		var colour := BONE
		if i == _action_index:
			draw_rect(Rect2(box.position.x + 8, y - 14, box.size.x - 16, 20), Color(0.06, 0.12, 0.16, 0.95))
			colour = CYAN
		if actions[i] == "UNINSTALL":
			colour = ROSE if i == _action_index else MUTED
		elif actions[i] == "RESET DATA":
			colour = GOLD if i == _action_index else MUTED
		draw_string(font, Vector2(box.position.x + 16, y), actions[i], HORIZONTAL_ALIGNMENT_LEFT, 200, 11, colour)

	var hint := "E CONFIRM   Q BACK"
	if _confirm_action != "":
		hint = "PRESS E AGAIN TO " + _confirm_action
	draw_string(font, Vector2(box.position.x + 12, box.position.y + box.size.y - 12), hint, HORIZONTAL_ALIGNMENT_LEFT, box.size.x - 24, 9, GOLD if _confirm_action != "" else MUTED)
