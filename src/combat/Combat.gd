class_name OmnyxCombat
extends Node2D

## Combat director: the rules that connect player, companion and enemies.
##
## It owns shared feel timers (hitstop, shake), resolves attacks and spells,
## and runs companion auto-combat. Actors only know how to move and be hurt.
## Everything that names a creature, spell or event comes from world data.

signal map_mutated
signal enemy_killed(enemy)

const PLAYER_ATTACK_DAMAGE := 3
const PLAYER_ATTACK_TIME := 0.30

const STANCE_DAMAGE := {
	"vanguard": 3,
	"interceptor": 2,
	"flanker": 2,
	"support": 1,
}
const STANCE_COOLDOWN := {
	"vanguard": 0.85,
	"interceptor": 0.75,
	"flanker": 0.9,
	"support": 1.1,
}
const STANCE_RANGE := {
	"vanguard": 1,
	"interceptor": 1,
	"flanker": 1,
	"support": 2,
}

const HITSTOP_TIME := 0.06
const SHAKE_TIME := 0.18
const SHAKE_STRENGTH := 3.0
const FLOATER_TIME := 0.55

const COLOUR_INK := Color("0b0a10")
const COLOUR_BONE := Color("e8e4f2")
const COLOUR_ROSE := Color("d45c6e")
const COLOUR_BLOOD := Color("7f2d34")
const COLOUR_FLAME := Color("e07a3a")
const COLOUR_ICE := Color("7fd6e0")
const COLOUR_HONEY := Color("f2c14e")

var world: OmnyxWorld
var game_map: OmnyxMap
var player: GridPlayer
var companion: TrailCompanion

var enemies: Array[OmnyxEnemy] = []
var spells: Dictionary = {}
var cast_spell: Dictionary = {}
var cast_spell_id := ""

var attack_timer := 0.0
var cast_timer := 0.0
var hitstop := 0.0
var shake_timer := 0.0
var shake_clock := 0.0
var player_defeated := false

var floaters: Array = []
var bolts: Array = []
var bursts: Array = []
var notices: Array[String] = []

var _companion_timer := 0.0


func setup(world_data: OmnyxWorld) -> void:
	world = world_data
	for raw_id in world.manifest.get("spells_start", []):
		var spell := world.load_spell(str(raw_id))
		add_spell(spell)


func reset_spells() -> void:
	spells.clear()
	cast_spell = {}
	cast_spell_id = ""


func add_spell(spell: Dictionary) -> void:
	if spell.is_empty():
		return
	var spell_id := str(spell.get("id", ""))
	if spell_id == "":
		return
	spells[spell_id] = spell
	if cast_spell_id == "":
		cast_spell_id = spell_id
		cast_spell = spell


func add_spells_from_ids(spell_ids: Array) -> void:
	for raw_id in spell_ids:
		add_spell(world.load_spell(str(raw_id)))


func known_spell_ids() -> Array[String]:
	var known: Array[String] = []
	for spell_id in spells.keys():
		known.append(str(spell_id))
	return known


func spell_name() -> String:
	if cast_spell.is_empty():
		return ""
	return str(cast_spell.get("name", cast_spell_id)).to_upper()


func on_map_enter(game_map_ref: OmnyxMap, player_ref: GridPlayer, companion_ref: TrailCompanion, defeated_ids: Array) -> void:
	game_map = game_map_ref
	player = player_ref
	companion = companion_ref
	player_defeated = false
	attack_timer = 0.0
	cast_timer = 0.0
	hitstop = 0.0
	shake_timer = 0.0
	_companion_timer = 0.0
	floaters.clear()
	bolts.clear()
	bursts.clear()
	notices.clear()

	for enemy in enemies:
		if is_instance_valid(enemy):
			enemy.queue_free()
	enemies.clear()

	if game_map == null or world == null:
		return

	var defeated: Dictionary = {}
	for raw_id in defeated_ids:
		defeated[str(raw_id)] = true

	for raw_object in game_map.objects:
		if typeof(raw_object) != TYPE_DICTIONARY:
			continue
		if str(raw_object.get("type", "")) != "enemy":
			continue
		var object_id := str(raw_object.get("id", ""))
		if object_id != "" and defeated.has(object_id):
			continue

		var enemy_id := str(raw_object.get("enemy", ""))
		var definition := world.load_enemy(enemy_id)
		if definition.is_empty():
			push_warning("Omnyx: map '%s' places unknown enemy '%s'" % [game_map.id, enemy_id])
			continue

		var spawn := Vector2i(int(raw_object.get("x", 0)), int(raw_object.get("y", 0)))
		if game_map.blocked(spawn.x, spawn.y):
			var found := _free_near(game_map, spawn)
			if found.x < 0:
				push_warning("Omnyx: enemy '%s' has no free tile" % enemy_id)
				continue
			spawn = found
			raw_object = raw_object.duplicate()
			raw_object["x"] = spawn.x
			raw_object["y"] = spawn.y

		var sheet := world.resolve_asset(str(definition.get("sprite", "")))
		var enemy := OmnyxEnemy.new()
		enemy.name = "Enemy_" + (object_id if object_id != "" else enemy_id)
		enemy.setup(definition, raw_object, sheet, world.sheet_meta(sheet))
		add_child(enemy)
		enemies.append(enemy)


func update(delta: float, player_ref: GridPlayer, companion_ref: TrailCompanion) -> void:
	if game_map == null or player_ref == null:
		return
	player = player_ref
	companion = companion_ref

	attack_timer = maxf(0.0, attack_timer - delta)
	cast_timer = maxf(0.0, cast_timer - delta)
	shake_timer = maxf(0.0, shake_timer - delta)
	shake_clock += delta
	_tick_effects(delta)
	queue_redraw()

	if hitstop > 0.0:
		hitstop = maxf(0.0, hitstop - delta)
		return

	if player.health.downed:
		player_defeated = true
		return

	var occupied := occupied_tiles()
	for raw_enemy in enemies.duplicate():
		var enemy := raw_enemy as OmnyxEnemy
		if enemy == null or not is_instance_valid(enemy):
			continue
		if enemy.health == null or enemy.health.hp <= 0:
			continue

		var others := occupied.duplicate()
		others.erase(Vector2i(enemy.tx, enemy.ty))
		enemy.update(delta, game_map, player, others, Callable(self, "_on_enemy_hit"))
		if enemy.health.hp <= 0:
			_defeat_enemy(enemy)

	_update_companion(delta)


func occupied_tiles() -> Dictionary:
	var occupied: Dictionary = {}
	for enemy in enemies:
		if is_instance_valid(enemy) and enemy.health != null and enemy.health.hp > 0:
			occupied[Vector2i(enemy.tx, enemy.ty)] = true
	return occupied


func player_attack() -> bool:
	if player == null or game_map == null or attack_timer > 0.0 or player.health.downed:
		return false

	attack_timer = PLAYER_ATTACK_TIME
	player.start_attack()
	var step := _direction_step(player.facing)
	var target_tile := Vector2i(player.tx + step.x, player.ty + step.y)

	for enemy in enemies:
		if not is_instance_valid(enemy) or enemy.health.hp <= 0:
			continue
		if Vector2i(enemy.tx, enemy.ty) == target_tile:
			_apply_damage(enemy, PLAYER_ATTACK_DAMAGE, Vector2i(player.tx, player.ty), "player")
			return true
	return false


func player_cast() -> bool:
	if player == null or game_map == null:
		return false
	if cast_spell.is_empty():
		notice("You know no spells.")
		return false
	if cast_timer > 0.0 or player.health.downed:
		return false

	var cost := int(cast_spell.get("mana", 0))
	if player.mana < cost:
		notice("Not enough mana.")
		cast_timer = 0.25
		return false

	player.spend_mana(cost)
	player.start_cast()
	cast_timer = float(cast_spell.get("cooldown", 0.75))

	var step := _direction_step(player.facing)
	var origin := Vector2i(player.tx, player.ty)
	var end_tile := origin
	var reach := maxi(1, int(cast_spell.get("range", cast_spell.get("reach", 4))))
	var element := str(cast_spell.get("element", "ice"))

	for distance in range(1, reach + 1):
		var tile := Vector2i(origin.x + step.x * distance, origin.y + step.y * distance)
		if not game_map.in_bounds(tile.x, tile.y):
			break
		end_tile = tile

		for enemy in enemies:
			if not is_instance_valid(enemy) or enemy.health.hp <= 0:
				continue
			if Vector2i(enemy.tx, enemy.ty) == tile:
				_apply_damage(enemy, int(cast_spell.get("damage", 4)), origin, "spell")
				_add_bolt(origin, tile, _element_colour(element))
				return true

		var openable = _openable_at(tile, cast_spell)
		if openable != null:
			if game_map.resolve_object(openable):
				map_mutated.emit()
				_add_bolt(origin, tile, _element_colour(element))
				notice("The way opens.")
				return true

		if game_map.blocked(tile.x, tile.y):
			break

	_add_bolt(origin, end_tile, _element_colour(element))
	return false


func take_notice() -> String:
	if notices.is_empty():
		return ""
	return notices.pop_front()


func notice(message: String) -> void:
	if message != "":
		notices.append(message)


func shake_offset() -> Vector2:
	if shake_timer <= 0.0:
		return Vector2.ZERO
	var strength := SHAKE_STRENGTH * (shake_timer / SHAKE_TIME)
	return Vector2(
		round(sin(shake_clock * 92.0) * strength),
		round(cos(shake_clock * 71.0) * strength)
	)


func _update_companion(delta: float) -> void:
	if companion == null or not is_instance_valid(companion) or not companion.visible:
		return
	if companion.health == null or not companion.health.alive():
		return
	if companion.state == "striking":
		return

	_companion_timer = maxf(0.0, _companion_timer - delta)
	if _companion_timer > 0.0:
		return

	var stance := str(companion.stance)
	var reach := int(STANCE_RANGE.get(stance, 1))
	var target := _nearest_enemy(companion.tx, companion.ty, reach)
	if target == null:
		return

	companion.start_strike(_direction_between(companion.tx, companion.ty, target.tx, target.ty))
	var damage := int(STANCE_DAMAGE.get(stance, 2))
	if stance == "vanguard":
		damage += 1
	elif stance == "interceptor":
		if absi(target.tx - player.tx) + absi(target.ty - player.ty) <= 1:
			damage += 1
	elif stance == "flanker":
		var toward := _direction_between(target.tx, target.ty, companion.tx, companion.ty)
		if target.facing != toward:
			damage += 1

	_apply_damage(target, damage, Vector2i(companion.tx, companion.ty), "companion")
	_companion_timer = float(STANCE_COOLDOWN.get(stance, 0.9))


func _nearest_enemy(tx: int, ty: int, reach: int) -> OmnyxEnemy:
	var best: OmnyxEnemy = null
	var best_distance := 999
	for enemy in enemies:
		if not is_instance_valid(enemy) or enemy.health.hp <= 0:
			continue
		var distance := absi(enemy.tx - tx) + absi(enemy.ty - ty)
		if distance <= reach and distance < best_distance:
			best = enemy
			best_distance = distance
	return best


func _on_enemy_hit(enemy: OmnyxEnemy, target: GridPlayer) -> void:
	_apply_damage(
		target,
		int(enemy.definition.get("damage", 1)),
		Vector2i(enemy.tx, enemy.ty),
		"enemy"
	)


func _apply_damage(target: Variant, amount: int, source: Vector2i, kind: String) -> bool:
	var target_node := target as Node2D
	if target_node == null:
		return false
	var target_health := target_node.get("health") as OmnyxHealth
	if target_health == null or not target_health.hurt(amount):
		return false

	var target_enemy := target_node as OmnyxEnemy
	if target_enemy != null and not target_enemy.is_moving() and game_map != null:
		target_enemy.knockback_from(source, game_map)

	var colour := COLOUR_ROSE if kind == "enemy" else COLOUR_BONE
	floaters.append({
		"pos": target_node.position + Vector2(16, -4),
		"text": str(amount),
		"timer": FLOATER_TIME,
		"total": FLOATER_TIME,
		"colour": colour,
	})

	hitstop = HITSTOP_TIME
	shake_timer = SHAKE_TIME

	if target_enemy != null and target_enemy.health.hp <= 0:
		_defeat_enemy(target_enemy)

	if target_node == player and player.health.downed:
		player_defeated = true

	return true


func _defeat_enemy(enemy: OmnyxEnemy) -> void:
	if enemy == null or not is_instance_valid(enemy) or not enemies.has(enemy):
		return
	bursts.append({
		"pos": enemy.position + Vector2(16, 16),
		"timer": 0.30,
		"total": 0.30,
		"colour": COLOUR_BLOOD,
	})
	enemies.erase(enemy)
	enemy_killed.emit(enemy)
	enemy.queue_free()


func _openable_at(tile: Vector2i, spell: Dictionary) -> Variant:
	var opens: Array = spell.get("opens", [])
	if opens.is_empty():
		return null
	for raw_object in game_map.objects:
		if typeof(raw_object) != TYPE_DICTIONARY:
			continue
		var object_id := str(raw_object.get("id", ""))
		if object_id != "" and game_map.is_object_resolved(object_id):
			continue
		var ox := int(raw_object.get("x", 0))
		var oy := int(raw_object.get("y", 0))
		var ow := maxi(1, int(raw_object.get("w", 1)))
		var oh := maxi(1, int(raw_object.get("h", 1)))
		if tile.x < ox or tile.x >= ox + ow or tile.y < oy or tile.y >= oy + oh:
			continue

		var tags: Array = [str(raw_object.get("type", ""))]
		var tag := str(raw_object.get("tag", ""))
		if tag != "":
			tags.append(tag)
		var extra: Array = raw_object.get("tags", [])
		tags.append_array(extra)
		for value in tags:
			if opens.has(str(value)):
				return raw_object
	return null


func _tick_effects(delta: float) -> void:
	var live_floaters: Array = []
	for raw in floaters:
		var floater: Dictionary = raw
		floater["timer"] = float(floater["timer"]) - delta
		var pos: Vector2 = floater["pos"]
		floater["pos"] = Vector2(pos.x, pos.y - delta * 22.0)
		if float(floater["timer"]) > 0.0:
			live_floaters.append(floater)
	floaters = live_floaters

	var live_bolts: Array = []
	for raw in bolts:
		var bolt: Dictionary = raw
		bolt["timer"] = float(bolt["timer"]) - delta
		if float(bolt["timer"]) > 0.0:
			live_bolts.append(bolt)
	bolts = live_bolts

	var live_bursts: Array = []
	for raw in bursts:
		var burst: Dictionary = raw
		burst["timer"] = float(burst["timer"]) - delta
		if float(burst["timer"]) > 0.0:
			live_bursts.append(burst)
	bursts = live_bursts


func _add_bolt(from_tile: Vector2i, to_tile: Vector2i, colour: Color) -> void:
	bolts.append({
		"from": from_tile,
		"to": to_tile,
		"timer": 0.20,
		"total": 0.20,
		"colour": colour,
	})


func _element_colour(element: String) -> Color:
	if element in ["fire", "ember", "flame"]:
		return COLOUR_FLAME
	return COLOUR_ICE


func _direction_between(tx: int, ty: int, target_x: int, target_y: int) -> String:
	var dx := target_x - tx
	var dy := target_y - ty
	if absi(dx) >= absi(dy) and dx != 0:
		return "right" if dx > 0 else "left"
	return "down" if dy > 0 else "up"


func _direction_step(direction: String) -> Vector2i:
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


func _free_near(game_map: OmnyxMap, origin: Vector2i) -> Vector2i:
	for radius in range(1, 5):
		for dy in range(-radius, radius + 1):
			for dx in range(-radius, radius + 1):
				var next := Vector2i(origin.x + dx, origin.y + dy)
				if game_map.in_bounds(next.x, next.y) and not game_map.blocked(next.x, next.y):
					return next
	return Vector2i(-1, -1)


func _draw() -> void:
	for raw in bolts:
		var bolt: Dictionary = raw
		var progress := 1.0 - float(bolt["timer"]) / float(bolt["total"])
		var from_tile: Vector2i = bolt["from"]
		var to_tile: Vector2i = bolt["to"]
		var start := Vector2(from_tile.x * 32 + 16, from_tile.y * 32 + 16)
		var finish := Vector2(to_tile.x * 32 + 16, to_tile.y * 32 + 16)
		var point := start.lerp(finish, progress)
		draw_circle(point, 3.0, bolt["colour"])
		draw_circle(point, 1.0, COLOUR_HONEY)

	for raw in bursts:
		var burst: Dictionary = raw
		var progress := 1.0 - float(burst["timer"]) / float(burst["total"])
		var centre: Vector2 = burst["pos"]
		var radius := 3.0 + 9.0 * progress
		for index in range(6):
			var angle := index * PI / 3.0
			draw_circle(centre + Vector2(cos(angle), sin(angle)) * radius, 1.0, burst["colour"])

	var font := ThemeDB.fallback_font
	for raw in floaters:
		var floater: Dictionary = raw
		var alpha := 1.0
		if float(floater["timer"]) <= 0.15:
			alpha = float(floater["timer"]) / 0.15
		var base: Color = floater["colour"]
		var colour := Color(base.r, base.g, base.b, alpha)
		draw_string(
			font,
			floater["pos"],
			str(floater["text"]),
			HORIZONTAL_ALIGNMENT_LEFT,
			-1,
			9,
			colour
		)
