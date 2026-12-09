"""Reading world folders into SDK types.

Everything here validates before the runtime sees it. A broken map should fail
with a sentence that names the map and the field, not with a KeyError later.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..core import log
from ..core.paths import ASSETS_DIR, DEFAULT_ATLAS_DIR
from .manifest import load_manifest
from .schema import MapData, MapObject, WorldError, WorldManifest
from .overlays import apply_overlays, load_overlays

VALID_FACINGS = frozenset({"up", "down", "left", "right"})
MAX_MAP_SIDE = 512
TILE_SIZE = 32


class World:
    """One world folder, opened and ready to hand maps to a runtime."""

    def __init__(self, manifest: WorldManifest) -> None:
        self.manifest = manifest
        assert manifest.path is not None
        self.path = manifest.path
        self._maps: dict[str, MapData] = {}

    @classmethod
    def open(cls, world_dir: Path) -> "World":
        return cls(load_manifest(world_dir))

    # -- maps -----------------------------------------------------------------
    def map_ids(self) -> list[str]:
        maps_dir = self.path / "maps"
        if not maps_dir.is_dir():
            return []
        return sorted(path.stem for path in maps_dir.glob("*.json"))

    def load_map(self, map_id: str, state: dict[str, Any] | None = None) -> MapData:
        """Load a map and apply matching conditional overlays for this save state."""
        base = self._load_base_map(map_id)
        overlays = load_overlays(self.path, map_id)
        return apply_overlays(base, overlays, state) if overlays else base

    def _load_base_map(self, map_id: str) -> MapData:
        cached = self._maps.get(map_id)
        if cached is not None:
            return cached

        if not map_id or "/" in map_id or "\\" in map_id or map_id in (".", ".."):
            raise WorldError(f"invalid map id: {map_id!r}")

        path = self.path / "maps" / f"{map_id}.json"
        if not path.exists():
            raise WorldError(f"map '{map_id}' not found in {self.path.name}/maps")

        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise WorldError(f"maps/{map_id}.json: invalid JSON: {exc}") from exc
        if not isinstance(raw, dict):
            raise WorldError(f"maps/{map_id}.json: top level must be an object")

        declared = str(raw.get("id", ""))
        if declared != map_id:
            raise WorldError(
                f"maps/{map_id}.json: id is '{declared}', expected '{map_id}'"
            )

        width = _positive_int(raw.get("width"), f"maps/{map_id}.json width")
        height = _positive_int(raw.get("height"), f"maps/{map_id}.json height")
        if width > MAX_MAP_SIDE or height > MAX_MAP_SIDE:
            raise WorldError(
                f"maps/{map_id}.json: {width}x{height} exceeds {MAX_MAP_SIDE} tiles"
            )

        tile = int(raw.get("tile", TILE_SIZE))
        if tile != TILE_SIZE:
            raise WorldError(
                f"maps/{map_id}.json: tile is {tile}; the grid2d runtime requires {TILE_SIZE}"
            )

        palette = raw.get("palette")
        if not isinstance(palette, list) or not palette:
            raise WorldError(f"maps/{map_id}.json: palette must be a non-empty list")
        if not all(isinstance(name, str) and name for name in palette):
            raise WorldError(f"maps/{map_id}.json: palette entries must be tile names")

        layers_raw = raw.get("layers")
        if not isinstance(layers_raw, dict):
            raise WorldError(f"maps/{map_id}.json: layers must be an object")

        expected = width * height
        layers: dict[str, list[int]] = {}
        for name in ("ground", "decor", "collision"):
            if name == "decor" and name not in layers_raw:
                layers[name] = [-1] * expected
                continue
            if name not in layers_raw:
                raise WorldError(f"maps/{map_id}.json: missing '{name}' layer")
            values = layers_raw[name]
            if not isinstance(values, list) or len(values) != expected:
                length = len(values) if isinstance(values, list) else "not a list"
                raise WorldError(
                    f"maps/{map_id}.json: '{name}' layer has {length} values, "
                    f"expected {expected} ({width}x{height})"
                )
            for index, value in enumerate(values):
                if not isinstance(value, int):
                    raise WorldError(
                        f"maps/{map_id}.json: '{name}' layer value at {index} is not an integer"
                    )
                if name == "collision":
                    if value not in (0, 1):
                        raise WorldError(
                            f"maps/{map_id}.json: collision at {index} is {value}; use 0 or 1"
                        )
                elif value < -1 or value >= len(palette):
                    raise WorldError(
                        f"maps/{map_id}.json: '{name}' index {value} at {index} "
                        f"outside palette (0..{len(palette) - 1})"
                    )
            layers[name] = list(values)

        objects = _parse_objects(raw.get("objects", []), map_id, width, height, self.path)

        data = MapData(
            id=map_id,
            name=str(raw.get("name", map_id)),
            type=str(raw.get("type", "map")),
            width=width,
            height=height,
            tile=tile,
            palette=list(palette),
            layers=layers,
            objects=objects,
            music=str(raw.get("music", "")),
            ambient=str(raw.get("ambient", "")),
            instincts=bool(raw.get("instincts", True)),
            wander=bool(raw.get("wander", True)),
            source=path,
        )
        self._maps[map_id] = data
        log.debug(
            "map '%s' loaded: %dx%d, %d objects", map_id, width, height, len(objects)
        )
        return data

    # -- world content ---------------------------------------------------------
    def load_characters(self):
        from .characters import load_characters
        return load_characters(self.path, self.manifest.characters)

    def load_enemies(self):
        from .enemies import load_enemies
        return load_enemies(self.path)

    def load_spells(self):
        from .spells import load_spells
        return load_spells(self.path, self.manifest.spells_start)

    def load_dialogue(self, dialogue_id: str):
        from .dialogue import load_dialogue
        return load_dialogue(self.path, dialogue_id)

    def load_quests(self):
        from .quests import load_quests
        return load_quests(self.path)

    def load_banter(self):
        from .banter import load_banter
        return load_banter(self.path)

    def load_items(self):
        from .items import load_items
        return load_items(self.path)

    # -- art ------------------------------------------------------------------
    def resolve_asset(self, name: str) -> Path:
        """Find an image in the world first, then the shared/default packs."""
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise WorldError(f"asset path must stay inside the world: {name}")

        candidates = (
            self.path / relative,
            self.path / "assets" / relative,
            DEFAULT_ATLAS_DIR / relative.name,
            ASSETS_DIR / relative,
        )
        for candidate in candidates:
            if candidate.exists():
                return candidate
        raise WorldError(f"asset not found for world '{self.manifest.id}': {name}")


def _positive_int(value: Any, label: str) -> int:
    if not isinstance(value, int) or value <= 0:
        raise WorldError(f"{label} must be a positive integer")
    return value


def _parse_objects(
    raw: Any,
    map_id: str,
    width: int,
    height: int,
    world_path: Path,
) -> list[MapObject]:
    if not isinstance(raw, list):
        raise WorldError(f"maps/{map_id}.json: objects must be a list")

    objects: list[MapObject] = []
    seen: set[str] = set()
    for index, entry in enumerate(raw):
        where = f"maps/{map_id}.json object {index}"
        if not isinstance(entry, dict):
            raise WorldError(f"{where}: must be an object")

        kind = str(entry.get("type", "")).strip()
        object_id = str(entry.get("id", "")).strip()
        if not kind:
            raise WorldError(f"{where}: missing type")
        if not object_id:
            raise WorldError(f"{where}: missing id")
        if object_id in seen:
            raise WorldError(f"{where}: duplicate id '{object_id}'")
        seen.add(object_id)

        x = _int_field(entry, "x", where)
        y = _int_field(entry, "y", where)
        w = _int_field(entry, "w", where, default=1)
        h = _int_field(entry, "h", where, default=1)
        if w < 1 or h < 1:
            raise WorldError(f"{where}: w and h must be at least 1")
        if x < 0 or y < 0 or x + w > width or y + h > height:
            raise WorldError(f"{where}: at ({x},{y}) {w}x{h} is outside the map")

        data = {
            key: value
            for key, value in entry.items()
            if key not in ("type", "id", "x", "y", "w", "h")
        }

        if kind == "door":
            facing = str(data.get("facing", "down"))
            if facing not in VALID_FACINGS:
                raise WorldError(f"{where}: facing must be up/down/left/right")
            target = data.get("to_map", "")
            if target:
                from .manifest import ID_PATTERN
                if not isinstance(target, str) or not ID_PATTERN.fullmatch(target):
                    raise WorldError(f"{where}: to_map must be a valid map id")
                target_path = world_path / "maps" / f"{target}.json"
                if not target_path.exists():
                    raise WorldError(
                        f"{where}: door target map '{target}' does not exist"
                    )
                _int_field(data, "to_x", f"{where}.to_x")
                _int_field(data, "to_y", f"{where}.to_y")

        if kind == "dream_anchor":
            # Validate dream anchor fields
            real_object = data.get("real_object", "")
            if not isinstance(real_object, str) or not real_object:
                raise WorldError(f"{where}: dream_anchor requires 'real_object'")
            actions = data.get("actions", [])
            if not isinstance(actions, list) or not actions:
                raise WorldError(f"{where}: dream_anchor requires 'actions' list")
            valid_actions = {"open", "reveal", "repair", "read"}
            for action in actions:
                if action not in valid_actions:
                    raise WorldError(f"{where}: invalid action '{action}'; must be one of {sorted(valid_actions)}")
            cost = data.get("cost", 1)
            if not isinstance(cost, int) or cost < 1:
                raise WorldError(f"{where}: dream_anchor cost must be a positive integer")
            permanent = data.get("permanent", True)
            if not isinstance(permanent, bool):
                raise WorldError(f"{where}: dream_anchor permanent must be a boolean")

        # Bed and campfire are simple interaction objects; no extra validation needed
        # They are used by the sleep system in world_scene.py

        objects.append(MapObject(kind, object_id, x, y, w, h, data))
    return objects


def _int_field(entry: dict[str, Any], key: str, where: str, default: int | None = None) -> int:
    if key not in entry:
        if default is not None:
            return default
        raise WorldError(f"{where}: missing '{key}'")
    value = entry[key]
    if not isinstance(value, int):
        raise WorldError(f"{where}: '{key}' must be an integer")
    return value
