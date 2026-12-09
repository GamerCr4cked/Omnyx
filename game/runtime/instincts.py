"""Matching instinct types to map objects and applying the result.

A world decides what objects exist and which tags a companion can resolve. The
runtime only compares strings; it has no idea what a "bramble" or a "ledge" is.
"""

from __future__ import annotations

from ..sdk.schema import CharacterDef, MapObject
from .map_loader import GameMap


def object_tags(obj: MapObject) -> set[str]:
    tags = {obj.type}
    tag = obj.get("tag")
    if isinstance(tag, str) and tag:
        tags.add(tag)
    extra = obj.get("tags")
    if isinstance(extra, list):
        tags.update(str(value) for value in extra if value)
    return tags


def object_distance(tx: int, ty: int, obj: MapObject) -> int:
    """Manhattan distance from a tile to the nearest tile of the object."""
    dx = max(obj.x - tx, 0, tx - (obj.x + obj.w - 1))
    dy = max(obj.y - ty, 0, ty - (obj.y + obj.h - 1))
    return dx + dy


def find_target(
    game_map: GameMap,
    character: CharacterDef,
    tx: int,
    ty: int,
    claimed: set[str],
) -> MapObject | None:
    wanted = set(character.instinct_tags)
    best: MapObject | None = None
    best_distance = 999
    for obj in game_map.data.objects:
        if obj.id in claimed or obj.id in game_map.resolved:
            continue
        if not wanted.intersection(object_tags(obj)):
            continue
        distance = object_distance(tx, ty, obj)
        if distance > character.instinct_range:
            continue
        if distance < best_distance:
            best = obj
            best_distance = distance
    return best


def resolve_object(game_map: GameMap, obj: MapObject) -> list[tuple[int, int]]:
    """Apply the object's mutation and return the tiles the renderer must patch."""
    return game_map.mutate_object(obj)
