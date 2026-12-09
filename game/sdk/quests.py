"""Data-driven quest and side-story progression for world packages."""

from __future__ import annotations

import json
from collections.abc import Mapping, MutableMapping
from pathlib import Path
from typing import Any

from .conditions import evaluate
from .manifest import ID_PATTERN
from .schema import WorldError


class QuestError(ValueError):
    """A quest definition is malformed or references invalid data."""


class QuestJournal:
    """Tracks quest availability, step progress, choices and rewards.

    The mutable state is save-friendly: statuses live in state['quests'],
    per-quest step/choice data in state['quest_progress'], and rewards update
    state['flags'] and state['xp'].
    """

    def __init__(
        self,
        definitions: list[Mapping[str, Any]],
        state: MutableMapping[str, Any] | None = None,
    ) -> None:
        self.state = state if state is not None else {}
        for key in ("flags", "items", "moods", "quests", "quest_progress"):
            if not isinstance(self.state.get(key), MutableMapping):
                self.state[key] = {}
        self.state.setdefault("xp", 0)
        if not isinstance(self.state["xp"], int):
            raise QuestError("world XP must be an integer")

        self.definitions: dict[str, Mapping[str, Any]] = {}
        for definition in definitions:
            if not isinstance(definition, Mapping):
                raise QuestError("every quest definition must be an object")
            quest_id = definition.get("id")
            if not isinstance(quest_id, str) or not ID_PATTERN.fullmatch(quest_id):
                raise QuestError("quest definition requires a valid lowercase id")
            if quest_id in self.definitions:
                raise QuestError(f"duplicate quest id: {quest_id}")
            steps = definition.get("steps", [])
            if not isinstance(steps, list) or not steps:
                raise QuestError(f"quest '{quest_id}' requires a non-empty steps list")
            step_ids: set[str] = set()
            for step in steps:
                if not isinstance(step, Mapping):
                    raise QuestError(f"quest '{quest_id}' steps must be objects")
                step_id = step.get("id")
                if not isinstance(step_id, str) or not ID_PATTERN.fullmatch(step_id):
                    raise QuestError(f"quest '{quest_id}' has a step without a valid id")
                if step_id in step_ids:
                    raise QuestError(f"quest '{quest_id}' has duplicate step id '{step_id}'")
                step_ids.add(step_id)
                choices = step.get("choices", [])
                if not isinstance(choices, list) or not all(
                    isinstance(choice, str) and choice for choice in choices
                ):
                    raise QuestError(f"quest '{quest_id}' step '{step_id}' choices must be strings")
                if len(choices) != len(set(choices)):
                    raise QuestError(f"quest '{quest_id}' step '{step_id}' has duplicate choices")
            unlocks = definition.get("unlocks", {})
            if not isinstance(unlocks, Mapping):
                raise QuestError(f"quest '{quest_id}' unlocks must be an object")
            reward = definition.get("reward", {})
            if not isinstance(reward, Mapping):
                raise QuestError(f"quest '{quest_id}' reward must be an object")
            reward_xp = reward.get("xp", 0)
            reward_flags = reward.get("flags", {})
            if not isinstance(reward_xp, int) or isinstance(reward_xp, bool) or reward_xp < 0:
                raise QuestError(f"quest '{quest_id}' reward XP must be a non-negative integer")
            if not isinstance(reward_flags, Mapping):
                raise QuestError(f"quest '{quest_id}' reward flags must be an object")
            self.definitions[quest_id] = definition

    def available(self, quest_id: str) -> bool:
        definition = self.definitions.get(quest_id)
        if definition is None or quest_id in self.state["quests"]:
            return False
        unlocks = definition.get("unlocks", {})
        if not isinstance(unlocks, Mapping):
            return False
        arc = self._arc_value()
        after = unlocks.get("after_arc")
        before = unlocks.get("before_arc")
        try:
            if after is not None and arc <= float(after):
                return False
            if before is not None and arc >= float(before):
                return False
        except (TypeError, ValueError):
            return False
        return evaluate(
            definition.get("requires"),
            flags=self.state["flags"],
            items=self.state["items"],
            moods=self.state["moods"],
            quests=self.state["quests"],
        )

    def available_quests(self) -> list[str]:
        return [
            quest_id for quest_id in self.definitions
            if self.available(quest_id)
        ]

    def start(self, quest_id: str) -> bool:
        if not self.available(quest_id):
            return False
        self.state["quests"][quest_id] = "active"
        self.state["quest_progress"][quest_id] = {"step": 0, "choices": []}
        return True

    def status(self, quest_id: str) -> str:
        return str(self.state["quests"].get(quest_id, "locked"))

    def current_step(self, quest_id: str) -> Mapping[str, Any] | None:
        if self.status(quest_id) != "active":
            return None
        definition = self.definitions.get(quest_id)
        progress = self.state["quest_progress"].get(quest_id)
        if definition is None or not isinstance(progress, Mapping):
            return None
        index = int(progress.get("step", 0))
        steps = definition["steps"]
        if not 0 <= index < len(steps):
            return None
        step = steps[index]
        if not evaluate(
            step.get("condition"),
            flags=self.state["flags"],
            items=self.state["items"],
            moods=self.state["moods"],
            quests=self.state["quests"],
        ):
            return None
        return step

    def complete_step(self, quest_id: str, choice: str | None = None) -> bool:
        step = self.current_step(quest_id)
        if step is None:
            return False
        choices = step.get("choices", [])
        if not isinstance(choices, list):
            raise QuestError(f"quest '{quest_id}' step choices must be a list")
        if choices:
            if choice is None or choice not in choices:
                return False
        elif choice is not None:
            return False

        progress = self.state["quest_progress"][quest_id]
        if not isinstance(progress, MutableMapping):
            raise QuestError(f"quest '{quest_id}' progress must be an object")
        next_step = int(progress.get("step", 0)) + 1
        definition = self.definitions[quest_id]
        completing = next_step >= len(definition["steps"])

        # Validate the complete reward before changing progress, so a malformed
        # reward cannot leave a quest half-completed.
        reward: Mapping[str, Any] = {}
        reward_flags: Mapping[str, Any] = {}
        reward_xp = 0
        if completing:
            raw_reward = definition.get("reward", {})
            if not isinstance(raw_reward, Mapping):
                raise QuestError(f"quest '{quest_id}' reward must be an object")
            reward = raw_reward
            raw_flags = reward.get("flags", {})
            if not isinstance(raw_flags, Mapping):
                raise QuestError(f"quest '{quest_id}' reward flags must be an object")
            reward_flags = raw_flags
            reward_xp = reward.get("xp", 0)
            if not isinstance(reward_xp, int) or reward_xp < 0:
                raise QuestError(f"quest '{quest_id}' reward XP must be a non-negative integer")

        if choice is not None:
            progress["choices"].append(choice)
        progress["step"] = next_step
        if completing:
            self.state["quests"][quest_id] = "done"
            self.state["flags"].update(reward_flags)
            self.state["xp"] += reward_xp
        return True

    def _arc_value(self) -> float:
        try:
            return float(self.state["flags"].get("arc", 0))
        except (TypeError, ValueError):
            return 0.0



def load_quests(world_path: Path) -> list[dict[str, Any]]:
    """Load and validate all quest definitions in a world package."""
    folder = world_path / "quests"
    if not folder.is_dir():
        return []
    definitions: list[dict[str, Any]] = []
    for path in sorted(folder.glob("*.json")):
        quest_id = path.stem
        if not ID_PATTERN.fullmatch(quest_id):
            raise WorldError(f"invalid quest id from filename: {path.name}")
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise WorldError(f"quests/{path.name}: invalid JSON: {exc}") from exc
        if not isinstance(raw, dict):
            raise WorldError(f"quests/{path.name}: top level must be an object")
        if raw.get("id") != quest_id:
            raise WorldError(
                f"quests/{path.name}: id is {raw.get('id')!r}, expected {quest_id!r}"
            )
        definitions.append(raw)
    try:
        QuestJournal(definitions)
    except (QuestError, TypeError, ValueError) as exc:
        raise WorldError(f"invalid quest definitions: {exc}") from exc
    return definitions
