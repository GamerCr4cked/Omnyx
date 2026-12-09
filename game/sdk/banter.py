"""Condition-aware companion banter selection for walking scenes."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .conditions import evaluate
from .manifest import ID_PATTERN
from .schema import WorldError


class BanterPool:
    """Selects eligible ambient lines without repeating them too frequently."""

    def __init__(self, entries: list[Mapping[str, Any]]) -> None:
        self.entries: list[dict[str, Any]] = []
        seen: set[str] = set()
        for entry in entries:
            if not isinstance(entry, Mapping):
                raise WorldError("banter entries must be objects")
            entry_id = entry.get("id")
            if not isinstance(entry_id, str) or not ID_PATTERN.fullmatch(entry_id):
                raise WorldError("banter entry requires a valid id")
            if entry_id in seen:
                raise WorldError(f"duplicate banter id '{entry_id}'")
            seen.add(entry_id)
            if not isinstance(entry.get("text"), str) or not entry["text"].strip():
                raise WorldError(f"banter '{entry_id}' requires non-empty text")
            cooldown = entry.get("cooldown", 0)
            weight = entry.get("weight", 1)
            if not isinstance(cooldown, int) or cooldown < 0:
                raise WorldError(f"banter '{entry_id}' cooldown must be >= 0")
            if not isinstance(weight, (int, float)) or isinstance(weight, bool) or weight <= 0:
                raise WorldError(f"banter '{entry_id}' weight must be positive")
            participants = entry.get("participants", [])
            if not isinstance(participants, list) or not all(
                isinstance(item, str) and item for item in participants
            ):
                raise WorldError(f"banter '{entry_id}' participants must be a list of ids")
            self.entries.append(dict(entry))
        self._last_used: dict[str, int] = {}

    def eligible(
        self,
        state: Mapping[str, Any],
        *,
        tick: int,
        participants: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        flags, items = state.get("flags", {}), state.get("items", {})
        moods, quests = state.get("moods", {}), state.get("quests", {})
        result = []
        for entry in self.entries:
            entry_id = entry["id"]
            if tick - self._last_used.get(entry_id, -10**9) < entry.get("cooldown", 0):
                continue
            required = set(entry.get("participants", []))
            if required and not required.issubset(participants or set()):
                continue
            if evaluate(
                entry.get("if"),
                flags=flags if isinstance(flags, Mapping) else {},
                items=items if isinstance(items, Mapping) else {},
                moods=moods if isinstance(moods, Mapping) else {},
                quests=quests if isinstance(quests, Mapping) else {},
            ):
                result.append(entry)
        return result

    def choose(
        self,
        state: Mapping[str, Any],
        *,
        tick: int,
        participants: set[str] | None = None,
    ) -> dict[str, Any] | None:
        candidates = self.eligible(state, tick=tick, participants=participants)
        if not candidates:
            return None
        total = sum(float(entry.get("weight", 1)) for entry in candidates)
        cursor = (tick % 1000) / 1000 * total
        chosen = candidates[-1]
        for entry in candidates:
            cursor -= float(entry.get("weight", 1))
            if cursor < 0:
                chosen = entry
                break
        self._last_used[chosen["id"]] = tick
        return dict(chosen)


def load_banter(world_path: Path) -> list[dict[str, Any]]:
    """Load standalone banter files and one-line dialogue entries marked banter."""
    entries: list[dict[str, Any]] = []
    folder = world_path / "banter"
    if folder.is_dir():
        for path in sorted(folder.glob("*.json")):
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise WorldError(f"banter/{path.name}: invalid JSON: {exc}") from exc
            if not isinstance(raw, dict):
                raise WorldError(f"banter/{path.name}: top level must be an object")
            entry_id = path.stem
            if raw.get("id") != entry_id:
                raise WorldError(f"banter/{path.name}: id must match filename '{entry_id}'")
            entries.append(raw)

    dialogue_dir = world_path / "dialogue"
    if dialogue_dir.is_dir():
        for path in sorted(dialogue_dir.glob("*.json")):
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise WorldError(f"dialogue/{path.name}: invalid JSON: {exc}") from exc
            if not isinstance(raw, dict) or not raw.get("banter", False):
                continue
            lines = raw.get("lines")
            if not isinstance(lines, list) or len(lines) != 1 or not isinstance(lines[0], dict):
                raise WorldError(f"dialogue/{path.name}: banter requires exactly one dialogue line")
            line = lines[0]
            entry = {
                "id": raw.get("id", path.stem),
                "text": line.get("text", ""),
                "speaker": line.get("speaker", "narrator"),
                "portrait": line.get("portrait", ""),
                "if": line.get("if", raw.get("if")),
                "cooldown": raw.get("cooldown", 0),
                "weight": raw.get("weight", 1),
                "participants": raw.get("participants", []),
            }
            if line.get("choices"):
                raise WorldError(f"dialogue/{path.name}: banter cannot contain choices")
            entries.append(entry)
    BanterPool(entries)
    return entries
