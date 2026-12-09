from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from game.sdk.quests import QuestError, QuestJournal, load_quests
from game.sdk.schema import WorldError


class QuestJournalTests(unittest.TestCase):
    def setUp(self) -> None:
        self.state = {
            "flags": {"arc": 1, "exiled": True},
            "items": {"rope": 1},
            "moods": {"bram": {"trust": 4}},
        }
        self.definitions = [{
            "id": "side_well_witch",
            "title": "The Well Witch",
            "type": "side",
            "unlocks": {"after_arc": 1, "before_arc": 3},
            "requires": {"flags": {"exiled": True}, "items": {"rope": ">=1"}},
            "steps": [
                {"id": "rumor", "text": "Ask about the well."},
                {"id": "resolve", "text": "Choose what to do.",
                 "condition": {"moods": {"bram.trust": ">=3"}},
                 "choices": ["tell_marra", "keep_secret"]},
            ],
            "reward": {"xp": 40, "flags": {"well_resolved": True}},
        }]

    def test_unlock_requirements_and_arc_window(self) -> None:
        journal = QuestJournal(self.definitions, self.state)
        self.assertEqual(journal.available_quests(), [])
        self.state["flags"]["arc"] = 2
        self.assertEqual(journal.available_quests(), ["side_well_witch"])
        self.assertTrue(journal.start("side_well_witch"))
        self.assertFalse(journal.available("side_well_witch"))

    def test_step_progress_choice_and_reward(self) -> None:
        self.state["flags"]["arc"] = 2
        journal = QuestJournal(self.definitions, self.state)
        self.assertTrue(journal.start("side_well_witch"))
        self.assertEqual(journal.current_step("side_well_witch")["id"], "rumor")
        self.assertTrue(journal.complete_step("side_well_witch"))
        self.assertEqual(journal.current_step("side_well_witch")["id"], "resolve")
        self.assertFalse(journal.complete_step("side_well_witch"))
        self.assertTrue(journal.complete_step("side_well_witch", "keep_secret"))
        self.assertEqual(journal.status("side_well_witch"), "done")
        self.assertEqual(self.state["xp"], 40)
        self.assertTrue(self.state["flags"]["well_resolved"])
        self.assertEqual(
            self.state["quest_progress"]["side_well_witch"]["choices"],
            ["keep_secret"],
        )

    def test_step_condition_can_lock_progress(self) -> None:
        self.state["flags"]["arc"] = 2
        self.state["moods"]["bram"]["trust"] = 1
        journal = QuestJournal(self.definitions, self.state)
        journal.start("side_well_witch")
        journal.complete_step("side_well_witch")
        self.assertIsNone(journal.current_step("side_well_witch"))
        self.assertFalse(journal.complete_step("side_well_witch", "tell_marra"))

    def test_unknown_quest_and_bad_definitions(self) -> None:
        journal = QuestJournal(self.definitions, self.state)
        self.assertFalse(journal.start("missing"))
        with self.assertRaises(QuestError):
            QuestJournal([{"id": "empty", "steps": []}])

    def test_quest_status_can_feed_conditions(self) -> None:
        self.state["flags"]["arc"] = 2
        journal = QuestJournal(self.definitions, self.state)
        journal.start("side_well_witch")
        self.assertEqual(journal.status("side_well_witch"), "active")

    def test_invalid_reward_does_not_partially_complete_quest(self) -> None:
        self.state["flags"]["arc"] = 2
        definition = [{
            "id": "broken",
            "steps": [{"id": "finish"}],
            "reward": {"xp": -1, "flags": {"should_not_apply": True}},
        }]
        journal = QuestJournal(definition, self.state)
        self.assertTrue(journal.start("broken"))
        with self.assertRaises(QuestError):
            journal.complete_step("broken")
        self.assertEqual(journal.status("broken"), "active")
        self.assertEqual(self.state["quest_progress"]["broken"]["step"], 0)
        self.assertNotIn("should_not_apply", self.state["flags"])

    def test_quest_file_loader_reads_sorted_definitions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "quests"
            folder.mkdir()
            (folder / "zeta.json").write_text(
                json.dumps({"id": "zeta", "steps": [{"id": "one"}]}),
                encoding="utf-8",
            )
            (folder / "alpha.json").write_text(
                json.dumps({"id": "alpha", "steps": [{"id": "one"}]}),
                encoding="utf-8",
            )
            self.assertEqual(
                [quest["id"] for quest in load_quests(root)],
                ["alpha", "zeta"],
            )

    def test_quest_loader_rejects_mismatched_identity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "quests"
            folder.mkdir()
            (folder / "quest.json").write_text(
                json.dumps({"id": "other", "steps": [{"id": "one"}]}),
                encoding="utf-8",
            )
            with self.assertRaises(WorldError):
                load_quests(root)

    def test_invalid_step_and_reward_definitions_are_rejected_early(self) -> None:
        with self.assertRaisesRegex(QuestError, "step without a valid id"):
            QuestJournal([{"id": "bad_step", "steps": [{"text": "Missing id"}]}])
        with self.assertRaisesRegex(QuestError, "reward XP"):
            QuestJournal([{"id": "bad_reward", "steps": [{"id": "one"}],
                           "reward": {"xp": -1}}])
        with self.assertRaisesRegex(QuestError, "duplicate step id"):
            QuestJournal([{"id": "duplicate", "steps": [
                {"id": "same"}, {"id": "same"}]}])


if __name__ == "__main__":
    unittest.main()
