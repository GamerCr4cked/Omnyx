extends Node2D

## Omnyx platform host.
##
## Shows the game library, installs/updates games into user://games/<id>/, and
## launches the chosen game through the shared runtime. No game-specific code
## belongs in this file.

@export var save_directory: String = "user://saves"
@export var games_directory: String = "user://games"
@export var auto_launch_game: String = ""

var library: GameLibrary
var library_ui: OmnyxGameLibrary
var runtime: OmnyxGameRuntime = null
var current_game: OmnyxPackage = null
var platform_overlay: OmnyxPlatformOverlay = null
var platform_layer: CanvasLayer = null
var launching := false


func _ready() -> void:
	OmnyxInput.ensure_default_actions()

	library = GameLibrary.new()
	library.name = "GameLibrary"
	library.games_dir = games_directory
	library.saves_dir = save_directory
	add_child(library)

	library_ui = OmnyxGameLibrary.new()
	library_ui.name = "GameLibraryUI"
	var ui_layer := CanvasLayer.new()
	ui_layer.layer = 100
	add_child(ui_layer)
	ui_layer.add_child(library_ui)
	library_ui.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	library_ui.closed.connect(_on_library_closed)
	library_ui.game_selected.connect(_on_game_selected)
	library_ui.set_library(library)

	if auto_launch_game != "":
		var pkg := library.get_installed(auto_launch_game)
		if pkg != null and pkg.is_valid():
			_launch_game(pkg)
			return

	library_ui.open()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST and runtime != null:
		runtime.save_now()


## Keep the Omnyx mark out of the way while the game shows its own dialogue,
## cutscenes or menu. Input never reaches this node from the game.
func _process(_delta: float) -> void:
	if runtime == null or platform_overlay == null:
		return
	var game_ui_open := runtime.stage_active
	if runtime.menu != null and runtime.menu.active:
		game_ui_open = true
	if runtime.dialogue_box != null and runtime.dialogue_box.active:
		game_ui_open = true
	platform_overlay.logo_visible = not game_ui_open


func _on_library_closed() -> void:
	if runtime == null and not launching:
		get_tree().quit()


func _on_game_selected(pkg: OmnyxPackage) -> void:
	_launch_game(pkg)


func _launch_game(pkg: OmnyxPackage) -> void:
	if pkg == null or not pkg.is_valid():
		return

	var incompatible := library.compatibility_note(pkg)
	if incompatible != "":
		if library_ui != null:
			library_ui.open()
			library_ui.show_notice(incompatible)
		return

	_return_to_library(false)
	current_game = pkg
	launching = true
	library_ui.close()
	launching = false

	var world_id := pkg.get_entry_world()
	if world_id == "":
		push_error("Omnyx: package '%s' has no entry_world" % pkg.get_id())
		library_ui.open()
		return

	var world := OmnyxWorld.open_from_package(pkg, world_id)
	if world.manifest.is_empty():
		push_error("Omnyx: could not load world '%s' for '%s'" % [world_id, pkg.get_id()])
		library_ui.open()
		return

	runtime = OmnyxGameRuntime.new()
	runtime.name = "Runtime"
	add_child(runtime)
	runtime.setup(pkg, world, save_directory, 1)
	runtime.start()
	_create_platform_overlay(pkg)


## The Omnyx mark and the platform pause menu sit above every game. Input is
## paused with the scene tree so dialogue, cutscenes and combat all freeze
## together while the player is in the platform menu.
func _create_platform_overlay(pkg: OmnyxPackage) -> void:
	platform_layer = CanvasLayer.new()
	platform_layer.name = "PlatformLayer"
	platform_layer.layer = 150
	add_child(platform_layer)

	platform_overlay = OmnyxPlatformOverlay.new()
	platform_overlay.name = "PlatformOverlay"
	platform_overlay.set_game_info(
		str(pkg.manifest.get("title", pkg.get_id())),
		pkg.get_version()
	)
	platform_layer.add_child(platform_overlay)
	platform_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	platform_overlay.opened.connect(_on_platform_opened)
	platform_overlay.closed.connect(_on_platform_closed)
	platform_overlay.leave_requested.connect(_on_platform_leave)
	platform_overlay.quit_requested.connect(_on_platform_quit)


func _on_platform_opened() -> void:
	get_tree().paused = true


func _on_platform_closed() -> void:
	get_tree().paused = false


func _on_platform_leave() -> void:
	_return_to_library(true)


func _on_platform_quit() -> void:
	if runtime != null:
		runtime.save_now()
	get_tree().paused = false
	get_tree().quit()


func _return_to_library(show_library: bool = true) -> void:
	get_tree().paused = false
	if platform_overlay != null:
		platform_overlay.queue_free()
		platform_overlay = null
	if platform_layer != null:
		platform_layer.queue_free()
		platform_layer = null
	if runtime != null:
		runtime.save_now()
		runtime.queue_free()
		runtime = null
	current_game = null
	if show_library:
		library.refresh()
		library_ui.open()
