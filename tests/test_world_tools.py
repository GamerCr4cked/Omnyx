from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from game.core.paths import WORLDS_DIR
from game.sdk.loader import World


ROOT = Path(__file__).resolve().parents[1]


class WorldToolTests(unittest.TestCase):
    def test_new_world_scaffold_is_validatable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            created = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "new_world.py"),
                 "A Different World", "--output", tmp],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(created.returncode, 0, created.stderr)
            target = Path(tmp) / "a-different-world"
            checked = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "validate.py"), str(target)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
            self.assertIn("VALID", checked.stdout)

    def test_new_world_refuses_to_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "sample"
            target.mkdir()
            result = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "new_world.py"),
                 "Sample", "--id", "sample", "--output", tmp],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("Refusing to overwrite", result.stderr)

    def test_world_facade_loads_all_sdk_content(self) -> None:
        world = World.open(WORLDS_DIR / "_template")
        self.assertIn("fen", world.load_characters())
        self.assertIn("wolf", world.load_enemies())
        self.assertIn("emberlight", world.load_spells())
        self.assertIn("rope", world.load_items())
        self.assertEqual(world.load_dialogue("greeting")["id"], "greeting")
        self.assertEqual(len(world.load_quests()), 2)
        self.assertEqual(len(world.load_banter()), 1)

    def test_world_map_overlays_are_save_state_specific(self) -> None:
        world = World.open(WORLDS_DIR / "_template")
        base = world.load_map("village")
        repaired = world.load_map("village", {"flags": {"bridge_repaired": True}})
        self.assertNotIn("npc_guide_after", {obj.id for obj in base.objects})
        self.assertIn("npc_guide_after", {obj.id for obj in repaired.objects})
        self.assertNotIn("npc_guide_marker", {obj.id for obj in repaired.objects})


if __name__ == "__main__":
    unittest.main()
