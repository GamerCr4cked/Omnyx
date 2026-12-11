class_name OmnyxHealth
extends RefCounted

## Health, damage and recovery for every fighter.
##
## One component keeps the numbers in one place: player, companions and
## enemies all take damage the same way. Feel timers (flash, invulnerability)
## live here; knockback and hitstop belong to the combat director.

const INVULN_TIME := 0.25
const FLASH_TIME := 0.16
const DOWNED_TIME := 8.0

var maximum := 1
var hp := 1
var invuln := 0.0
var flash := 0.0
var downed := false
var revive_timer := 0.0


func _init(max_hp: int = 1) -> void:
	maximum = maxi(1, max_hp)
	hp = maximum


func alive() -> bool:
	return hp > 0 and not downed


func fraction() -> float:
	return float(hp) / float(maximum)


func reset(full: bool = true) -> void:
	hp = maximum if full else maxi(1, maximum / 2)
	invuln = 0.0
	flash = 0.0
	downed = false
	revive_timer = 0.0


func tick(delta: float) -> void:
	if invuln > 0.0:
		invuln = maxf(0.0, invuln - delta)
	if flash > 0.0:
		flash = maxf(0.0, flash - delta)
	if downed:
		if revive_timer > 0.0:
			revive_timer = maxf(0.0, revive_timer - delta)
		if revive_timer == 0.0:
			reset(false)


## Apply damage if vulnerable. Returns true when the hit landed.
func hurt(amount: int) -> bool:
	if amount <= 0 or invuln > 0.0 or downed:
		return false
	hp = maxi(0, hp - amount)
	invuln = INVULN_TIME
	flash = FLASH_TIME
	if hp == 0:
		downed = true
		revive_timer = DOWNED_TIME
	return true


## Bring a downed fighter back at half health. Returns true if it did.
func revive_now() -> bool:
	if not downed:
		return false
	reset(false)
	return true
