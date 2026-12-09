"""World-authored dialogue flow, independent of the presentation layer.

The runtime owns branching and state changes; a pygame scene can render the
current line and choices without knowing how the world stores its dialogue.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass
from typing import Any

from .conditions import evaluate
from .manifest import ID_PATTERN
from .schema import WorldError

_TOKEN = re.compile(r"\{(player|party|flag:[^{}]+|item:[^{}]+)\}")
_INLINE_IF = re.compile(
    r"\{if\s+flag:([^{}]+)\}(.*?)"
    r"(?:\{else\}(.*?))?\{end\}",
    re.DOTALL,
)


class DialogueError(ValueError):
    """A dialogue file is malformed or references a missing label."""


@dataclass(frozen=True)
class DialogueChoice:
    text: str
    goto: str = ""
    set_flags: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class DialogueLine:
    speaker: str
    text: str
    portrait: str = ""
    choices: tuple[DialogueChoice, ...] = ()
    sfx: str = ""
    music: str = ""
    shake: float = 0.0
    flash: str = ""
    wait: float = 0.0
    label: str = ""


class DialogueSession:
    """A single conversation with deterministic branching and token expansion.

    State is a mutable mapping with optional flags, items, moods, and quests
    dictionaries. Flag changes are applied when their line or selected choice
    is entered, not while merely inspecting the current line.
    """

    def __init__(
        self,
        data: Mapping[str, Any],
        state: MutableMapping[str, Any] | None = None,
        *,
        player_name: str = "Traveler",
        party_names: tuple[str, ...] | list[str] = (),
    ) -> None:
        raw_lines = data.get("lines")
        if not isinstance(raw_lines, list):
            raise DialogueError("dialogue requires a lines list")
        if not all(isinstance(line, Mapping) for line in raw_lines):
            raise DialogueError("every dialogue line must be an object")

        self.state = state if state is not None else {}
        for key in ("flags", "items", "moods", "quests"):
            if not isinstance(self.state.get(key), MutableMapping):
                self.state[key] = {}
        self.player_name = str(player_name)
        self.party_names = tuple(str(name) for name in party_names)
        self._lines = list(raw_lines)
        self._labels: dict[str, int] = {}
        for index, line in enumerate(self._lines):
            if not isinstance(line.get("speaker", "narrator"), str):
                raise DialogueError(f"dialogue line {index} speaker must be a string")
            if not isinstance(line.get("text", ""), str):
                raise DialogueError(f"dialogue line {index} text must be a string")
            for field_name in ("portrait", "sfx", "music", "flash"):
                if field_name in line and not isinstance(line[field_name], str):
                    raise DialogueError(f"dialogue line {index} {field_name} must be a string")
            for field_name in ("shake", "wait"):
                value = line.get(field_name, 0)
                if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0:
                    raise DialogueError(f"dialogue line {index} {field_name} must be non-negative")
            if "set" in line and not isinstance(line["set"], Mapping):
                raise DialogueError(f"dialogue line {index} set must be an object")
            label = line.get("label", "")
            if label:
                if not isinstance(label, str) or not ID_PATTERN.fullmatch(label) or label in self._labels:
                    raise DialogueError(f"invalid or duplicate dialogue label: {label!r}")
                self._labels[label] = index

        for index, line in enumerate(self._lines):
            targets = []
            if line.get("goto"):
                targets.append(line["goto"])
            raw_choices = line.get("choices", [])
            if not isinstance(raw_choices, list):
                raise DialogueError("dialogue choices must be a list")
            for choice in raw_choices:
                if not isinstance(choice, Mapping):
                    raise DialogueError("every dialogue choice must be an object")
                if not isinstance(choice.get("text", ""), str):
                    raise DialogueError(f"dialogue line {index} choice text must be a string")
                if "set" in choice and not isinstance(choice["set"], Mapping):
                    raise DialogueError(f"dialogue line {index} choice set must be an object")
                if choice.get("goto"):
                    targets.append(choice["goto"])
            for target in targets:
                if not isinstance(target, str) or target not in self._labels:
                    raise DialogueError(f"dialogue goto target not found: {target!r}")

        self._index = 0
        self._current: DialogueLine | None = None
        self._seek()

    @property
    def current(self) -> DialogueLine | None:
        """The visible line, or None when the conversation has ended."""
        return self._current

    @property
    def finished(self) -> bool:
        return self._current is None

    def advance(self, choice_index: int | None = None) -> DialogueLine | None:
        """Advance one line, or select a visible choice by its zero-based index."""
        line = self._current
        if line is None:
            return None

        raw = self._lines[self._index]
        if line.choices:
            if choice_index is None:
                return line
            if not 0 <= choice_index < len(line.choices):
                raise IndexError("dialogue choice index is out of range")
            selected = line.choices[choice_index]
            self._apply_flags(selected.set_flags)
            self._index = self._labels[selected.goto] if selected.goto else self._index + 1
        else:
            if choice_index is not None:
                raise IndexError("the current dialogue line has no choices")
            target = raw.get("goto", "")
            self._index = self._labels[target] if target else self._index + 1

        self._current = None
        self._seek()
        return self._current

    def _seek(self) -> None:
        while self._index < len(self._lines):
            raw = self._lines[self._index]
            if not evaluate(
                raw.get("if"),
                flags=self.state["flags"],
                items=self.state["items"],
                moods=self.state["moods"],
                quests=self.state["quests"],
            ):
                self._index += 1
                continue

            self._apply_flags(raw.get("set"))
            choices = self._visible_choices(raw.get("choices", []))
            self._current = DialogueLine(
                speaker=str(raw.get("speaker", "narrator")),
                text=self._expand(str(raw.get("text", ""))),
                portrait=str(raw.get("portrait", "")),
                choices=choices,
                sfx=str(raw.get("sfx", "")),
                music=str(raw.get("music", "")),
                shake=float(raw.get("shake", 0.0)),
                flash=str(raw.get("flash", "")),
                wait=max(0.0, float(raw.get("wait", 0.0))),
                label=str(raw.get("label", "")),
            )
            return
        self._current = None

    def _visible_choices(self, raw_choices: Any) -> tuple[DialogueChoice, ...]:
        if not isinstance(raw_choices, list):
            raise DialogueError("dialogue choices must be a list")
        visible = []
        for choice in raw_choices:
            if not isinstance(choice, Mapping):
                raise DialogueError("every dialogue choice must be an object")
            if not evaluate(
                choice.get("if"),
                flags=self.state["flags"],
                items=self.state["items"],
                moods=self.state["moods"],
                quests=self.state["quests"],
            ):
                continue
            visible.append(DialogueChoice(
                text=self._expand(str(choice.get("text", ""))),
                goto=str(choice.get("goto", "")),
                set_flags=choice.get("set", {}),
            ))
        return tuple(visible)

    def _apply_flags(self, changes: Any) -> None:
        if changes is None:
            return
        if not isinstance(changes, Mapping):
            raise DialogueError("dialogue set must be an object")
        self.state["flags"].update(changes)

    def _expand(self, text: str) -> str:
        def conditional(match: re.Match[str]) -> str:
            key = match.group(1).strip()
            value = self.state["flags"].get(key, False)
            return match.group(2) if value else (match.group(3) or "")

        text = _INLINE_IF.sub(conditional, text)

        def token(match: re.Match[str]) -> str:
            name = match.group(1)
            if name == "player":
                return self.player_name
            if name == "party":
                return ", ".join(self.party_names)
            group, key = name.split(":", 1)
            source = self.state["flags"] if group == "flag" else self.state["items"]
            value = source.get(key, "")
            return str(value) if value is not None else ""

        return _TOKEN.sub(token, text)



def load_dialogue(world_path: Path, dialogue_id: str) -> dict[str, Any]:
    """Load and structurally validate one dialogue file from a world package."""
    if not isinstance(dialogue_id, str) or not ID_PATTERN.fullmatch(dialogue_id):
        raise WorldError(f"invalid dialogue id: {dialogue_id!r}")
    path = world_path / "dialogue" / f"{dialogue_id}.json"
    if not path.is_file():
        raise WorldError(f"dialogue '{dialogue_id}' not found")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise WorldError(f"dialogue/{path.name}: invalid JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise WorldError(f"dialogue/{path.name}: top level must be an object")
    if raw.get("id") != dialogue_id:
        raise WorldError(
            f"dialogue/{path.name}: id is {raw.get('id')!r}, expected {dialogue_id!r}"
        )
    try:
        DialogueSession(raw)
    except (DialogueError, TypeError, ValueError) as exc:
        raise WorldError(f"dialogue/{path.name}: {exc}") from exc
    return raw
