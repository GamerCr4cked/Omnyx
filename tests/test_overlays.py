from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from game.sdk.loader import World
from game.sdk.overlays import apply_overlays, load_overlays
from game.sdk.schema import WorldError
from game.core.paths import WORLDS_DIR


class OverlayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.world = World.open(WORLDS_DIR / "_template")
        cls.base = cls.world._load_base_map("village")

    def test_conditionally_mutates_copy_not_cached_source(self) -> None:
        overlays = [{
            "id": "repair_path",
            "when": {"flags": {"bridge_repaired": True}},
            "collision": [{"x": 5, "y": 5, "value": 0}],
            "decor": [{"x": 5, "y": 5, "tile": "flower"}],
        }]
        original = self.base.collision[5 * self.base.width + 5]
        unchanged = apply_overlays(self.base, overlays, {})
        changed = apply_overlays(self.base, overlays, {"flags": {"bridge_repaired": True}})
        index = 5 * self.base.width + 5
        self.assertEqual(unchanged.collision[index], original)
        self.assertEqual(changed.collision[index], 0)
        self.assertEqual(changed.decor[index], changed.palette.index("flower"))
        self.assertEqual(self.base.collision[index], original)

    def test_overlay_adds_and_removes_objects_in_order(self) -> None:
        existing = self.base.objects[0]
        changed = apply_overlays(self.base, [{
            "id": "swap_object",
            "objects_remove": [existing.id],
            "objects_add": [{"type": "sign", "id": "new_sign", "x": 2, "y": 2, "text": "Hello"}],
        }], {})
        self.assertNotIn(existing.id, {obj.id for obj in changed.objects})
        self.assertIn("new_sign", {obj.id for obj in changed.objects})

    def test_loader_reads_targeted_overlay_files(self) -> None:
        overlays = load_overlays(self.world.path, "village")
        self.assertTrue(all(isinstance(item, dict) for item in overlays))

    def test_out_of_bounds_overlay_fails(self) -> None:
        with self.assertRaises(WorldError):
            apply_overlays(self.base, [{
                "id": "bad", "collision": [{"x": self.base.width, "y": 0, "value": 1}],
            }], {})


if __name__ == "__main__":
    unittest.main()
