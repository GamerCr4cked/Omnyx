"""Reading enemy definitions.

Enemies are generic data: health, damage, how fast they move, how close they
notice. The runtime never knows what a "wolf" is, only that an enemy with those
numbers exists. Worlds name and draw them.
"""

from __future__ import annotations

import json
from pathlib import Path

from .manifest import ID_PATTERN
from .schema import EnemyDef, WorldError

MIN_HEALTH, MAX_HEALTH = 1, 999
MIN_DAMAGE, MAX_DAMAGE = 1, 99
MIN_SPEED, MAX_SPEED = 0.08, 3.0
MIN_AGGRO, MAX_AGGRO = 1, 12
MIN_RANGE, MAX_RANGE = 1, 4
MIN_WINDUP, MAX_WINDUP = 0.05, 1.5
MIN_RECOVER, MAX_RECOVER = 0.0, 2.0
MIN_LEASH, MAX_LEASH = 2, 30


def load_enemies(world_path: Path) -> dict[str, EnemyDef]:
    """Load every `enemies/*.json`. An absent folder is an empty bestiary."""
    folder = world_path / "enemies"
    if not folder.is_dir():
        return {}

    enemies: dict[str, EnemyDef] = {}
    for path in sorted(folder.glob("*.json")):
        enemy = load_enemy(path)
        if enemy.id in enemies:
            raise WorldError(f"duplicate enemy id '{enemy.id}'")
        enemies[enemy.id] = enemy
    return enemies


def load_enemy(path: Path) -> EnemyDef:
    if not path.exists():
        raise WorldError(f"enemy file not found: {path}")

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise WorldError(f"enemies/{path.name}: invalid JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise WorldError(f"enemies/{path.name}: top level must be an object")

    enemy_id = str(raw.get("id", "")).strip()
    if not ID_PATTERN.match(enemy_id):
        raise WorldError(
            f"enemies/{path.name}: id must be lowercase letters, digits, "
            "dashes or underscores"
        )
    if path.stem != enemy_id:
        raise WorldError(
            f"enemies/{path.name}: id is '{enemy_id}', expected '{path.stem}'"
        )

    health = _number(raw.get("health"), f"enemies/{path.name}.health", int)
    _check_range(health, MIN_HEALTH, MAX_HEALTH, f"enemies/{path.name}.health")
    damage = _number(raw.get("damage"), f"enemies/{path.name}.damage", int)
    _check_range(damage, MIN_DAMAGE, MAX_DAMAGE, f"enemies/{path.name}.damage")
    speed = _number(raw.get("speed", 0.4), f"enemies/{path.name}.speed", float)
    _check_range(speed, MIN_SPEED, MAX_SPEED, f"enemies/{path.name}.speed")
    aggro = _number(raw.get("aggro", 5), f"enemies/{path.name}.aggro", int)
    _check_range(aggro, MIN_AGGRO, MAX_AGGRO, f"enemies/{path.name}.aggro")
    attack_range = _number(raw.get("range", 1), f"enemies/{path.name}.range", int)
    _check_range(attack_range, MIN_RANGE, MAX_RANGE, f"enemies/{path.name}.range")
    windup = _number(raw.get("windup", 0.22), f"enemies/{path.name}.windup", float)
    _check_range(windup, MIN_WINDUP, MAX_WINDUP, f"enemies/{path.name}.windup")
    recover = _number(raw.get("recover", 0.5), f"enemies/{path.name}.recover", float)
    _check_range(recover, MIN_RECOVER, MAX_RECOVER, f"enemies/{path.name}.recover")
    leash = _number(raw.get("leash", 10), f"enemies/{path.name}.leash", int)
    _check_range(leash, MIN_LEASH, MAX_LEASH, f"enemies/{path.name}.leash")
    xp = raw.get("xp", 0)
    if not isinstance(xp, int) or isinstance(xp, bool) or not 0 <= xp <= 99999:
        raise WorldError(f"enemies/{path.name}.xp must be 0..99999")

    tags_raw = raw.get("tags", [])
    if not isinstance(tags_raw, list):
        raise WorldError(f"enemies/{path.name}: tags must be a list")
    tags: list[str] = []
    for tag in tags_raw:
        if not isinstance(tag, str) or not tag:
            raise WorldError(f"enemies/{path.name}: tags must be strings")
        tags.append(tag)

    return EnemyDef(
        id=enemy_id,
        name=str(raw.get("name", enemy_id)),
        sprite=str(raw.get("sprite", f"{enemy_id}.png")),
        health=health,
        damage=damage,
        speed=speed,
        aggro=aggro,
        attack_range=attack_range,
        windup=windup,
        recover=recover,
        leash=leash,
        xp=xp,
        tags=tuple(tags),
        raw=raw,
    )


def _number(value, label: str, kind):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise WorldError(f"{label} must be a number")
    return kind(value)


def _check_range(value, minimum, maximum, label: str) -> None:
    if not (minimum <= value <= maximum):
        raise WorldError(f"{label} must be {minimum}..{maximum}, got {value}")
