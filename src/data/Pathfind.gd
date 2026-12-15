class_name OmnyxPath
extends RefCounted

## Small breadth-first searches on the tile grid. Maps are at most a few
## thousand tiles and paths are capped, so BFS is simple and fast enough.

const STEPS := [
	Vector2i(1, 0),
	Vector2i(-1, 0),
	Vector2i(0, 1),
	Vector2i(0, -1),
]


## Return the steps after start, or an empty array when no path is found.
static func find_path(
	game_map: OmnyxMap,
	start: Vector2i,
	goal: Vector2i,
	max_depth: int = 16,
	blocked_extra: Dictionary = {}
) -> Array[Vector2i]:
	var path: Array[Vector2i] = []
	if game_map == null or start == goal:
		return path
	if game_map.blocked(goal.x, goal.y) or blocked_extra.has(goal):
		return path

	var frontier: Array = [[start, 0]]
	var parents: Dictionary = {start: start}
	var head := 0

	while head < frontier.size():
		var entry: Array = frontier[head]
		head += 1
		var tile: Vector2i = entry[0]
		var depth: int = entry[1]
		if depth >= max_depth:
			continue

		for raw_step in STEPS:
			var step: Vector2i = raw_step
			var next: Vector2i = tile + step
			if parents.has(next) or blocked_extra.has(next):
				continue
			if game_map.blocked(next.x, next.y):
				continue
			parents[next] = tile
			if next == goal:
				return _rebuild(parents, goal, start)
			frontier.append([next, depth + 1])

	return path


static func _rebuild(parents: Dictionary, goal: Vector2i, start: Vector2i) -> Array[Vector2i]:
	var path: Array[Vector2i] = []
	var node := goal
	while node != start:
		path.push_front(node)
		node = parents[node]
	return path
