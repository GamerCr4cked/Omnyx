class_name OmnyxMap
extends RefCounted

## Runtime view of one SDK map: collision, objects, doors and dream anchors.
##
## Mutations live on this instance only. Re-entering a map restores the source
## JSON and replays any persisted permanent anchors.

const FALLBACK_TILE := 32

var id: String = ""
var data: Dictionary = {}
var width: int = 0
var height: int = 0
var tile: int = FALLBACK_TILE
var palette: Array = []
var ground: Array = []
var decor: Array = []
var collision := PackedByteArray()
var objects: Array = []
var doors: Dictionary = {}
var anchors: Dictionary = {}

var resolved_anchors: Dictionary = {}
var resolved_objects: Dictionary = {}
var decor_overrides: Dictionary = {}


func _init(map_data: Dictionary = {}, map_id: String = "") -> void:
	if map_data.is_empty():
		return
	data = map_data
	id = map_id
	width = maxi(1, int(map_data.get("width", 1)))
	height = maxi(1, int(map_data.get("height", 1)))
	tile = maxi(1, int(map_data.get("tile", FALLBACK_TILE)))
	palette = map_data.get("palette", [])
	objects = map_data.get("objects", [])

	var layers: Dictionary = map_data.get("layers", {})
	ground = layers.get("ground", [])
	decor = layers.get("decor", [])
	var raw_collision: Array = layers.get("collision", [])

	collision.resize(width * height)
	for index in range(width * height):
		var blocked_value := 0
		if index < raw_collision.size():
			blocked_value = int(raw_collision[index])
		collision[index] = 1 if blocked_value != 0 else 0

	for raw_object in objects:
		if typeof(raw_object) != TYPE_DICTIONARY:
			continue
		var kind := str(raw_object.get("type", ""))
		var cell := Vector2i(int(raw_object.get("x", 0)), int(raw_object.get("y", 0)))
		if kind == "door":
			doors[cell] = raw_object
		elif kind == "dream_anchor":
			anchors[str(raw_object.get("id", ""))] = raw_object


func pixel_width() -> int:
	return width * tile


func pixel_height() -> int:
	return height * tile


func in_bounds(tx: int, ty: int) -> bool:
	return tx >= 0 and ty >= 0 and tx < width and ty < height


func blocked(tx: int, ty: int) -> bool:
	if not in_bounds(tx, ty):
		return true
	return collision[ty * width + tx] != 0


func object_at(tx: int, ty: int, kind: String = "") -> Variant:
	for raw_object in objects:
		var ox := int(raw_object.get("x", 0))
		var oy := int(raw_object.get("y", 0))
		var ow := maxi(1, int(raw_object.get("w", 1)))
		var oh := maxi(1, int(raw_object.get("h", 1)))
		if tx >= ox and tx < ox + ow and ty >= oy and ty < oy + oh:
			if kind == "" or str(raw_object.get("type", "")) == kind:
				return raw_object
	return null


func object_by_id(object_id: String) -> Variant:
	for raw_object in objects:
		if str(raw_object.get("id", "")) == object_id:
			return raw_object
	return null


func door_at(tx: int, ty: int) -> Variant:
	return doors.get(Vector2i(tx, ty), null)


func anchor_at(tx: int, ty: int) -> Variant:
	for raw_anchor in anchors.values():
		if int(raw_anchor.get("x", -9999)) == tx and int(raw_anchor.get("y", -9999)) == ty:
			return raw_anchor
	return null


func palette_index(tile_name: String) -> int:
	return palette.find(tile_name)


func decor_value(tx: int, ty: int) -> int:
	if not in_bounds(tx, ty):
		return -1
	var override = decor_overrides.get(Vector2i(tx, ty), null)
	if override != null:
		return int(override)
	var index := ty * width + tx
	if index < 0 or index >= decor.size():
		return -1
	return int(decor[index])


## Clear collision and swap decor for one resolved object.
func mutate_object(raw_object: Dictionary) -> Array:
	var changed: Array = []
	var object_id := str(raw_object.get("id", ""))
	if object_id != "":
		resolved_objects[object_id] = true
	var ox := int(raw_object.get("x", 0))
	var oy := int(raw_object.get("y", 0))
	var ow := maxi(1, int(raw_object.get("w", 1)))
	var oh := maxi(1, int(raw_object.get("h", 1)))
	var removes := bool(raw_object.get("removes_collision", true))

	if removes:
		for ty in range(oy, oy + oh):
			for tx in range(ox, ox + ow):
				if in_bounds(tx, ty):
					collision[ty * width + tx] = 0

	if raw_object.has("becomes"):
		var name := str(raw_object.get("becomes", ""))
		var value := -1
		if name != "":
			value = palette_index(name)
			if value < 0:
				push_warning("Omnyx: map '%s' has no palette entry '%s'" % [id, name])
		for ty in range(oy, oy + oh):
			for tx in range(ox, ox + ow):
				if in_bounds(tx, ty):
					decor_overrides[Vector2i(tx, ty)] = value

	for ty in range(oy, oy + oh):
		for tx in range(ox, ox + ow):
			if in_bounds(tx, ty):
				changed.append(Vector2i(tx, ty))
	return changed


## Apply one queued dream action. Returns true when the map actually changed.
## Permanent anchors are idempotent, which prevents double Tether spending.
func apply_dream_action(action: Dictionary) -> bool:
	var anchor_id := str(action.get("anchor_id", ""))
	if not anchors.has(anchor_id):
		return false
	var anchor: Dictionary = anchors[anchor_id]
	var permanent := bool(anchor.get("permanent", false))
	if permanent and resolved_anchors.has(anchor_id):
		return false

	var action_name := str(action.get("action", anchor.get("action", "open")))
	var real_id := str(anchor.get("real_object", ""))
	var real_object: Variant = object_by_id(real_id)
	if real_object == null:
		return false

	match action_name:
		"open":
			real_object["removes_collision"] = true
			if not real_object.has("becomes"):
				real_object["becomes"] = ""
		"reveal":
			if str(real_object.get("type", "")) != "false_wall":
				return false
			real_object["removes_collision"] = true
			if not real_object.has("becomes"):
				real_object["becomes"] = "grass_tall"
		"repair":
			real_object["removes_collision"] = true
			if not real_object.has("becomes"):
				real_object["becomes"] = "path"
		"read":
			return true
		_:
			return false

	mutate_object(real_object)
	if permanent:
		resolved_anchors[anchor_id] = true
	return true


## Replay permanent anchors stored in a save without spending Tether again.
func apply_saved_resolved(anchor_ids: Array) -> void:
	for raw_id in anchor_ids:
		var anchor_id := str(raw_id)
		if resolved_anchors.has(anchor_id):
			continue
		if not anchors.has(anchor_id):
			continue
		var anchor: Dictionary = anchors[anchor_id]
		var real_object: Variant = object_by_id(str(anchor.get("real_object", "")))
		if real_object == null:
			continue
		match str(anchor.get("action", "open")):
			"open":
				real_object["removes_collision"] = true
				if not real_object.has("becomes"):
					real_object["becomes"] = ""
			"reveal":
				real_object["removes_collision"] = true
				if not real_object.has("becomes"):
					real_object["becomes"] = "grass_tall"
			"repair":
				real_object["removes_collision"] = true
				if not real_object.has("becomes"):
					real_object["becomes"] = "path"
			_:
				continue
		mutate_object(real_object)
		resolved_anchors[anchor_id] = true


func resolved_anchor_ids() -> Array:
	return resolved_anchors.keys()


func resolved_object_ids() -> Array:
	return resolved_objects.keys()


func is_object_resolved(object_id: String) -> bool:
	return object_id != "" and resolved_objects.has(object_id)


## Resolve one world object exactly once. Returns true when it changed.
func resolve_object(raw_object: Dictionary) -> bool:
	var object_id := str(raw_object.get("id", ""))
	if object_id != "" and resolved_objects.has(object_id):
		return false
	mutate_object(raw_object)
	return true


## Replay objects opened in an earlier session without new Tether or spells.
func apply_saved_opened(object_ids: Array) -> void:
	for raw_id in object_ids:
		var object_id := str(raw_id)
		if object_id == "" or resolved_objects.has(object_id):
			continue
		var raw_object: Variant = object_by_id(object_id)
		if raw_object == null:
			continue
		resolve_object(raw_object)
