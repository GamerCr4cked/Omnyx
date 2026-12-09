from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from game.core.paths import WORLDS_DIR
from game.sdk.validation import validate_world, _validate_quest_dependencies
from game.sdk.schema import WorldError


class WorldValidationTests(unittest.TestCase):
    def test_template_world_exercises_sdk_and_validates(self) -> None:
        report = validate_world(WORLDS_DIR / "_template")
        self.assertTrue(report.ok, "\n".join(report.errors))
        self.assertGreaterEqual(report.dialogue_count, 1)
        self.assertGreaterEqual(report.quest_count, 2)
        self.assertGreaterEqual(report.banter_count, 1)
        self.assertGreaterEqual(report.item_count, 1)
        self.assertGreaterEqual(report.overlay_count, 2)

    def test_main_quest_cannot_require_a_side_story(self) -> None:
        quests = [
            {"id": "side_story", "type": "side", "steps": [{"id": "one"}]},
            {"id": "main_story", "type": "main",
             "requires": {"quests": {"side_story": "done"}},
             "steps": [{"id": "one"}]},
        ]
        with self.assertRaisesRegex(WorldError, "cannot require side stories"):
            _validate_quest_dependencies(quests)

    def test_invalid_manifest_returns_report_not_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "world.json").write_text("{}", encoding="utf-8")
            report = validate_world(root)
            self.assertFalse(report.ok)
            self.assertTrue(report.errors)


if __name__ == "__main__":
    unittest.main()
