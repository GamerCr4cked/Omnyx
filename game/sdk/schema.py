"""Types the SDK hands to a runtime.

These are deliberately plain. A world is data; nothing here knows how any
particular world plays.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class WorldError(Exception):
    """A world folder is missing something or disagrees with the contract."""


@dataclass(frozen=True)
class MapObject:
    """One placed thing: a door, an NPC, a trigger, a sign."""

    type: str
    id: str
    x: int
    y: int
    w: int = 1
    h: int = 1
    data: dict[str, Any] = field(default_factory=dict)

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)

    @property
    def door_target(self) -> str:
        """Destination map, or empty when the door uses the return stack."""
        value = self.data.get("to_map", "")
        return value if isinstance(value, str) else ""

    @property
    def door_facing(self) -> str:
        value = self.data.get("facing", "down")
        return value if value in ("up", "down", "left", "right") else "down"


@dataclass
class MapData:
    """A parsed map. Layers are row-major and already length-checked."""

    id: str
    name: str
    type: str
    width: int
    height: int
    tile: int
    palette: list[str]
    layers: dict[str, list[int]]
    objects: list[MapObject]
    music: str = ""
    ambient: str = ""
    instincts: bool = True
    wander: bool = True
    source: Path | None = None

    @property
    def ground(self) -> list[int]:
        return self.layers["ground"]

    @property
    def decor(self) -> list[int]:
        return self.layers["decor"]

    @property
    def collision(self) -> list[int]:
        return self.layers["collision"]

    def objects_of(self, kind: str) -> list[MapObject]:
        return [obj for obj in self.objects if obj.type == kind]


@dataclass(frozen=True)
class CharacterDef:
    """One companion, reduced to the generic behaviour the runtime understands."""

    id: str
    name: str
    sprite: str
    follow_distance: int
    stance: str
    instinct: str
    instinct_range: int
    instinct_tags: tuple[str, ...]
    health: int = 10
    moods: dict[str, tuple[int, int, int]] = field(default_factory=dict)  # name -> (default, min, max)
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class EnemyDef:
    """One hostile archetype: numbers only, no world-specific behaviour."""

    id: str
    name: str
    sprite: str
    health: int
    damage: int
    speed: float
    aggro: int
    attack_range: int
    windup: float
    recover: float
    leash: int
    xp: int = 0
    tags: tuple[str, ...] = ()
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SpellDef:
    """A spell's combat effect and the map tags it can open."""

    id: str
    name: str
    damage: int
    reach: int
    element: str
    mana: int
    cooldown: float
    opens: tuple[str, ...] = ()
    projectile: bool = False
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ItemDef:
    """A generic world item; effects remain data-driven."""
    id: str
    name: str
    stack_size: int
    kind: str
    consumable: bool
    description: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class WorldManifest:
    """`world.json`, parsed and checked for the fields the platform needs."""

    id: str
    title: str
    version: str
    runtime: str
    start_map: str
    start_x: int = 0
    start_y: int = 0
    start_facing: str = "down"
    author: str = ""
    engine: str = ""
    blurb: str = ""
    cover: str = ""
    entry_story: str = ""
    characters: tuple[str, ...] = ()
    playable: str = ""
    party_start: tuple[str, ...] = ()
    spells_start: tuple[str, ...] = ()
    asset_pack: str = "default"
    player_sprite: str = "ren.png"
    raw: dict[str, Any] = field(default_factory=dict)
    path: Path | None = None
