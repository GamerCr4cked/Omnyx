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


func _unhandled_input(event: InputEvent) -> void:
	if runtime == null:
		return
	if event.is_action_pressed("menu_back"):
		_return_to_library()
		get_viewport().set_input_as_handled()


func _on_library_closed() -> void:
	if runtime == null and not launching:
		get_tree().quit()


func _on_game_selected(pkg: OmnyxPackage) -> void:
	_launch_game(pkg)


func _launch_game(pkg: OmnyxPackage) -> void:
	if pkg == null or not pkg.is_valid():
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


func _return_to_library(show_library: bool = true) -> void:
	if runtime != null:
		runtime.queue_free()
		runtime = null
	current_game = null
	if show_library:
		library.refresh()
		library_ui.open()
