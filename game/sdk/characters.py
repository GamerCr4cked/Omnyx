"""Reading companion definitions.

The runtime only needs generic behaviour: how close to follow, how to fight, and
which obstacle an instinct resolves. Names, backstories and portraits stay in
the world's data and are never interpreted here.

Mood meters are simple named integers (default 0..10) that worlds can use to
gate interactions, vary banter, or change instinct willingness. The runtime
stores and exposes them; the world decides what they mean.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .manifest import ID_PATTERN
from .schema import CharacterDef, WorldError

SUPPORTED_INSTINCTS = frozenset({"climb", "scent", "illusion", "force", "magic"})
SUPPORTED_STANCES = frozenset({"interceptor", "flanker", "support", "vanguard"})

DEFAULT_MOODS = ("trust", "warmth", "tension")
MOOD_MIN, MOOD_MAX = 0, 10


def load_characters(world_path: Path, ids: tuple[str, ...] = ()) -> dict[str, CharacterDef]:
    """Load the characters a world declares, in order.

    ``ids`` comes from the manifest. When it is empty the folder is scanned so a
    world can still be opened while its cast is being authored.
    """
    folder = world_path / "characters"
    if ids:
        paths = []
        for character_id in ids:
            path = folder / f"{character_id}.json"
            if not path.exists():
                raise WorldError(
                    f"world.json lists character '{character_id}' but "
                    f"characters/{character_id}.json is missing"
                )
            paths.append(path)
    else:
        paths = sorted(folder.glob("*.json")) if folder.is_dir() else []

    characters: dict[str, CharacterDef] = {}
    for path in paths:
        character = load_character(path)
        if character.id in characters:
            raise WorldError(f"duplicate character id '{character.id}'")
        characters[character.id] = character
    return characters


def load_character(path: Path) -> CharacterDef:
    if not path.exists():
        raise WorldError(f"character file not found: {path}")

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise WorldError(f"characters/{path.name}: invalid JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise WorldError(f"characters/{path.name}: top level must be an object")

    character_id = str(raw.get("id", "")).strip()
    if not ID_PATTERN.match(character_id):
        raise WorldError(
            f"characters/{path.name}: id must be lowercase letters, digits, "
            "dashes or underscores"
        )
    if path.stem != character_id:
        raise WorldError(
            f"characters/{path.name}: id is '{character_id}', expected '{path.stem}'"
        )

    name = str(raw.get("name", "")).strip()
    if not name:
        raise WorldError(f"characters/{path.name}: missing 'name'")

    sprite = str(raw.get("sprite", f"{character_id}.png"))

    health = raw.get("health", 10)
    if not isinstance(health, int) or not 1 <= health <= 999:
        raise WorldError(f"characters/{path.name}: health must be 1..999")

    ai = raw.get("ai", {})
    if not isinstance(ai, dict):
        raise WorldError(f"characters/{path.name}: 'ai' must be an object")
    follow_distance = ai.get("follow_distance", 2)
    if not isinstance(follow_distance, int) or not 0 < follow_distance <= 10:
        raise WorldError(
            f"characters/{path.name}: ai.follow_distance must be 1..10 tiles"
        )
    stance = str(ai.get("stance", "flanker"))
    if stance not in SUPPORTED_STANCES:
        raise WorldError(
            f"characters/{path.name}: unknown stance '{stance}' "
            f"(supported: {', '.join(sorted(SUPPORTED_STANCES))})"
        )

    instinct = raw.get("instinct", {})
    if not isinstance(instinct, dict):
        raise WorldError(f"characters/{path.name}: 'instinct' must be an object")
    instinct_type = str(instinct.get("type", ""))
    if instinct_type not in SUPPORTED_INSTINCTS:
        raise WorldError(
            f"characters/{path.name}: unknown instinct '{instinct_type}' "
            f"(supported: {', '.join(sorted(SUPPORTED_INSTINCTS))})"
        )
    instinct_range = instinct.get("range", 3)
    if not isinstance(instinct_range, int) or not 1 <= instinct_range <= 8:
        raise WorldError(
            f"characters/{path.name}: instinct.range must be 1..8 tiles"
        )

    tags_raw = instinct.get("tags", [instinct_type])
    if not isinstance(tags_raw, list) or not tags_raw:
        raise WorldError(
            f"characters/{path.name}: instinct.tags must be a non-empty list"
        )
    tags: list[str] = []
    for tag in tags_raw:
        if not isinstance(tag, str) or not tag:
            raise WorldError(f"characters/{path.name}: instinct tags must be strings")
        tags.append(tag)

    moods: dict[str, tuple[int, int, int]] = {}
    moods_raw = raw.get("moods", {})
    if isinstance(moods_raw, dict):
        for mood_name, mood_data in moods_raw.items():
            if mood_name not in DEFAULT_MOODS:
                raise WorldError(
                    f"characters/{path.name}: unknown mood '{mood_name}' "
                    f"(supported: {', '.join(DEFAULT_MOODS)})"
                )
            if isinstance(mood_data, dict):
                default = int(mood_data.get("default", 5))
                minimum = int(mood_data.get("min", MOOD_MIN))
                maximum = int(mood_data.get("max", MOOD_MAX))
            else:
                default = int(mood_data)
                minimum, maximum = MOOD_MIN, MOOD_MAX
            if not (minimum <= default <= maximum):
                raise WorldError(
                    f"characters/{path.name}: mood '{mood_name}' default {default} "
                    f"not in range [{minimum}, {maximum}]"
                )
            moods[mood_name] = (default, minimum, maximum)
    # Fill in defaults for any unspecified moods
    for mood_name in DEFAULT_MOODS:
        if mood_name not in moods:
            moods[mood_name] = (5, MOOD_MIN, MOOD_MAX)

    return CharacterDef(
        id=character_id,
        name=name,
        sprite=sprite,
        follow_distance=follow_distance,
        stance=stance,
        instinct=instinct_type,
        instinct_range=instinct_range,
        instinct_tags=tuple(tags),
        health=health,
        moods=moods,
        raw=raw,
    )
