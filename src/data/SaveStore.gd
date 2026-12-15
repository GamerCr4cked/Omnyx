class_name OmnyxSaveStore
extends RefCounted

## Three-slot JSON save store under user://saves/<world>/.
##
## Writes go to a temporary file first so a crash cannot leave a half-written
## slot behind. This is the Godot counterpart of game/runtime/save.py.

const SLOT_COUNT := 3
const SAVE_VERSION := 2

var base_dir: String = "user://saves"


func _init(directory: String = "user://saves") -> void:
	base_dir = directory.trim_suffix("/")


func path_for(world_id: String, slot: int) -> String:
	return base_dir.path_join(world_id).path_join("slot_%d.json" % slot)


func save(world_id: String, slot: int, state: Dictionary) -> bool:
	if slot < 1 or slot > SLOT_COUNT:
		return false
	if not _ensure_dir(base_dir.path_join(world_id)):
		return false

	var payload := state.duplicate(true)
	payload["version"] = SAVE_VERSION
	payload["world"] = world_id
	payload["slot"] = slot
	payload["saved_at"] = Time.get_datetime_string_from_system(true)

	var path := path_for(world_id, slot)
	var temp_path := path + ".tmp"
	var file := FileAccess.open(temp_path, FileAccess.WRITE)
	if file == null:
		return false
	file.store_string(JSON.stringify(payload, "  ", true) + "\n")
	file.close()

	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(path)
	var moved := DirAccess.rename_absolute(temp_path, path)
	return moved == OK


func load_slot(world_id: String, slot: int) -> Dictionary:
	if slot < 1 or slot > SLOT_COUNT:
		return {}
	var path := path_for(world_id, slot)
	if not FileAccess.file_exists(path):
		return {}
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if typeof(parsed) != TYPE_DICTIONARY:
		return {}
	return parsed


func has_slot(world_id: String, slot: int) -> bool:
	return FileAccess.file_exists(path_for(world_id, slot))


func delete_slot(world_id: String, slot: int) -> void:
	var path := path_for(world_id, slot)
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(path)


func list_slots(world_id: String) -> Array:
	var result: Array = []
	for slot in range(1, SLOT_COUNT + 1):
		var data := load_slot(world_id, slot)
		if data.is_empty():
			result.append(null)
			continue
		result.append({
			"slot": slot,
			"saved_at": str(data.get("saved_at", "")),
			"map": str(data.get("map", "")),
			"playtime": float(data.get("playtime", 0.0)),
		})
	return result


func _ensure_dir(path: String) -> bool:
	var directory := DirAccess.open(path)
	if directory != null:
		return true
	return DirAccess.make_dir_recursive_absolute(path) == OK
