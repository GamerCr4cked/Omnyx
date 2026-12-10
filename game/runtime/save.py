"""Versioned, atomic per-world save slots.

Saves live outside the install directory so portable and packaged builds share
the same persistence rules and updates cannot overwrite player progress.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SAVE_VERSION = 1
SLOT_COUNT = 3


class SaveError(Exception):
    """A save is missing, malformed, incompatible, or could not be written."""


def user_data_dir() -> Path:
    if os.name == "nt":
        root = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return root / "Omnyx"


class SaveStore:
    """Owns the save directory and the three slots available to each world."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root is not None else user_data_dir() / "saves"

    @staticmethod
    def _safe_id(world_id: str) -> str:
        if not world_id or any(ch not in "abcdefghijklmnopqrstuvwxyz0123456789_-" for ch in world_id):
            raise SaveError(f"invalid world id for save: {world_id!r}")
        return world_id

    def path_for(self, world_id: str, slot: int) -> Path:
        world_id = self._safe_id(world_id)
        if not isinstance(slot, int) or isinstance(slot, bool) or not 0 <= slot <= SLOT_COUNT:
            raise SaveError(f"slot must be 0 (autosave) or between 1 and {SLOT_COUNT}")
        filename = "autosave.json" if slot == 0 else f"slot_{slot}.json"
        return self.root / world_id / filename

    def list_slots(self, world_id: str) -> list[dict[str, Any] | None]:
        result: list[dict[str, Any] | None] = []
        for slot in range(1, SLOT_COUNT + 1):
            path = self.path_for(world_id, slot)
            if not path.is_file():
                result.append(None)
                continue
            try:
                data = self.load(world_id, slot)
                result.append({
                    "slot": slot,
                    "saved_at": data.get("saved_at", ""),
                    "map": data.get("map", ""),
                    "playtime": data.get("playtime", 0),
                })
            except SaveError:
                result.append({"slot": slot, "corrupt": True})
        return result

    def save(self, world_id: str, slot: int, state: dict[str, Any]) -> Path:
        path = self.path_for(world_id, slot)
        if not isinstance(state, dict):
            raise SaveError("save state must be an object")
        payload = dict(state)
        payload.update({
            "version": SAVE_VERSION,
            "world": world_id,
            "slot": slot,
            "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        })
        path.parent.mkdir(parents=True, exist_ok=True)
        temp_name = None
        try:
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", newline="\n", dir=path.parent,
                prefix=f".{path.name}.", suffix=".tmp", delete=False,
            ) as handle:
                temp_name = handle.name
                json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_name, path)
        except (OSError, TypeError, ValueError) as exc:
            if temp_name:
                try:
                    Path(temp_name).unlink(missing_ok=True)
                except OSError:
                    pass
            raise SaveError(f"could not write save slot {slot}: {exc}") from exc
        return path

    def load(self, world_id: str, slot: int) -> dict[str, Any]:
        path = self.path_for(world_id, slot)
        if not path.is_file():
            raise SaveError(f"save slot {slot} is empty")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise SaveError(f"save slot {slot} is unreadable: {exc}") from exc
        if not isinstance(data, dict):
            raise SaveError("save root must be an object")
        if data.get("world") != world_id:
            raise SaveError("save belongs to a different world")
        version = data.get("version", 0)
        if not isinstance(version, int) or isinstance(version, bool) or version > SAVE_VERSION or version < 0:
            raise SaveError(f"unsupported save version: {version!r}")
        while version < SAVE_VERSION:
            data = self._migrate(version, data)
            version = data["version"]
        return data

    @staticmethod
    def _migrate(version: int, data: dict[str, Any]) -> dict[str, Any]:
        """Apply one explicit migration at a time; never silently discard fields."""
        migrated = dict(data)
        if version == 0:
            migrated.setdefault("playtime", 0.0)
            migrated.setdefault("flags", {})
            migrated.setdefault("items", {})
            migrated.setdefault("party", {})
            migrated.setdefault("quests", {})
            migrated.setdefault("visited_maps", [])
            migrated["version"] = 1
            return migrated
        raise SaveError(f"no migration exists from save version {version}")


def format_playtime(seconds: float) -> str:
    try:
        seconds = max(0, int(float(seconds)))
    except (TypeError, ValueError, OverflowError):
        seconds = 0
    hours, remainder = divmod(seconds, 3600)
    minutes = remainder // 60
    return f"{hours}H {minutes:02d}M" if hours else f"{minutes}M"
