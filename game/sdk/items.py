"""World-authored item definitions."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .manifest import ID_PATTERN
from .schema import WorldError


@dataclass(frozen=True)
class ItemDef:
    id: str
    name: str
    stack_size: int
    kind: str
    consumable: bool
    description: str = ""
    raw: dict[str, Any] | None = None


def load_items(world_path: Path) -> dict[str, ItemDef]:
    folder = world_path / "items"
    if not folder.is_dir():
        return {}
    result: dict[str, ItemDef] = {}
    for path in sorted(folder.glob("*.json")):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise WorldError(f"items/{path.name}: invalid JSON: {exc}") from exc
        if not isinstance(raw, dict):
            raise WorldError(f"items/{path.name}: top level must be an object")
        item_id = raw.get("id")
        if not isinstance(item_id, str) or not ID_PATTERN.fullmatch(item_id):
            raise WorldError(f"items/{path.name}: invalid item id")
        if path.stem != item_id:
            raise WorldError(f"items/{path.name}: id must match filename")
        name = raw.get("name")
        if not isinstance(name, str) or not name.strip():
            raise WorldError(f"items/{path.name}: name is required")
        stack = raw.get("stack_size", 1)
        if not isinstance(stack, int) or isinstance(stack, bool) or not 1 <= stack <= 999:
            raise WorldError(f"items/{path.name}: stack_size must be 1..999")
        kind = raw.get("kind", "misc")
        if not isinstance(kind, str) or not kind.strip():
            raise WorldError(f"items/{path.name}: kind must be a non-empty string")
        consumable = raw.get("consumable", False)
        if not isinstance(consumable, bool):
            raise WorldError(f"items/{path.name}: consumable must be a boolean")
        description = raw.get("description", "")
        if not isinstance(description, str):
            raise WorldError(f"items/{path.name}: description must be a string")
        result[item_id] = ItemDef(item_id, name.strip(), stack, kind, consumable, description, raw)
    return result
