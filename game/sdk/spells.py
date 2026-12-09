"""Reading spell definitions.

Every spell is a weapon and a key: it carries combat numbers and a list of map
tags it can open. The runtime compares tags; the world decides what they mean.
"""

from __future__ import annotations

import json
from pathlib import Path

from .manifest import ID_PATTERN
from .schema import SpellDef, WorldError

MIN_DAMAGE, MAX_DAMAGE = 0, 99
MIN_RANGE, MAX_RANGE = 1, 8
MIN_MANA, MAX_MANA = 0, 99
MIN_COOLDOWN, MAX_COOLDOWN = 0.05, 10.0


def load_spells(world_path: Path, ids: tuple[str, ...] = ()) -> dict[str, SpellDef]:
    """Load the spells a world starts Ren with, in declared order."""
    folder = world_path / "spells"
    spells: dict[str, SpellDef] = {}
    for spell_id in ids:
        path = folder / f"{spell_id}.json"
        if not path.exists():
            raise WorldError(
                f"world.json lists spell '{spell_id}' but "
                f"spells/{spell_id}.json is missing"
            )
        spells[spell_id] = load_spell(path)
    return spells


def load_spell(path: Path) -> SpellDef:
    if not path.exists():
        raise WorldError(f"spell file not found: {path}")

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise WorldError(f"spells/{path.name}: invalid JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise WorldError(f"spells/{path.name}: top level must be an object")

    spell_id = str(raw.get("id", "")).strip()
    if not ID_PATTERN.match(spell_id):
        raise WorldError(
            f"spells/{path.name}: id must be lowercase letters, digits, "
            "dashes or underscores"
        )
    if path.stem != spell_id:
        raise WorldError(
            f"spells/{path.name}: id is '{spell_id}', expected '{path.stem}'"
        )

    damage = _number(raw.get("damage", 0), f"spells/{path.name}.damage", int)
    _check_range(damage, MIN_DAMAGE, MAX_DAMAGE, f"spells/{path.name}.damage")
    reach = _number(raw.get("range", 1), f"spells/{path.name}.range", int)
    _check_range(reach, MIN_RANGE, MAX_RANGE, f"spells/{path.name}.range")
    mana = _number(raw.get("mana", 0), f"spells/{path.name}.mana", int)
    _check_range(mana, MIN_MANA, MAX_MANA, f"spells/{path.name}.mana")
    cooldown = _number(raw.get("cooldown", 0.8), f"spells/{path.name}.cooldown", float)
    _check_range(cooldown, MIN_COOLDOWN, MAX_COOLDOWN, f"spells/{path.name}.cooldown")

    opens_raw = raw.get("opens", [])
    if not isinstance(opens_raw, list):
        raise WorldError(f"spells/{path.name}: opens must be a list")
    opens: list[str] = []
    for tag in opens_raw:
        if not isinstance(tag, str) or not tag:
            raise WorldError(f"spells/{path.name}: opens must be tag strings")
        opens.append(tag)

    element = str(raw.get("element", "mind"))
    if not element.strip():
        raise WorldError(f"spells/{path.name}: element must not be empty")

    return SpellDef(
        id=spell_id,
        name=str(raw.get("name", spell_id)),
        damage=damage,
        reach=reach,
        element=element,
        mana=mana,
        cooldown=cooldown,
        opens=tuple(opens),
        projectile=bool(raw.get("projectile", False)),
        raw=raw,
    )


def _number(value, label: str, kind):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise WorldError(f"{label} must be a number")
    return kind(value)


def _check_range(value, minimum, maximum, label: str) -> None:
    if not (minimum <= value <= maximum):
        raise WorldError(f"{label} must be {minimum}..{maximum}, got {value}")
