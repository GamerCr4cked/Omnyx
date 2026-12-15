from __future__ import annotations

import unittest

from game.core.paths import WORLDS_DIR
from game.sdk.loader import World
from game.sdk.schema import WorldError


class MapLoadingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.world = World.open(WORLDS_DIR / "_template")

    def test_manifest(self) -> None:
        manifest = self.world.manifest
        self.assertEqual(manifest.runtime, "grid2d")
        self.assertEqual(manifest.start_map, "cottage")
        self.assertEqual((manifest.start_x, manifest.start_y), (9, 8))

    def test_map_list(self) -> None:
        self.assertEqual(self.world.map_ids(), ["cottage", "cottage_dream", "village"])

    def test_layers_are_complete(self) -> None:
        for map_id in self.world.map_ids():
            data = self.world.load_map(map_id)
            size = data.width * data.height
            for name in ("ground", "decor", "collision"):
                self.assertEqual(len(data.layers[name]), size, f"{map_id}/{name}")

    def test_village_door_and_blocked_walls(self) -> None:
        data = self.world.load_map("village")
        door = next(obj for obj in data.objects if obj.id == "door_house_a")
        self.assertEqual((door.x, door.y), (14, 10))
        self.assertEqual(door.door_target, "cottage")
        self.assertEqual((door.get("to_x"), door.get("to_y")), (9, 8))
        self.assertEqual(data.collision[10 * data.width + 14], 0)
        self.assertEqual(data.collision[8 * data.width + 14], 1)

    def test_cottage_return_door(self) -> None:
        data = self.world.load_map("cottage")
        door = data.objects_of("door")[0]
        self.assertEqual(door.door_target, "")
        self.assertEqual(data.collision[10 * data.width + 9], 0)
        self.assertEqual(data.collision[10 * data.width + 8], 1)

    def test_missing_map(self) -> None:
        with self.assertRaises(WorldError):
            self.world.load_map("nope")
        with self.assertRaises(WorldError):
            self.world.load_map("../village")

    def test_unknown_runtime_refused(self) -> None:
        import json
        import tempfile
        from pathlib import Path

        from game.sdk.manifest import load_manifest

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "maps").mkdir()
            (root / "maps" / "start.json").write_text("{}", encoding="utf-8")
            (root / "world.json").write_text(
                json.dumps(
                    {
                        "id": "future",
                        "title": "Future",
                        "runtime": "grid3d",
                        "start_map": "start",
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(WorldError, "cannot play"):
                load_manifest(root)


if __name__ == "__main__":
    unittest.main()
