class_name OmnyxEnemy
extends Node2D

## A readable grid enemy: idle -> alert -> chase -> attack -> recover.
##
## All numbers come from the world's enemy definition. The runtime never knows
## what a "wolf" is, only that an actor with those numbers exists.

const TILE := 32
const STEP_SECONDS := 0.12
const ALERT_TIME := 0.32
const BAR_WIDTH := 20.0
const BAR_HEIGHT := 3.0

var definition: Dictionary = {}
var source_object: Dictionary = {}
var health: OmnyxHealth
var tx := 0
var ty := 0
var facing := "down"
var state := "idle"
var timer := 0.0
var move_timer := 0.0
var home_tile := Vector2i.ZERO

var _sprite: Sprite2D
var _directions: Array = ["down", "left", "right", "up"]
var _moving := false
var _target := Vector2.ZERO
var _target_tile := Vector2i.ZERO
var _walk_parity := 0
var _anim_timer := 0.0


func setup(definition_data: Dictionary, map_object: Dictionary, sheet_path: String, meta: Dictionary, texture: Texture2D = null) -> void:
	definition = definition_data
	source_object = map_object
	tx = int(map_object.get("x", 0))
	ty = int(map_object.get("y", 0))
	facing = str(map_object.get("facing", "down"))
	home_tile = Vector2i(tx, ty)
	position = Vector2(tx * TILE, ty * TILE)
	_target = position
	_target_tile = home_tile
	state = "idle"
	health = OmnyxHealth.new(int(definition.get("health", 1)))

	_sprite = Sprite2D.new()
	_sprite.name = "Sprite"
	_sprite.centered = false
	_sprite.show_behind_parent = true
	if texture != null:
		_sprite.texture = texture
	elif sheet_path != "":
		_sprite.texture = OmnyxAssets.texture(sheet_path)
	_sprite.hframes = maxi(1, int(meta.get("columns", 3)))
	_sprite.vframes = maxi(1, int(meta.get("rows", 4)))
	var raw_directions: Array = meta.get("directions", [])
	if not raw_directions.is_empty():
		_directions = raw_directions
	add_child(_sprite)
	_set_idle_frame()


func is_dead() -> bool:
	return health == null or health.hp <= 0


func is_moving() -> bool:
	return _moving


func attack_reach() -> int:
	return maxi(1, int(definition.get("range", 1)))


func aggro() -> int:
	return maxi(1, int(definition.get("aggro", 5)))


func leash() -> int:
	return maxi(1, int(definition.get("leash", 12)))


func update(delta: float, game_map: OmnyxMap, target: GridPlayer, occupied: Dictionary, on_hit: Callable) -> void:
	if health == null or health.hp <= 0:
		return

	health.tick(delta)
	_update_flash()
	if _moving:
		_advance(delta)
		return

	if state == "attack":
		timer = maxf(0.0, timer - delta)
		if timer > 0.0:
			queue_redraw()
			return
		if target != null and _distance_to(target.tx, target.ty) <= attack_reach():
			on_hit.call(self, target)
		state = "recover"
		timer = float(definition.get("recover", 0.55))
		return

	if state == "recover":
		timer = maxf(0.0, timer - delta)
		if timer == 0.0:
			state = "chase"
		return

	if target == null:
		_return_home(game_map, delta)
		return

	var distance := _distance_to(target.tx, target.ty)
	if distance > aggro() * 2:
		_return_home(game_map, delta)
		return

	var home_distance := absi(tx - home_tile.x) + absi(ty - home_tile.y)
	if home_distance > leash():
		_return_home(game_map, delta)
		return

	if distance <= attack_reach():
		face_towards(target.tx, target.ty)
		state = "attack"
		timer = float(definition.get("windup", 0.35))
		queue_redraw()
		return

	if state == "alert":
		face_towards(target.tx, target.ty)
		timer = maxf(0.0, timer - delta)
		if timer == 0.0:
			state = "chase"
		return

	if state == "idle":
		if distance > aggro():
			return
		state = "alert"
		timer = ALERT_TIME
		face_towards(target.tx, target.ty)
		return

	_chase(game_map, target, occupied, delta)


func _chase(game_map: OmnyxMap, target: GridPlayer, occupied: Dictionary, delta: float) -> void:
	move_timer = maxf(0.0, move_timer - delta)
	if move_timer > 0.0:
		return

	var path := OmnyxPath.find_path(
		game_map,
		Vector2i(tx, ty),
		Vector2i(target.tx, target.ty),
		leash() + 2,
		occupied
	)
	if path.is_empty():
		move_timer = 0.2
		return

	var next: Vector2i = path[0]
	if next == Vector2i(target.tx, target.ty) or occupied.has(next):
		move_timer = 0.12
		return
	if game_map.blocked(next.x, next.y):
		move_timer = 0.2
		return

	_start_step(next - Vector2i(tx, ty))
	state = "chase"
	move_timer = float(definition.get("speed", 0.38))


func _return_home(game_map: OmnyxMap, delta: float) -> void:
	if Vector2i(tx, ty) == home_tile:
		state = "idle"
		timer = 0.0
		return

	state = "return"
	move_timer = maxf(0.0, move_timer - delta)
	if move_timer > 0.0:
		return

	var path := OmnyxPath.find_path(
		game_map,
		Vector2i(tx, ty),
		home_tile,
		leash() + 4
	)
	if path.is_empty():
		state = "idle"
		return
	var next: Vector2i = path[0]
	_start_step(next - Vector2i(tx, ty))
	move_timer = float(definition.get("speed", 0.38))


func knockback_from(source: Vector2i, game_map: OmnyxMap) -> void:
	if _moving:
		return
	var step := Vector2i(tx - source.x, ty - source.y)
	if absi(step.x) >= absi(step.y) and step.x != 0:
		step = Vector2i(1 if step.x > 0 else -1, 0)
	elif step.y != 0:
		step = Vector2i(0, 1 if step.y > 0 else -1)
	else:
		step = _step_for(facing)

	var next := Vector2i(tx, ty) + step
	if game_map == null or game_map.blocked(next.x, next.y):
		return
	_start_step(step)


func face_towards(target_x: int, target_y: int) -> void:
	var dx := target_x - tx
	var dy := target_y - ty
	if absi(dx) >= absi(dy) and dx != 0:
		facing = "right" if dx > 0 else "left"
	elif dy != 0:
		facing = "down" if dy > 0 else "up"
	_set_idle_frame()


func _distance_to(target_x: int, target_y: int) -> int:
	return absi(tx - target_x) + absi(ty - target_y)


func _start_step(step: Vector2i) -> void:
	if step == Vector2i.ZERO:
		return
	facing = _direction_for(step)
	_walk_parity = 1 - _walk_parity
	_target_tile = Vector2i(tx, ty) + step
	_target = Vector2(_target_tile) * TILE
	_moving = true
	_anim_timer = 0.0
	if _sprite != null:
		_sprite.frame = _row() * _sprite.hframes + 1 + _walk_parity


func _advance(delta: float) -> void:
	var speed := float(TILE) / STEP_SECONDS
	position = position.move_toward(_target, speed * delta)
	_anim_timer += delta
	if _anim_timer >= 0.075 and _sprite != null:
		_anim_timer = 0.0
		_walk_parity = 1 - _walk_parity
		_sprite.frame = _row() * _sprite.hframes + 1 + _walk_parity
	if position.distance_to(_target) > 0.5:
		return

	position = _target
	tx = _target_tile.x
	ty = _target_tile.y
	_moving = false
	_set_idle_frame()


func _update_flash() -> void:
	if _sprite == null or health == null:
		return
	var flash_on := health.flash > 0.0 and int(health.flash * 40.0) % 2 == 0
	_sprite.modulate = Color(1.55, 0.85, 0.85) if flash_on else Color.WHITE


func _set_idle_frame() -> void:
	if _sprite != null:
		_sprite.frame = _row() * _sprite.hframes


func _row() -> int:
	var index := _directions.find(facing)
	return index if index >= 0 else 0


func _direction_for(step: Vector2i) -> String:
	if step.x < 0:
		return "left"
	if step.x > 0:
		return "right"
	if step.y < 0:
		return "up"
	if step.y > 0:
		return "down"
	return facing


func _step_for(direction: String) -> Vector2i:
	match direction:
		"up":
			return Vector2i(0, -1)
		"down":
			return Vector2i(0, 1)
		"left":
			return Vector2i(-1, 0)
		"right":
			return Vector2i(1, 0)
	return Vector2i.ZERO


func _draw() -> void:
	if state == "attack":
		var windup := maxf(0.001, float(definition.get("windup", 0.35)))
		var progress := 1.0 - minf(1.0, timer / windup)
		draw_arc(Vector2(16, 16), 9.0 + 5.0 * progress, 0.0, TAU, 28, Color("e07a3a"), 1.5, true)

	if health != null and health.hp > 0 and health.hp < health.maximum:
		var bx := (TILE - BAR_WIDTH) * 0.5
		draw_rect(Rect2(bx - 1.0, -6.0, BAR_WIDTH + 2.0, BAR_HEIGHT + 2.0), Color("0b0a10"))
		draw_rect(Rect2(bx, -5.0, BAR_WIDTH, BAR_HEIGHT), Color("7f2d34"))
		var fill := maxf(1.0, BAR_WIDTH * float(health.hp) / float(health.maximum))
		draw_rect(Rect2(bx, -5.0, fill, BAR_HEIGHT), Color("d45c6e"))
