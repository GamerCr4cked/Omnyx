"""Conditional, data-driven map mutations.

Overlay files live in overlays/*.json and target a map by id. Applying
overlays always returns a copy, so a world can load the same map under
different save states without leaking one player's changes into another.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .conditions import evaluate
from .manifest import ID_PATTERN
from .schema import MapData, MapObject, WorldError


def load_overlays(world_path: Path, map_id: str) -> list[dict[str, Any]]:
    if not ID_PATTERN.fullmatch(map_id):
        raise WorldError(f"invalid overlay target map id: {map_id!r}")
    folder = world_path / "overlays"
    if not folder.is_dir():
        return []
    found: list[dict[str, Any]] = []
    seen: set[str] = set()
    for path in sorted(folder.glob("*.json")):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise WorldError(f"overlays/{path.name}: invalid JSON: {exc}") from exc
        if not isinstance(raw, dict):
            raise WorldError(f"overlays/{path.name}: top level must be an object")
        target = raw.get("map")
        if not isinstance(target, str) or not ID_PATTERN.fullmatch(target):
            raise WorldError(f"overlays/{path.name}: map must be a valid map id")
        if target != map_id:
            continue
        entries = raw.get("overlays")
        if not isinstance(entries, list):
            raise WorldError(f"overlays/{path.name}: overlays must be a list")
        for index, overlay in enumerate(entries):
            where = f"overlays/{path.name} entry {index}"
            _validate_overlay(overlay, where)
            overlay_id = overlay["id"]
            if overlay_id in seen:
                raise WorldError(f"{where}: duplicate overlay id '{overlay_id}' for map '{map_id}'")
            seen.add(overlay_id)
            found.append(dict(overlay))
    return found


def validate_overlay_file(path: Path) -> dict[str, Any]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise WorldError(f"overlays/{path.name}: invalid JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise WorldError(f"overlays/{path.name}: top level must be an object")
    target = raw.get("map")
    if not isinstance(target, str) or not ID_PATTERN.fullmatch(target):
        raise WorldError(f"overlays/{path.name}: map must be a valid map id")
    entries = raw.get("overlays")
    if not isinstance(entries, list):
        raise WorldError(f"overlays/{path.name}: overlays must be a list")
    seen: set[str] = set()
    for index, overlay in enumerate(entries):
        _validate_overlay(overlay, f"overlays/{path.name} entry {index}")
        if overlay["id"] in seen:
            raise WorldError(f"overlays/{path.name}: duplicate overlay id '{overlay['id']}'")
        seen.add(overlay["id"])
    return raw


def apply_overlays(
    map_data: MapData,
    overlays: list[Mapping[str, Any]],
    state: Mapping[str, Any] | None = None,
) -> MapData:
    """Return a mutated copy of a map after applying matching overlays in order."""
    result = copy.deepcopy(map_data)
    snapshot = state or {}
    flags, items = snapshot.get("flags", {}), snapshot.get("items", {})
    moods, quests = snapshot.get("moods", {}), snapshot.get("quests", {})
    for overlay in overlays:
        if not evaluate(
            overlay.get("when"),
            flags=flags if isinstance(flags, Mapping) else {},
            items=items if isinstance(items, Mapping) else {},
            moods=moods if isinstance(moods, Mapping) else {},
            quests=quests if isinstance(quests, Mapping) else {},
        ):
            continue
        _apply_one(result, overlay)
    return result


def _validate_overlay(raw: Any, where: str) -> None:
    if not isinstance(raw, Mapping):
        raise WorldError(f"{where}: overlay must be an object")
    overlay_id = raw.get("id")
    if not isinstance(overlay_id, str) or not ID_PATTERN.fullmatch(overlay_id):
        raise WorldError(f"{where}: id must be a valid lowercase id")
    for key in ("collision", "decor", "objects_add", "objects_remove"):
        if key in raw and not isinstance(raw[key], list):
            raise WorldError(f"{where}: {key} must be a list")
    for index, change in enumerate(raw.get("collision", [])):
        label = f"{where}.collision[{index}]"
        if not isinstance(change, Mapping):
            raise WorldError(f"{label} must be an object")
        _positive_rect(change, label, require_size=False)
        if change.get("value") not in (0, 1):
            raise WorldError(f"{label}.value must be 0 or 1")
    for index, change in enumerate(raw.get("decor", [])):
        label = f"{where}.decor[{index}]"
        if not isinstance(change, Mapping):
            raise WorldError(f"{label} must be an object")
        _integer(change, "x", label)
        _integer(change, "y", label)
        if not isinstance(change.get("tile"), str) or not change["tile"]:
            raise WorldError(f"{label}.tile must be a tile name")
    for index, obj in enumerate(raw.get("objects_add", [])):
        label = f"{where}.objects_add[{index}]"
        if not isinstance(obj, Mapping):
            raise WorldError(f"{label} must be an object")
        if not isinstance(obj.get("type"), str) or not obj["type"]:
            raise WorldError(f"{label}.type is required")
        if not isinstance(obj.get("id"), str) or not ID_PATTERN.fullmatch(obj["id"]):
            raise WorldError(f"{label}.id must be a valid lowercase id")
        _positive_rect(obj, label, require_size=False)
    for index, object_id in enumerate(raw.get("objects_remove", [])):
        if not isinstance(object_id, str) or not ID_PATTERN.fullmatch(object_id):
            raise WorldError(f"{where}.objects_remove[{index}] must be an object id")


def _integer(raw: Mapping[str, Any], key: str, where: str) -> int:
    value = raw.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise WorldError(f"{where}.{key} must be an integer")
    return value


def _positive_rect(raw: Mapping[str, Any], where: str, require_size: bool = True) -> None:
    x, y = _integer(raw, "x", where), _integer(raw, "y", where)
    w = _integer(raw, "w", where) if require_size or "w" in raw else 1
    h = _integer(raw, "h", where) if require_size or "h" in raw else 1
    if x < 0 or y < 0 or w < 1 or h < 1:
        raise WorldError(f"{where} has invalid coordinates or dimensions")


def _apply_one(data: MapData, overlay: Mapping[str, Any]) -> None:
    for index, change in enumerate(overlay.get("collision", [])):
        x, y = int(change["x"]), int(change["y"])
        w, h = int(change.get("w", 1)), int(change.get("h", 1))
        if x + w > data.width or y + h > data.height:
            raise WorldError(f"overlay '{overlay['id']}' collision[{index}] is outside map '{data.id}'")
        value = int(change["value"])
        for ty in range(y, y + h):
            for tx in range(x, x + w):
                data.collision[ty * data.width + tx] = value

    for index, change in enumerate(overlay.get("decor", [])):
        x, y, tile = int(change["x"]), int(change["y"]), str(change["tile"])
        if not (0 <= x < data.width and 0 <= y < data.height):
            raise WorldError(f"overlay '{overlay['id']}' decor[{index}] is outside map '{data.id}'")
        if tile not in data.palette:
            raise WorldError(f"overlay '{overlay['id']}' uses unknown tile '{tile}' on map '{data.id}'")
        data.decor[y * data.width + x] = data.palette.index(tile)

    remove_ids = set(overlay.get("objects_remove", []))
    if remove_ids:
        data.objects = [obj for obj in data.objects if obj.id not in remove_ids]
    existing = {obj.id for obj in data.objects}
    for raw in overlay.get("objects_add", []):
        object_id = str(raw["id"])
        if object_id in existing:
            raise WorldError(f"overlay '{overlay['id']}' duplicates object id '{object_id}'")
        x, y = int(raw["x"]), int(raw["y"])
        w, h = int(raw.get("w", 1)), int(raw.get("h", 1))
        if x < 0 or y < 0 or w < 1 or h < 1 or x + w > data.width or y + h > data.height:
            raise WorldError(f"overlay '{overlay['id']}' object '{object_id}' is outside map '{data.id}'")
        payload = {key: value for key, value in raw.items() if key not in {"type", "id", "x", "y", "w", "h"}}
        data.objects.append(MapObject(str(raw["type"]), object_id, x, y, w, h, payload))
        existing.add(object_id)
