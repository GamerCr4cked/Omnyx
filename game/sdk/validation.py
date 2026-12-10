"""Whole-world validation and cross-reference checks."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any

from .banter import BanterPool, load_banter
from .characters import load_characters
from .dialogue import load_dialogue
from .enemies import load_enemies
from .items import load_items
from .loader import World
from .manifest import ID_PATTERN, load_manifest
from .overlays import apply_overlays, validate_overlay_file
from .quests import load_quests
from .schema import WorldError
from .spells import load_spell, load_spells


@dataclass
class ValidationReport:
    world_id: str = ""
    map_count: int = 0
    character_count: int = 0
    enemy_count: int = 0
    spell_count: int = 0
    dialogue_count: int = 0
    quest_count: int = 0
    banter_count: int = 0
    overlay_count: int = 0
    item_count: int = 0
    stage_count: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def validate_world(world_path: Path, *, check_assets: bool = False) -> ValidationReport:
    """Validate manifest, content files, maps, overlays and cross references."""
    report = ValidationReport()
    try:
        manifest = load_manifest(world_path)
        world = World(manifest)
        report.world_id = manifest.id
    except (WorldError, OSError, ValueError) as exc:
        report.errors.append(str(exc))
        return report

    try:
        characters = load_characters(world.path, manifest.characters)
        report.character_count = len(characters)
    except (WorldError, OSError, ValueError) as exc:
        characters = {}
        report.errors.append(str(exc))

    try:
        enemies = load_enemies(world.path)
        report.enemy_count = len(enemies)
    except (WorldError, OSError, ValueError) as exc:
        enemies = {}
        report.errors.append(str(exc))

    try:
        spells = load_spells(world.path, manifest.spells_start)
        spell_dir = world.path / "spells"
        if spell_dir.is_dir():
            for path in sorted(spell_dir.glob("*.json")):
                load_spell(path)
        report.spell_count = len(list(spell_dir.glob("*.json"))) if spell_dir.is_dir() else 0
    except (WorldError, OSError, ValueError) as exc:
        spells = {}
        report.errors.append(str(exc))

    dialogue_dir = world.path / "dialogue"
    dialogue_ids: set[str] = set()
    if dialogue_dir.is_dir():
        for path in sorted(dialogue_dir.glob("*.json")):
            try:
                load_dialogue(world.path, path.stem)
                dialogue_ids.add(path.stem)
            except (WorldError, OSError, ValueError) as exc:
                report.errors.append(str(exc))
    report.dialogue_count = len(dialogue_ids)

    try:
        quests = load_quests(world.path)
        report.quest_count = len(quests)
        _validate_quest_dependencies(quests)
    except (WorldError, OSError, ValueError) as exc:
        quests = []
        report.errors.append(str(exc))

    try:
        items = load_items(world.path)
        report.item_count = len(items)
    except (WorldError, OSError, ValueError) as exc:
        items = {}
        report.errors.append(str(exc))

    try:
        banter = load_banter(world.path)
        BanterPool(banter)
        report.banter_count = len(banter)
    except (WorldError, OSError, ValueError) as exc:
        report.errors.append(str(exc))

    map_ids = set(world.map_ids())
    if manifest.start_map not in map_ids:
        report.errors.append(f"start map '{manifest.start_map}' is not in maps/")
    for map_id in sorted(map_ids):
        try:
            base = world._load_base_map(map_id)
            report.map_count += 1
            if map_id == manifest.start_map:
                if manifest.start_x >= base.width or manifest.start_y >= base.height:
                    report.errors.append(
                        f"world.json start position ({manifest.start_x},{manifest.start_y}) "
                        f"is outside map '{map_id}'"
                    )
                elif base.collision[manifest.start_y * base.width + manifest.start_x]:
                    report.errors.append(
                        f"world.json start position ({manifest.start_x},{manifest.start_y}) "
                        f"is blocked on map '{map_id}'"
                    )

            for obj in base.objects:
                if obj.type in {"companion", "npc"}:
                    character_id = obj.get("char")
                    if character_id and character_id not in characters:
                        report.errors.append(
                            f"maps/{map_id}.json object '{obj.id}' references unknown character '{character_id}'"
                        )
                    dialogue_id = obj.get("dialogue")
                    if dialogue_id and dialogue_id not in dialogue_ids:
                        report.errors.append(
                            f"maps/{map_id}.json object '{obj.id}' references unknown dialogue '{dialogue_id}'"
                        )
                item_id = obj.get("item") if obj.type == "item" else None
                if item_id and item_id not in items:
                    report.errors.append(f"maps/{map_id}.json object '{obj.id}' references unknown item '{item_id}'")
                enemy_id = obj.get("enemy") if obj.type == "enemy" else None
                if enemy_id and enemy_id not in enemies:
                    report.errors.append(
                        f"maps/{map_id}.json object '{obj.id}' references unknown enemy '{enemy_id}'"
                    )
                target = obj.get("to_map") if obj.type == "door" else None
                if target and target not in map_ids:
                    report.errors.append(
                        f"maps/{map_id}.json door '{obj.id}' targets unknown map '{target}'"
                    )

        except (WorldError, OSError, ValueError, KeyError) as exc:
            report.errors.append(str(exc))

    overlay_dir = world.path / "overlays"
    if overlay_dir.is_dir():
        for path in sorted(overlay_dir.glob("*.json")):
            try:
                raw = validate_overlay_file(path)
                target = raw["map"]
                if target not in map_ids:
                    report.errors.append(f"overlays/{path.name} targets unknown map '{target}'")
                    continue
                base = world._load_base_map(target)
                for overlay in raw["overlays"]:
                    report.overlay_count += 1
                    always = dict(overlay)
                    always.pop("when", None)
                    mutated = apply_overlays(base, [always], {})
                    base_ids = {item.id for item in base.objects}
                    for obj in mutated.objects:
                        if obj.id not in base_ids and obj.type in {"npc", "companion"}:
                            character_id = obj.get("char")
                            if character_id and character_id not in characters:
                                report.errors.append(
                                    f"overlays/{path.name} object '{obj.id}' references unknown character '{character_id}'"
                                )
                            dialogue_id = obj.get("dialogue")
                            if dialogue_id and dialogue_id not in dialogue_ids:
                                report.errors.append(
                                    f"overlays/{path.name} object '{obj.id}' references unknown dialogue '{dialogue_id}'"
                                )
                from .overlays import load_overlays
                load_overlays(world.path, target)
            except (WorldError, OSError, ValueError, KeyError) as exc:
                report.errors.append(str(exc))

    # Stage scenes and their shared visual sets are world content too.
    stage_dir = world.path / "stages"
    if stage_dir.is_dir():
        stage_sets: set[str] = set()
        for path in sorted(stage_dir.glob("*.json")):
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                report.errors.append(f"stages/{path.name}: invalid JSON: {exc}")
                continue
            if not isinstance(raw, dict):
                report.errors.append(f"stages/{path.name}: top level must be an object")
                continue
            if raw.get("mode") != "stage":
                continue
            stage_id = raw.get("id")
            if stage_id != path.stem or not isinstance(stage_id, str) or not ID_PATTERN.fullmatch(stage_id):
                report.errors.append(f"stages/{path.name}: id must match its filename")
            set_id = raw.get("set")
            if not isinstance(set_id, str) or not ID_PATTERN.fullmatch(set_id):
                report.errors.append(f"stages/{path.name}: set must be a valid id")
            else:
                stage_sets.add(set_id)
                set_path = stage_dir / f"{set_id}.json"
                if not set_path.is_file():
                    report.errors.append(f"stages/{path.name}: missing set '{set_id}'")
            shots = raw.get("shots")
            if not isinstance(shots, list) or not shots:
                report.errors.append(f"stages/{path.name}: shots must be a non-empty list")
            else:
                for index, shot in enumerate(shots):
                    if not isinstance(shot, dict) or not isinstance(shot.get("text"), str):
                        report.errors.append(f"stages/{path.name}: shot {index} needs text")
            cast = raw.get("cast", {})
            if not isinstance(cast, dict):
                report.errors.append(f"stages/{path.name}: cast must be an object")
            else:
                for character_id, depth in cast.items():
                    if character_id != manifest.playable and character_id not in characters:
                        report.errors.append(f"stages/{path.name}: unknown cast member '{character_id}'")
                    if depth not in {"back", "mid", "front"}:
                        report.errors.append(f"stages/{path.name}: invalid depth '{depth}'")
            report.stage_count += 1

        for set_id in sorted(stage_sets):
            path = stage_dir / f"{set_id}.json"
            if not path.is_file():
                continue
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                report.errors.append(f"stages/{path.name}: invalid set JSON: {exc}")
                continue
            if not isinstance(raw, dict) or raw.get("id") != set_id:
                report.errors.append(f"stages/{path.name}: set id must match its filename")
                continue
            for colour_key in ("sky", "far", "mid", "ground", "foreground"):
                colour = raw.get(colour_key)
                if colour is not None and (
                    not isinstance(colour, list) or len(colour) != 3
                    or any(not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= 255 for v in colour)
                ):
                    report.errors.append(f"stages/{path.name}: {colour_key} must be an RGB triplet")

    if check_assets:
        try:
            if manifest.cover:
                world.resolve_asset(manifest.cover)
            if manifest.player_sprite:
                world.resolve_asset(manifest.player_sprite)
            for character in characters.values():
                world.resolve_asset(character.sprite)
            for enemy in enemies.values():
                world.resolve_asset(enemy.sprite)
        except (WorldError, OSError) as exc:
            report.errors.append(str(exc))

    return report


def _validate_quest_dependencies(quests: list[dict[str, Any]]) -> None:
    side_ids = {
        str(quest["id"]) for quest in quests
        if str(quest.get("type", "main")).lower() in {"side", "side_story", "side-story"}
    }
    for quest in quests:
        quest_type = str(quest.get("type", "main")).lower()
        if quest_type in {"side", "side_story", "side-story"}:
            continue
        references = _quest_condition_refs(quest.get("requires"))
        for step in quest.get("steps", []):
            references.update(_quest_condition_refs(step.get("condition")))
        blocked = sorted(references & side_ids)
        if blocked:
            raise WorldError(
                f"main quest '{quest['id']}' cannot require side stories: {', '.join(blocked)}"
            )


def _quest_condition_refs(condition: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(condition, dict):
        for key, value in condition.items():
            if key == "quests" and isinstance(value, dict):
                found.update(str(quest_id) for quest_id in value)
            elif isinstance(value, (dict, list)):
                found.update(_quest_condition_refs(value))
    elif isinstance(condition, list):
        for value in condition:
            found.update(_quest_condition_refs(value))
    return found
