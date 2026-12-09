"""Data-driven condition evaluation shared by dialogue, quests and map content.

Conditions are intentionally declarative and fail closed: malformed or unknown
operators never unlock content accidentally.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

_MISSING = object()
_COMPARISON = re.compile(r"^(>=|<=|!=|>|<|=)\\s*(-?\\d+(?:\\.\\d+)?)$")


def evaluate(
    condition: Any,
    *,
    flags: Mapping[str, Any] | None = None,
    items: Mapping[str, Any] | None = None,
    moods: Mapping[str, Any] | None = None,
    quests: Mapping[str, Any] | None = None,
) -> bool:
    """Evaluate a condition against a snapshot of world state.

    Supported groups:
      {"flags": {"exiled": true, "arc": ">1"}}
      {"items": {"rope": ">=1"}}
      {"moods": {"bram.trust": ">=3"}}
      {"quests": {"side_well_witch": "done"}}
      {"all": [condition, ...]}, {"any": [...]}, {"not": condition}

    A value may be a literal (equality), a numeric comparison string, or an
    operator object: {"gte": 3}, {"in": ["a", "b"]}, {"exists": true}.
    """
    if condition is None or condition == {}:
        return True
    if isinstance(condition, bool):
        return condition
    if not isinstance(condition, Mapping):
        return False

    state = {
        "flags": flags or {},
        "items": items or {},
        "moods": moods or {},
        "quests": quests or {},
    }

    for group, values in condition.items():
        if group == "all":
            if not isinstance(values, list) or not all(
                evaluate(part, flags=state["flags"], items=state["items"],
                         moods=state["moods"], quests=state["quests"])
                for part in values
            ):
                return False
        elif group == "any":
            if not isinstance(values, list) or not any(
                evaluate(part, flags=state["flags"], items=state["items"],
                         moods=state["moods"], quests=state["quests"])
                for part in values
            ):
                return False
        elif group == "not":
            if evaluate(values, flags=state["flags"], items=state["items"],
                        moods=state["moods"], quests=state["quests"]):
                return False
        elif group in state:
            if not isinstance(values, Mapping):
                return False
            for key, expected in values.items():
                actual = _lookup(state[group], str(key))
                if not _matches(actual, expected):
                    return False
        else:
            return False
    return True


def _lookup(source: Mapping[str, Any], key: str) -> Any:
    if key in source:
        return source[key]
    if "." in key:
        current: Any = source
        for part in key.split("."):
            if not isinstance(current, Mapping) or part not in current:
                return _MISSING
            current = current[part]
        return current
    return _MISSING


def _matches(actual: Any, expected: Any) -> bool:
    if isinstance(expected, Mapping):
        if len(expected) != 1:
            return False
        operator, operand = next(iter(expected.items()))
        if operator == "exists":
            return (actual is not _MISSING) is bool(operand)
        if actual is _MISSING:
            return False
        if operator == "in":
            return isinstance(operand, (list, tuple, set)) and actual in operand
        if operator == "not_in":
            return isinstance(operand, (list, tuple, set)) and actual not in operand
        operations = {
            "eq": lambda a, b: a == b,
            "ne": lambda a, b: a != b,
            "gt": lambda a, b: a > b,
            "gte": lambda a, b: a >= b,
            "lt": lambda a, b: a < b,
            "lte": lambda a, b: a <= b,
        }
        operation = operations.get(str(operator))
        if operation is None:
            return False
        try:
            return bool(operation(actual, operand))
        except (TypeError, ValueError):
            return False

    if actual is _MISSING:
        return False
    if isinstance(expected, str):
        match = _COMPARISON.match(expected)
        if match:
            try:
                left, right = float(actual), float(match.group(2))
            except (TypeError, ValueError):
                return False
            operator = match.group(1)
            return {
                ">": left > right,
                ">=": left >= right,
                "<": left < right,
                "<=": left <= right,
                "=": left == right,
                "!=": left != right,
            }[operator]
    return actual == expected
