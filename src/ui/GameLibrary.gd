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
var _busy_phase := ""
var _busy_progress := 0.0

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
	library.job_phase.connect(_on_job_phase)
	library.job_progress.connect(_on_job_progress)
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
	_busy_phase = "CONTACTING FEED"
	_busy_progress = 0.0
	queue_redraw()


func _on_update_started(game_id: String) -> void:
	_busy = true
	_busy_text = "UPDATING " + game_id.to_upper()
	_busy_phase = "CONTACTING FEED"
	_busy_progress = 0.0
	queue_redraw()


func _on_job_phase(_game_id: String, phase: String) -> void:
	_busy_phase = phase
	queue_redraw()


func _on_job_progress(_game_id: String, progress: float) -> void:
	_busy_progress = clampf(progress, 0.0, 1.0)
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
	_show_notice("%s v%s available — Q then UPDATE" % [game_id, latest_version], 5.0)
	queue_redraw()


func _show_notice(text: String, seconds: float) -> void:
	_notice = text
	_notice_timer = seconds


## Public entry point so the host can report a failure on the library screen.
func show_notice(text: String, seconds: float = 4.0) -> void:
	_show_notice(text, seconds)
	queue_redraw()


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
			_try_launch(pkg)
	else:
		var pkg: OmnyxPackage = entry["pkg"]
		if pkg != null:
			_try_launch(pkg)
		else:
			library.install_game(str(entry["id"]))


func _try_launch(pkg: OmnyxPackage) -> void:
	var note := library.compatibility_note(pkg)
	if note != "":
		_show_notice(note, 4.0)
		queue_redraw()
		return
	game_selected.emit(pkg)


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


func _actions_for(pkg: OmnyxPackage) -> Array[Dictionary]:
	var update_label := "UPDATE"
	if pkg != null:
		var target := library.pending_update_version(pkg.get_id())
		if target != "":
			update_label = "UPDATE TO v" + target
		else:
			update_label = "REINSTALL v" + pkg.get_version()
	return [
		{"id": "LAUNCH", "label": "LAUNCH"},
		{"id": "UPDATE", "label": update_label},
		{"id": "RESET DATA", "label": "RESET SAVE DATA"},
		{"id": "UNINSTALL", "label": "UNINSTALL (KEEPS SAVES)"},
	]


func _run_action() -> void:
	if _action_pkg == null:
		_actions_open = false
		return
	var actions := _actions_for(_action_pkg)
	var action := str(actions[clampi(_action_index, 0, actions.size() - 1)]["id"])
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
			_try_launch(pkg)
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
				_show_notice("Uninstalled " + game_id + " (saves kept)", 3.0)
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
	var font := OmnyxType.body()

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
	else:
		_draw_detail(font)

	draw_line(Vector2(16, size.y - 32), Vector2(size.x - 16, size.y - 32), LINE, 1.0)
	draw_string(font, Vector2(16, size.y - 12), "W/S SELECT   E CONFIRM   Q ACTIONS   A/D TABS   ESC BACK", HORIZONTAL_ALIGNMENT_LEFT, 470, 9, MUTED)

	if _notice_timer > 0.0 and _notice != "":
		draw_string(font, Vector2(360, size.y - 12), _notice, HORIZONTAL_ALIGNMENT_RIGHT, 260, 9, GREEN)

	if _buffered_busy():
		_draw_busy(font)

	if _actions_open:
		_draw_actions(font)


func _draw_busy(font: Font) -> void:
	draw_rect(Rect2(0, 0, size.x, size.y), Color(0.02, 0.03, 0.05, 0.72))
	var box := Rect2(120, 140, 400, 84)
	draw_rect(box, Color(0.02, 0.03, 0.05, 0.99))
	draw_rect(box, CYAN, false, 1.0)
	draw_string(
		font,
		box.position + Vector2(16, 28),
		_busy_text,
		HORIZONTAL_ALIGNMENT_LEFT,
		box.size.x - 32,
		12,
		GOLD
	)
	draw_string(
		font,
		box.position + Vector2(16, 46),
		_busy_phase,
		HORIZONTAL_ALIGNMENT_LEFT,
		box.size.x - 32,
		9,
		MUTED
	)
	var bar := Rect2(box.position + Vector2(16, 58), Vector2(box.size.x - 32, 8))
	draw_rect(bar, Color(0.06, 0.12, 0.16, 0.95))
	draw_rect(Rect2(bar.position, Vector2(bar.size.x * _busy_progress, bar.size.y)), CYAN)
	draw_rect(bar, LINE, false, 1.0)


func _buffered_busy() -> bool:
	return _busy


## One-line summary for the selected entry: what an update adds, or what the
## game is when there is nothing to install.
func _draw_detail(font: Font) -> void:
	if _actions_open or _busy:
		return
	if selected_index < 0 or selected_index >= entries.size():
		return
	var entry: Dictionary = entries[selected_index]
	var pkg: OmnyxPackage = entry.get("pkg", null)
	var text := ""
	var tone := MUTED
	if pkg != null:
		var feed := library.get_pending_update(pkg.get_id())
		if not feed.is_empty():
			text = "v%s: %s" % [str(feed.get("version", "")), str(feed.get("notes", ""))]
			tone = GOLD
		elif library.compatibility_note(pkg) != "":
			text = library.compatibility_note(pkg)
			tone = ROSE
		else:
			text = str(pkg.manifest.get("description", ""))
			if text == "":
				text = str(pkg.manifest.get("release_notes", ""))
	else:
		var cat: Dictionary = entry.get("entry", {})
		text = str(cat.get("description", ""))
	if text == "":
		return
	draw_string(
		font,
		Vector2(LIST_X + 4, PANEL.position.y + 288),
		_ellipsize(text, 96),
		HORIZONTAL_ALIGNMENT_LEFT,
		LIST_W - 8,
		9,
		tone
	)


func _ellipsize(text: String, limit: int) -> String:
	var flat := text.replace("\n", " ").strip_edges()
	if flat.length() <= limit:
		return flat
	return flat.substr(0, maxi(0, limit - 1)).strip_edges() + "…"


func _draw_tab(font: Font, label: String, pos: Vector2, selected: bool) -> void:
	draw_string(font, pos, label, HORIZONTAL_ALIGNMENT_LEFT, 100, 11, GOLD if selected else MUTED)


func _draw_entry(font: Font, entry: Dictionary, selected: bool, pos: Vector2, width: float) -> void:
	var rect := Rect2(pos, Vector2(width, ENTRY_H))
	if selected:
		draw_rect(rect, Color(0.06, 0.12, 0.16, 0.95))
		draw_line(rect.position, rect.position + Vector2(0, rect.size.y), CYAN, 2.0)

	var entry_type := str(entry["type"])
	var pkg: OmnyxPackage = null
	var cat: Dictionary = entry.get("entry", {})
	if entry_type == "installed":
		pkg = entry["pkg"]
		if pkg == null:
			return
	else:
		pkg = entry["pkg"]
	var game_id := str(entry["id"])
	var title := str(pkg.manifest.get("title", game_id)) if pkg != null else str(cat.get("title", game_id))
	draw_string(font, pos + Vector2(12, 22), title, HORIZONTAL_ALIGNMENT_LEFT, width - 200, 13, BONE)

	if pkg != null:
		draw_string(font, pos + Vector2(12, 42), "v" + pkg.get_version(), HORIZONTAL_ALIGNMENT_LEFT, 90, 9, MUTED)
		var target := library.pending_update_version(game_id)
		if target != "":
			draw_string(font, pos + Vector2(80, 42), "UPDATE TO v" + target, HORIZONTAL_ALIGNMENT_LEFT, 220, 9, GOLD)
			draw_string(font, pos + Vector2(width - 210, 22), "E  PLAY", HORIZONTAL_ALIGNMENT_RIGHT, 190, 9, CYAN)
			draw_string(font, pos + Vector2(width - 210, 42), "Q  UPDATE NOW", HORIZONTAL_ALIGNMENT_RIGHT, 190, 9, GOLD)
			return
		var note := library.compatibility_note(pkg)
		if note != "":
			draw_string(font, pos + Vector2(80, 42), "NEEDS A NEWER OMNYX", HORIZONTAL_ALIGNMENT_LEFT, 240, 9, ROSE)
			draw_string(font, pos + Vector2(width - 210, 22), "E  BLOCKED", HORIZONTAL_ALIGNMENT_RIGHT, 190, 9, ROSE)
			return
		draw_string(font, pos + Vector2(80, 42), "INSTALLED", HORIZONTAL_ALIGNMENT_LEFT, 100, 9, GREEN)
		draw_string(font, pos + Vector2(width - 210, 22), "E  PLAY", HORIZONTAL_ALIGNMENT_RIGHT, 190, 9, CYAN)
		draw_string(
			font,
			pos + Vector2(width - 210, 42),
			"Q  UPDATE / RESET / UNINSTALL",
			HORIZONTAL_ALIGNMENT_RIGHT,
			190,
			9,
			MUTED
		)
	else:
		draw_string(
			font,
			pos + Vector2(12, 42),
			_ellipsize(str(cat.get("description", "not installed")), 78),
			HORIZONTAL_ALIGNMENT_LEFT,
			width - 210,
			9,
			MUTED
		)
		draw_string(font, pos + Vector2(width - 210, 22), "E  INSTALL", HORIZONTAL_ALIGNMENT_RIGHT, 190, 9, GOLD)


func _draw_actions(font: Font) -> void:
	var box := Rect2(150, 64, 340, 232)
	draw_rect(box, Color(0.02, 0.03, 0.05, 0.99))
	draw_rect(box, CYAN, false, 1.0)
	var pkg := _action_pkg
	var title := pkg.get_id() if pkg != null else "GAME"
	draw_string(font, box.position + Vector2(16, 24), str(title).to_upper(), HORIZONTAL_ALIGNMENT_LEFT, 200, 13, BONE)
	if pkg != null:
		draw_string(font, box.position + Vector2(140, 24), "v" + pkg.get_version(), HORIZONTAL_ALIGNMENT_RIGHT, 164, 9, MUTED)
	draw_line(box.position + Vector2(12, 34), box.position + Vector2(box.size.x - 12, 34), LINE, 1.0)

	var actions := _actions_for(pkg)
	for i in range(actions.size()):
		var y := box.position.y + 52.0 + i * 20.0
		var colour := BONE
		if i == _action_index:
			draw_rect(Rect2(box.position.x + 8, y - 12, box.size.x - 16, 18), Color(0.06, 0.12, 0.16, 0.95))
			colour = CYAN
		var action_id := str(actions[i]["id"])
		if action_id == "UNINSTALL":
			colour = ROSE if i == _action_index else MUTED
		elif action_id == "RESET DATA":
			colour = GOLD if i == _action_index else MUTED
		draw_string(font, Vector2(box.position.x + 16, y), str(actions[i]["label"]), HORIZONTAL_ALIGNMENT_LEFT, 280, 11, colour)

	_draw_release_notes(font, box, pkg)

	var hint := "E CONFIRM   Q BACK"
	if _confirm_action != "":
		hint = "PRESS E AGAIN TO " + _confirm_action
	draw_string(font, Vector2(box.position.x + 12, box.position.y + box.size.y - 12), hint, HORIZONTAL_ALIGNMENT_LEFT, box.size.x - 24, 9, GOLD if _confirm_action != "" else MUTED)


## The release notes of the build the update action would install.
func _draw_release_notes(font: Font, box: Rect2, pkg: OmnyxPackage) -> void:
	if pkg == null:
		return
	var feed := library.get_pending_update(pkg.get_id())
	var notes := str(feed.get("notes", ""))
	var header := "WHAT'S NEW IN v" + str(feed.get("version", ""))
	if notes == "":
		notes = str(pkg.manifest.get("release_notes", ""))
		header = "RELEASE NOTES"
	if notes == "":
		return
	draw_line(box.position + Vector2(12, 130), box.position + Vector2(box.size.x - 12, 130), LINE, 1.0)
	draw_string(font, box.position + Vector2(16, 146), header, HORIZONTAL_ALIGNMENT_LEFT, 300, 9, GOLD)
	draw_multiline_string(font, box.position + Vector2(16, 160), notes, HORIZONTAL_ALIGNMENT_LEFT, 308, 9, 4, MUTED)
