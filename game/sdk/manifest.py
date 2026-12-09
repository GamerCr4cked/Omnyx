"""Validated world manifest parsing and runtime compatibility gate."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from ..core import log
from .schema import WorldError, WorldManifest

ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_VALID_FACINGS = frozenset({"up", "down", "left", "right"})
SUPPORTED_RUNTIMES = frozenset({"grid2d"})
_REQUIRED = ("id", "title", "runtime", "start_map")


def _id_list(raw: dict[str, Any], key: str) -> tuple[str, ...]:
    value = raw.get(key, [])
    if not isinstance(value, list):
        raise WorldError(f"world.json: '{key}' must be a list of ids")
    result: list[str] = []
    for item in value:
        if not isinstance(item, str) or not ID_PATTERN.fullmatch(item):
            raise WorldError(f"world.json: '{key}' contains invalid id {item!r}")
        if item in result:
            raise WorldError(f"world.json: '{key}' contains duplicate id '{item}'")
        result.append(item)
    return tuple(result)


def _coordinate(raw: dict[str, Any], key: str) -> int:
    value = raw.get(key, 0)
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise WorldError(f"world.json: '{key}' must be a non-negative integer")
    return value


def _safe_asset(value: Any, key: str) -> str:
    if not isinstance(value, str):
        raise WorldError(f"world.json: '{key}' must be a string")
    if value:
        path = Path(value)
        if path.is_absolute() or ".." in path.parts:
            raise WorldError(f"world.json: '{key}' must stay inside the world folder")
    return value


def load_manifest(world_dir: Path) -> WorldManifest:
    world_dir = world_dir.resolve()
    if not world_dir.is_dir():
        raise WorldError(f"world folder not found: {world_dir}")

    manifest_path = world_dir / "world.json"
    if not manifest_path.is_file():
        raise WorldError(f"world.json missing in {world_dir.name}")
    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise WorldError(f"world.json: invalid JSON or encoding: {exc}") from exc
    if not isinstance(raw, dict):
        raise WorldError("world.json: top level must be an object")

    for key in _REQUIRED:
        if not isinstance(raw.get(key), str) or not raw[key].strip():
            raise WorldError(f"world.json: missing or invalid required field '{key}'")

    world_id = raw["id"]
    if not ID_PATTERN.fullmatch(world_id):
        raise WorldError(
            "world.json: id must use lowercase letters, digits, dashes or underscores"
        )
    title = raw["title"].strip()
    runtime = raw["runtime"]
    if runtime not in SUPPORTED_RUNTIMES:
        supported = ", ".join(sorted(SUPPORTED_RUNTIMES))
        raise WorldError(
            f"world '{world_id}' wants runtime '{runtime}', which this build "
            f"cannot play (supported: {supported})"
        )

    start_map = raw["start_map"]
    if not ID_PATTERN.fullmatch(start_map):
        raise WorldError("world.json: start_map must be a valid map id")
    source_map = world_dir / "maps" / f"{start_map}.json"
    if not source_map.is_file():
        raise WorldError(f"start map '{start_map}' not found in {world_dir.name}/maps")

    facing = raw.get("start_facing", "down")
    if not isinstance(facing, str) or facing.lower() not in _VALID_FACINGS:
        raise WorldError("world.json: start_facing must be up/down/left/right")

    characters = _id_list(raw, "characters")
    party_start = _id_list(raw, "party_start")
    spells_start = _id_list(raw, "spells_start")
    unknown_party = sorted(set(party_start) - set(characters))
    if unknown_party:
        raise WorldError(
            f"world.json: party_start contains undeclared characters: {', '.join(unknown_party)}"
        )
    playable = raw.get("playable", "")
    if not isinstance(playable, str) or (playable and not ID_PATTERN.fullmatch(playable)):
        raise WorldError("world.json: playable must be a valid character id")
    for key in ("version", "author", "engine", "blurb", "entry_story", "asset_pack", "player_sprite", "cover"):
        if key in raw and not isinstance(raw[key], str):
            raise WorldError(f"world.json: '{key}' must be a string")

    return_manifest = WorldManifest(
        id=world_id,
        title=title,
        version=raw.get("version", "0.0.0"),
        runtime=runtime,
        start_map=start_map,
        start_x=_coordinate(raw, "start_x"),
        start_y=_coordinate(raw, "start_y"),
        start_facing=facing.lower(),
        author=raw.get("author", ""),
        engine=raw.get("engine", ""),
        blurb=raw.get("blurb", ""),
        cover=_safe_asset(raw.get("cover", ""), "cover"),
        entry_story=raw.get("entry_story", ""),
        characters=characters,
        playable=playable,
        party_start=party_start,
        spells_start=spells_start,
        asset_pack=raw.get("asset_pack", "default"),
        player_sprite=_safe_asset(raw.get("player_sprite", "ren.png"), "player_sprite"),
        raw=raw,
        path=world_dir,
    )
    log.info("world '%s' %s (%s)", return_manifest.id, return_manifest.version, return_manifest.runtime)
    return return_manifest
