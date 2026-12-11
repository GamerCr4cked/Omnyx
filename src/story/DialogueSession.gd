class_name OmnyxDialogueSession
extends RefCounted

## Data-driven dialogue flow: branching, labels, conditions and token expansion.
## Presentation lives in DialogueBox; this class only answers "what line is
## visible now?" and applies authored flag changes when lines are reached.

var flags: Dictionary = {}
var items: Dictionary = {}
var player_name := "Traveler"
var party_names: Array = []

var lines: Array = []
var labels: Dictionary = {}
var index := 0
var current: Dictionary = {}
var finished := true
var error := ""

var _inline_if := RegEx.new()
var _token := RegEx.new()


func _init() -> void:
	_inline_if.compile("\\{if\\s+flag:([^{}]+)\\}(.*?)(?:\\{else\\}(.*?))?\\{end\\}")
	_token.compile("\\{(player|party|flag:[^{}]+|item:[^{}]+)\\}")


func setup(
	data: Dictionary,
	flag_state: Dictionary,
	name: String = "Traveler",
	party: Array = []
) -> bool:
	flags = flag_state
	player_name = name
	party_names = party
	lines.clear()
	labels.clear()
	index = 0
	current = {}
	finished = true
	error = ""

	var raw_lines: Variant = data.get("lines", [])
	if not (raw_lines is Array):
		error = "dialogue requires a lines list"
		return false
	lines = raw_lines
	if lines.is_empty():
		error = "dialogue has no lines"
		return false

	for position in range(lines.size()):
		var raw: Variant = lines[position]
		if not (raw is Dictionary):
			error = "every dialogue line must be an object"
			return false
		var label := str(raw.get("label", ""))
		if label != "":
			if labels.has(label):
				error = "duplicate dialogue label: " + label
				return false
			labels[label] = position

	for position in range(lines.size()):
		var raw: Dictionary = lines[position]
		for target in _targets(raw):
			if not labels.has(target):
				error = "dialogue goto target not found: " + target
				return false

	_seek()
	return not finished


func _targets(raw: Dictionary) -> Array:
	var result: Array = []
	var goto := str(raw.get("goto", ""))
	if goto != "":
		result.append(goto)
	var choices: Variant = raw.get("choices", [])
	if choices is Array:
		for raw_choice in choices:
			if raw_choice is Dictionary:
				var target := str(raw_choice.get("goto", ""))
				if target != "":
					result.append(target)
	return result


func advance(choice_index: int = -1) -> bool:
	if finished or current.is_empty():
		return false
	var raw: Dictionary = lines[index]
	var choices: Array = current.get("choices", [])
	var target := index + 1

	if not choices.is_empty():
		if choice_index < 0 or choice_index >= choices.size():
			return false
		var selected: Dictionary = choices[choice_index]
		_apply_set(selected.get("set", {}))
		var goto := str(selected.get("goto", ""))
		if goto != "":
			target = int(labels.get(goto, index + 1))
	else:
		var goto := str(raw.get("goto", ""))
		if goto != "":
			target = int(labels.get(goto, index + 1))

	index = clampi(target, 0, lines.size())
	_seek()
	return true


func _seek() -> void:
	while index < lines.size():
		var raw: Dictionary = lines[index]
		if raw.has("if") and not _matches(raw.get("if", {})):
			index += 1
			continue

		_apply_set(raw.get("set", {}))
		var choices: Array = []
		var raw_choices: Variant = raw.get("choices", [])
		if raw_choices is Array:
			for raw_choice in raw_choices:
				if not (raw_choice is Dictionary):
					continue
				if raw_choice.has("if") and not _matches(raw_choice.get("if", {})):
					continue
				choices.append({
					"text": _expand(str(raw_choice.get("text", ""))),
					"goto": str(raw_choice.get("goto", "")),
					"set": raw_choice.get("set", {}),
				})

		current = {
			"speaker": str(raw.get("speaker", "narrator")),
			"text": _expand(str(raw.get("text", ""))),
			"choices": choices,
			"portrait": str(raw.get("portrait", "")),
			"sfx": str(raw.get("sfx", "")),
			"music": str(raw.get("music", "")),
			"shake": float(raw.get("shake", 0.0)),
			"flash": str(raw.get("flash", "")),
			"wait": maxf(0.0, float(raw.get("wait", 0.0))),
			"label": str(raw.get("label", "")),
		}
		finished = false
		return

	current = {}
	finished = true


func _apply_set(changes: Variant) -> void:
	if changes is Dictionary:
		for key in changes.keys():
			flags[str(key)] = changes[key]


func _matches(condition: Variant) -> bool:
	if condition == null:
		return true
	if not (condition is Dictionary):
		return false
	if condition.is_empty():
		return true

	if condition.has("flags"):
		var expected = condition["flags"]
		if not (expected is Dictionary):
			return false
		for key in expected.keys():
			if not _same(flags.get(str(key), false), expected[key]):
				return false

	if condition.has("not_flags"):
		var forbidden = condition["not_flags"]
		if not (forbidden is Dictionary):
			return false
		for key in forbidden.keys():
			if _same(flags.get(str(key), false), forbidden[key]):
				return false

	if condition.has("items"):
		var expected_items = condition["items"]
		if not (expected_items is Dictionary):
			return false
		for key in expected_items.keys():
			if not _same(items.get(str(key), 0), expected_items[key]):
				return false

	if condition.has("any"):
		var alternatives = condition["any"]
		if not (alternatives is Array):
			return false
		var matched := false
		for alternative in alternatives:
			if _matches(alternative):
				matched = true
				break
		if not matched:
			return false

	return true


func _same(left: Variant, right: Variant) -> bool:
	if typeof(left) == TYPE_FLOAT or typeof(right) == TYPE_FLOAT:
		return is_equal_approx(float(left), float(right))
	return left == right


func _expand(text: String) -> String:
	var inline_matches := _inline_if.search_all(text)
	for position in range(inline_matches.size() - 1, -1, -1):
		var found: RegExMatch = inline_matches[position]
		var key: String = found.get_string(1).strip_edges()
		var value: Variant = flags.get(key, false)
		var replacement: String = found.get_string(2) if value == true else found.get_string(3)
		text = text.substr(0, found.get_start()) + replacement + text.substr(found.get_end())

	var token_matches := _token.search_all(text)
	for position in range(token_matches.size() - 1, -1, -1):
		var found: RegExMatch = token_matches[position]
		var token := found.get_string(1)
		var replacement := ""
		if token == "player":
			replacement = player_name
		elif token == "party":
			replacement = ", ".join(party_names)
		elif token.begins_with("flag:"):
			replacement = str(flags.get(token.substr(5), ""))
		elif token.begins_with("item:"):
			replacement = str(items.get(token.substr(5), ""))
		text = text.substr(0, found.get_start()) + replacement + text.substr(found.get_end())
	return text
