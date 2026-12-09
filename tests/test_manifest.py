from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from game.sdk.manifest import load_manifest
from game.sdk.schema import WorldError


class ManifestTests(unittest.TestCase):
    def make_world(self, raw: dict) -> Path:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "maps").mkdir()
        (root / "maps" / "start.json").write_text("{}", encoding="utf-8")
        (root / "world.json").write_text(json.dumps(raw), encoding="utf-8")
        return root

    def base(self) -> dict:
        return {"id": "sample", "title": "Sample World", "runtime": "grid2d",
                "start_map": "start", "characters": ["guide"],
                "party_start": ["guide"], "spells_start": ["spark"]}

    def test_manifest_parses_and_preserves_declared_lists(self) -> None:
        manifest = load_manifest(self.make_world(self.base()))
        self.assertEqual(manifest.characters, ("guide",))
        self.assertEqual(manifest.party_start, ("guide",))
        self.assertEqual(manifest.spells_start, ("spark",))

    def test_invalid_ids_and_duplicate_lists_are_rejected(self) -> None:
        raw = self.base()
        raw["characters"] = ["Guide"]
        with self.assertRaises(WorldError):
            load_manifest(self.make_world(raw))
        raw = self.base()
        raw["spells_start"] = ["spark", "spark"]
        with self.assertRaises(WorldError):
            load_manifest(self.make_world(raw))

    def test_party_start_must_be_declared(self) -> None:
        raw = self.base()
        raw["party_start"] = ["missing"]
        with self.assertRaisesRegex(WorldError, "undeclared"):
            load_manifest(self.make_world(raw))

    def test_start_coordinates_and_asset_paths_are_safe(self) -> None:
        raw = self.base()
        raw["start_x"] = -1
        with self.assertRaises(WorldError):
            load_manifest(self.make_world(raw))
        raw = self.base()
        raw["cover"] = "../outside.png"
        with self.assertRaises(WorldError):
            load_manifest(self.make_world(raw))

    def test_start_map_must_be_safe_id(self) -> None:
        raw = self.base()
        raw["start_map"] = "../start"
        with self.assertRaises(WorldError):
            load_manifest(self.make_world(raw))


if __name__ == "__main__":
    unittest.main()
