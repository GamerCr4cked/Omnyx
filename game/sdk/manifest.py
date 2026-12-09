"""`world.json` parsing and the runtime gate.

The hub can list any world. Launching one asks this module whether the build
knows how to play it, which is how a future 3D runtime slots in without
touching the library.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from ..core import log
from .schema import WorldError, WorldManifest

ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_VALID_FACINGS = frozenset({"up", "down", "left", "right"})

# Runtimes this build can actually play. Add one string per new runtime.
SUPPORTED_RUNTIMES = frozenset({"grid2d"})

_REQUIRED = ("id", "title", "runtime", "start_map")


def load_manifest(world_dir: Path) -> WorldManifest:
    world_dir = world_dir.resolve()
    if not world_dir.is_dir():
        raise WorldError(f"world folder not found: {world_dir}")

    manifest_path = world_dir / "world.json"
    if not manifest_path.exists():
        raise WorldError(f"world.json missing in {world_dir.name}")

    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise WorldError(f"{manifest_path.name}: invalid JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise WorldError(f"{manifest_path.name}: top level must be an object")

    for key in _REQUIRED:
        if not raw.get(key):
            raise WorldError(f"{manifest_path.name}: missing required field '{key}'")

    world_id = str(raw["id"])
    if not ID_PATTERN.match(world_id):
        raise WorldError(
            f"{manifest_path.name}: id '{world_id}' must be lowercase letters, "
            "digits, dashes or underscores"
        )

    runtime = str(raw["runtime"])
    if runtime not in SUPPORTED_RUNTIMES:
        supported = ", ".join(sorted(SUPPORTED_RUNTIMES))
        raise WorldError(
            f"world '{world_id}' wants runtime '{runtime}', which this build "
            f"cannot play (supported: {supported})"
        )

    facing = str(raw.get("start_facing", "down")).lower()
    if facing not in _VALID_FACINGS:
        raise WorldError(f"{manifest_path.name}: start_facing must be up/down/left/right")

    source_map = world_dir / "maps" / f"{raw['start_map']}.json"
    if not source_map.exists():
        raise WorldError(f"start map '{raw['start_map']}' not found in {world_dir.name}/maps")

    manifest = WorldManifest(
        id=world_id,
        title=str(raw["title"]),
        version=str(raw.get("version", "0.0.0")),
        runtime=runtime,
        start_map=str(raw["start_map"]),
        start_x=int(raw.get("start_x", 0)),
        start_y=int(raw.get("start_y", 0)),
        start_facing=facing,
        author=str(raw.get("author", "")),
        engine=str(raw.get("engine", "")),
        blurb=str(raw.get("blurb", "")),
        cover=str(raw.get("cover", "")),
        entry_story=str(raw.get("entry_story", "")),
        characters=tuple(raw.get("characters", ())),
        playable=str(raw.get("playable", "")),
        party_start=tuple(raw.get("party_start", ())),
        spells_start=tuple(raw.get("spells_start", ())),
        asset_pack=str(raw.get("asset_pack", "default")),
        player_sprite=str(raw.get("player_sprite", "ren.png")),
        raw=raw,
        path=world_dir,
    )
    log.info("world '%s' %s (%s)", manifest.id, manifest.version, manifest.runtime)
    return manifest
