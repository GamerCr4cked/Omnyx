"""Small breadth-first searches for companions.

Maps are at most a few thousand tiles and paths are capped, so BFS is both
simpler and fast enough. The player's snake trail handles ordinary following;
this exists for instinct detours and rejoining after one.
"""

from __future__ import annotations

from collections import deque

from ..sdk.schema import MapObject
from .map_loader import GameMap

STEPS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def path_to_tile(
    game_map: GameMap,
    start: tuple[int, int],
    goal: tuple[int, int],
    max_depth: int = 16,
    blocked_extra: frozenset[tuple[int, int]] = frozenset(),
) -> list[tuple[int, int]] | None:
    if start == goal:
        return []
    if game_map.blocked(*goal):
        return None

    frontier: deque[tuple[tuple[int, int], int]] = deque([(start, 0)])
    parents: dict[tuple[int, int], tuple[int, int] | None] = {start: None}

    while frontier:
        (tx, ty), depth = frontier.popleft()
        if depth >= max_depth:
            continue
        for dx, dy in STEPS:
            nx, ny = tx + dx, ty + dy
            if (nx, ny) in parents or (nx, ny) in blocked_extra:
                continue
            if game_map.blocked(nx, ny):
                continue
            parents[(nx, ny)] = (tx, ty)
            if (nx, ny) == goal:
                return _rebuild(parents, goal)
            frontier.append(((nx, ny), depth + 1))
    return None


def path_to_object(
    game_map: GameMap,
    start: tuple[int, int],
    obj: MapObject,
    max_depth: int = 12,
) -> list[tuple[int, int]] | None:
    """Path to any open tile orthogonally adjacent to the object's footprint."""
    goals: set[tuple[int, int]] = set()
    for ty in range(obj.y, obj.y + obj.h):
        for tx in range(obj.x, obj.x + obj.w):
            for dx, dy in STEPS:
                nx, ny = tx + dx, ty + dy
                if not game_map.in_bounds(nx, ny):
                    continue
                if obj.x <= nx < obj.x + obj.w and obj.y <= ny < obj.y + obj.h:
                    continue
                if not game_map.blocked(nx, ny):
                    goals.add((nx, ny))
    if not goals:
        return None
    if start in goals:
        return []

    frontier: deque[tuple[tuple[int, int], int]] = deque([(start, 0)])
    parents: dict[tuple[int, int], tuple[int, int] | None] = {start: None}

    while frontier:
        (tx, ty), depth = frontier.popleft()
        if depth >= max_depth:
            continue
        for dx, dy in STEPS:
            nx, ny = tx + dx, ty + dy
            if (nx, ny) in parents:
                continue
            if game_map.blocked(nx, ny):
                continue
            parents[(nx, ny)] = (tx, ty)
            if (nx, ny) in goals:
                return _rebuild(parents, (nx, ny))
            frontier.append(((nx, ny), depth + 1))
    return None


def _rebuild(
    parents: dict[tuple[int, int], tuple[int, int] | None],
    goal: tuple[int, int],
) -> list[tuple[int, int]]:
    path: list[tuple[int, int]] = []
    node: tuple[int, int] | None = goal
    while node is not None:
        path.append(node)
        node = parents[node]
    path.reverse()
    return path[1:]
