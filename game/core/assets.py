"""Loading and slicing generated art.

The default atlas is a single PNG plus a JSON table of names. Worlds may point
at their own images through the SDK; the runtime only ever asks for a path.
"""

from __future__ import annotations

import json
from pathlib import Path

import pygame

from . import log
from .paths import DEFAULT_ATLAS_DIR


class AssetError(Exception):
    """A missing or malformed art asset."""


class Atlas:
    """A tile sheet addressed by name."""

    __slots__ = ("tile_size", "image", "tiles", "_by_index")

    def __init__(self, image_path: Path, meta_path: Path) -> None:
        if not image_path.exists():
            raise AssetError(f"atlas image missing: {image_path}")
        if not meta_path.exists():
            raise AssetError(f"atlas metadata missing: {meta_path}")

        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        self.tile_size = int(meta["tile"])
        self.image = pygame.image.load(str(image_path)).convert_alpha()
        columns = int(meta["columns"])

        self.tiles: dict[str, pygame.Surface] = {}
        self._by_index: dict[int, pygame.Surface] = {}
        for name, index in meta["tiles"].items():
            rect = pygame.Rect(
                (index % columns) * self.tile_size,
                (index // columns) * self.tile_size,
                self.tile_size,
                self.tile_size,
            )
            tile = self.image.subsurface(rect).copy()
            self.tiles[name] = tile
            self._by_index[int(index)] = tile
        log.debug("atlas %s: %d tiles", image_path.name, len(self.tiles))

    def tile(self, name: str) -> pygame.Surface:
        try:
            return self.tiles[name]
        except KeyError as exc:
            raise AssetError(f"unknown tile: {name}") from exc

    def by_index(self, index: int) -> pygame.Surface:
        try:
            return self._by_index[index]
        except KeyError as exc:
            raise AssetError(f"tile index not in atlas: {index}") from exc


class SpriteSheet:
    """A grid of equal frames: columns left to right, rows top to bottom."""

    __slots__ = ("frame_w", "frame_h", "columns", "rows", "image")

    def __init__(self, path: Path, frame_w: int, frame_h: int) -> None:
        if not path.exists():
            raise AssetError(f"sprite sheet missing: {path}")
        self.image = pygame.image.load(str(path)).convert_alpha()
        self.frame_w = frame_w
        self.frame_h = frame_h
        width, height = self.image.get_size()
        if width % frame_w or height % frame_h:
            raise AssetError(
                f"{path.name}: {width}x{height} is not a whole grid of "
                f"{frame_w}x{frame_h} frames"
            )
        self.columns = width // frame_w
        self.rows = height // frame_h

    def frame(self, column: int, row: int) -> pygame.Surface:
        rect = pygame.Rect(
            column * self.frame_w,
            row * self.frame_h,
            self.frame_w,
            self.frame_h,
        )
        return self.image.subsurface(rect)


class IconSet:
    """A row of small named icons, used for instinct feedback."""

    __slots__ = ("size", "columns", "image", "names")

    def __init__(self, image_path: Path, meta_path: Path) -> None:
        if not image_path.exists() or not meta_path.exists():
            raise AssetError(f"icon sheet missing: {image_path}")
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        self.size = int(meta["size"])
        self.columns = int(meta["columns"])
        self.image = pygame.image.load(str(image_path)).convert_alpha()
        self.names: dict[str, int] = {
            str(name): int(index) for name, index in meta["icons"].items()
        }

    def get(self, name: str) -> pygame.Surface:
        try:
            index = self.names[name]
        except KeyError as exc:
            raise AssetError(f"unknown icon: {name}") from exc
        rect = pygame.Rect(
            (index % self.columns) * self.size,
            (index // self.columns) * self.size,
            self.size,
            self.size,
        )
        return self.image.subsurface(rect)


_DEFAULT_ATLAS: Atlas | None = None
_DEFAULT_ICONS: IconSet | None = None


def default_atlas() -> Atlas:
    """Load the shipped placeholder atlas once."""
    global _DEFAULT_ATLAS
    if _DEFAULT_ATLAS is None:
        _DEFAULT_ATLAS = Atlas(
            DEFAULT_ATLAS_DIR / "atlas.png",
            DEFAULT_ATLAS_DIR / "atlas.json",
        )
    return _DEFAULT_ATLAS


def default_icons() -> IconSet:
    global _DEFAULT_ICONS
    if _DEFAULT_ICONS is None:
        _DEFAULT_ICONS = IconSet(
            DEFAULT_ATLAS_DIR / "icons.png",
            DEFAULT_ATLAS_DIR / "icons.json",
        )
    return _DEFAULT_ICONS
