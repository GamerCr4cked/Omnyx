from __future__ import annotations

import unittest

from game.sdk.conditions import evaluate


class ConditionTests(unittest.TestCase):
    def test_empty_and_literal_flag_conditions(self) -> None:
        self.assertTrue(evaluate({}))
        self.assertTrue(evaluate({"flags": {"exiled": True}}, flags={"exiled": True}))
        self.assertFalse(evaluate({"flags": {"exiled": True}}, flags={}))

    def test_numeric_comparison_strings(self) -> None:
        self.assertTrue(evaluate({"flags": {"arc": ">1"}}, flags={"arc": 2}))
        self.assertTrue(evaluate({"items": {"rope": ">=1"}}, items={"rope": 1}))
        self.assertFalse(evaluate({"flags": {"arc": "<2"}}, flags={"arc": 2}))

    def test_operator_objects(self) -> None:
        self.assertTrue(evaluate({"flags": {"arc": {"gte": 2}}}, flags={"arc": 2}))
        self.assertTrue(evaluate({"items": {"rope": {"exists": True}}}, items={"rope": 0}))
        self.assertFalse(evaluate({"items": {"rope": {"exists": True}}}, items={}))

    def test_nested_mood_and_quest_lookup(self) -> None:
        self.assertTrue(evaluate(
            {"moods": {"bram.trust": ">=3"}, "quests": {"well": "done"}},
            moods={"bram": {"trust": 4}}, quests={"well": "done"},
        ))

    def test_all_any_and_not_groups(self) -> None:
        state = {"flags": {"arc": 2, "exiled": True}}
        self.assertTrue(evaluate(
            {"all": [{"flags": {"arc": ">1"}}, {"not": {"flags": {"missing": True}}}]},
            **state,
        ))
        self.assertTrue(evaluate(
            {"any": [{"flags": {"arc": "<1"}}, {"flags": {"exiled": True}}]},
            **state,
        ))
        self.assertFalse(evaluate({"not": {"flags": {"exiled": True}}}, **state))

    def test_unknown_or_malformed_conditions_fail_closed(self) -> None:
        self.assertFalse(evaluate({"unknown": {"x": True}}))
        self.assertFalse(evaluate({"all": "not-a-list"}))
        self.assertFalse(evaluate({"flags": {"arc": ">=1"}}, flags={"arc": "chapter-one"}))
        self.assertFalse(evaluate({"flags": {"arc": {"approx": 2}}}, flags={"arc": 2}))


if __name__ == "__main__":
    unittest.main()
