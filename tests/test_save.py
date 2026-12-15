from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from game.runtime.save import SaveError, SaveStore, SAVE_VERSION


class SaveStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = SaveStore(Path(self.temp.name))

    def tearDown(self):
        self.temp.cleanup()

    def test_atomic_round_trip_and_slot_metadata(self):
        state = {"map": "village", "x": 4, "y": 8, "playtime": 120, "flags": {"met": True}}
        path = self.store.save("demo", 2, state)
        self.assertTrue(path.is_file())
        loaded = self.store.load("demo", 2)
        self.assertEqual(loaded["map"], "village")
        self.assertEqual(loaded["flags"], {"met": True})
        self.assertEqual(loaded["version"], SAVE_VERSION)
        self.assertEqual(self.store.list_slots("demo")[1]["slot"], 2)

    def test_empty_slot_is_reported(self):
        with self.assertRaisesRegex(SaveError, "empty"):
            self.store.load("demo", 1)

    def test_wrong_world_and_bad_slot_are_rejected(self):
        self.store.save("demo", 1, {"map": "village"})
        wrong_world_path = self.store.path_for("other", 1)
        wrong_world_path.parent.mkdir(parents=True)
        wrong_world_path.write_text(json.dumps({"world": "demo", "version": SAVE_VERSION}))
        with self.assertRaisesRegex(SaveError, "different world"):
            self.store.load("other", 1)
        with self.assertRaises(SaveError):
            self.store.path_for("../escape", 1)
        with self.assertRaises(SaveError):
            self.store.path_for("demo", 4)

    def test_autosave_is_separate_from_three_manual_slots(self):
        self.store.save("demo", 0, {"map": "cottage", "playtime": 30})
        self.store.save("demo", 1, {"map": "village"})
        self.assertEqual(self.store.load("demo", 0)["map"], "cottage")
        self.assertEqual(self.store.load("demo", 1)["map"], "village")
        self.assertIsNone(self.store.list_slots("demo")[1])
        self.assertEqual(self.store.path_for("demo", 0).name, "autosave.json")

    def test_corrupt_save_is_reported_without_crashing_slot_listing(self):
        path = self.store.path_for("demo", 3)
        path.parent.mkdir(parents=True)
        path.write_text("{broken")
        self.assertTrue(self.store.list_slots("demo")[2]["corrupt"])
        with self.assertRaisesRegex(SaveError, "unreadable"):
            self.store.load("demo", 3)

    def test_v0_migrates_without_losing_existing_fields(self):
        path = self.store.path_for("demo", 1)
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"world": "demo", "version": 0, "map": "cottage", "custom": 9}))
        loaded = self.store.load("demo", 1)
        self.assertEqual(loaded["version"], 1)
        self.assertEqual(loaded["map"], "cottage")
        self.assertEqual(loaded["custom"], 9)


if __name__ == "__main__":
    unittest.main()
