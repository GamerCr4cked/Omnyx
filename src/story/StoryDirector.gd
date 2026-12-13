class_name OmnyxStoryDirector
extends Node

## Linear story playback for Story Mode.
##
## A story file is an ordered list of beats. Each beat owns the current
## objective and a `complete_if` condition. The runtime watches world flags and
## opened objects; when a beat's condition becomes true the director advances,
## applies the beat's `on_complete` flags, and announces the new beat. Nothing
## in this class names a world, a character or a story id.

signal beat_changed(index: int, beat: Dictionary)
signal story_completed

var id := ""
var title := ""
var beats: Array = []
var next: Dictionary = {}
var index := 0
var done := false

var flags: Dictionary = {}
var opened: Dictionary = {}

var _ready := false


func setup(world: OmnyxWorld, state: Dictionary, story_id: String = "") -> bool:
	flags = state.get("flags", {}) if state.get("flags", {}) is Dictionary else {}
	opened = state.get("opened", {}) if state.get("opened", {}) is Dictionary else {}

	var resolved_id := story_id
	if resolved_id == "":
		resolved_id = str(world.manifest.get("entry_story", ""))
	var data := world.load_story(resolved_id)
	if data.is_empty():
		return false

	id = str(data.get("id", resolved_id))
	title = str(data.get("title", id))
	beats = data.get("beats", [])
	if beats.is_empty():
		return false

	var raw_next: Variant = data.get("next", {})
	next = raw_next if raw_next is Dictionary else {}

	index = clampi(int(state.get("story_index", 0)), 0, beats.size())
	done = index >= beats.size()
	_ready = true
	advance_if_complete()
	return true


## True when this story hands off to another one. The runtime reads the step,
## swaps directors and moves the player; nothing here knows the target's name.
func has_next() -> bool:
	return not next.is_empty() and str(next.get("story", "")) != ""


func next_step() -> Dictionary:
	return next


## Public condition check so triggers can reuse the story's flag/opened rules.
func matches(condition: Variant) -> bool:
	return _matches(condition)


## Advance every beat whose condition is already satisfied. Returns true when
## the current beat changed, so the caller can refresh the HUD and save.
func advance_if_complete() -> bool:
	if not _ready:
		return false
	var moved := false
	while not done and index < beats.size():
		var beat: Dictionary = beats[index]
		if not _matches(beat.get("complete_if", {})):
			break
		_apply_completion(beat)
		index += 1
		moved = true
		if index >= beats.size():
			done = true
			story_completed.emit()
			break
		beat_changed.emit(index, beats[index])
	return moved


func current_beat() -> Dictionary:
	if done or index < 0 or index >= beats.size():
		return {}
	return beats[index]


func current_objective() -> String:
	if done:
		return "Arc complete. The road continues in the next arc."
	var beat := current_beat()
	return str(beat.get("objective", ""))


func current_title() -> String:
	if done:
		return "ARC COMPLETE"
	return str(current_beat().get("title", ""))


func completed_beats() -> Array:
	var result: Array = []
	for position in range(mini(index, beats.size())):
		result.append(beats[position])
	return result


func total_beats() -> int:
	return beats.size()


func progress_text() -> String:
	if done:
		return "COMPLETE"
	return "BEAT %d / %d" % [mini(index + 1, beats.size()), beats.size()]


func _apply_completion(beat: Dictionary) -> void:
	var events = beat.get("on_complete", {})
	if events is not Dictionary:
		return
	var values = events.get("set", {})
	if values is Dictionary:
		for key in values.keys():
			flags[str(key)] = values[key]


func _matches(condition: Variant) -> bool:
	if condition == null:
		return false
	if condition is not Dictionary:
		return false
	if condition.is_empty():
		return false

	var checked := false
	if condition.has("flags"):
		checked = true
		var expected = condition["flags"]
		if expected is Dictionary:
			for key in expected.keys():
				if not _same(flags.get(str(key), false), expected[key]):
					return false
		else:
			return false

	if condition.has("not_flags"):
		checked = true
		var forbidden = condition["not_flags"]
		if forbidden is Dictionary:
			for key in forbidden.keys():
				if _same(flags.get(str(key), false), forbidden[key]):
					return false
		else:
			return false

	if condition.has("opened"):
		checked = true
		var opened_at = condition["opened"]
		if opened_at is not Dictionary:
			return false
		var map_id := str(opened_at.get("map", ""))
		var object_id := str(opened_at.get("object", ""))
		var objects: Variant = opened.get(map_id, [])
		if not (objects is Array) or not objects.has(object_id):
			return false

	if condition.has("any"):
		checked = true
		var alternatives = condition["any"]
		if alternatives is Array:
			var matched := false
			for alternative in alternatives:
				if _matches(alternative):
					matched = true
					break
			if not matched:
				return false
		else:
			return false

	return checked


func _same(left: Variant, right: Variant) -> bool:
	if typeof(left) == TYPE_FLOAT or typeof(right) == TYPE_FLOAT:
		return is_equal_approx(float(left), float(right))
	return left == right
