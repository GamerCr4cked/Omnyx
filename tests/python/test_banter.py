from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from game.sdk.banter import BanterPool, load_banter
from game.sdk.schema import WorldError


class BanterTests(unittest.TestCase):
    def test_conditions_participants_and_cooldown(self) -> None:
        pool = BanterPool([
            {"id": "quiet", "text": "The road is quiet.", "cooldown": 5,
             "participants": ["scout"], "if": {"flags": {"met_guide": True}}},
            {"id": "always", "text": "Keep moving."},
        ])
        state = {"flags": {"met_guide": True}}
        first = pool.choose(state, tick=10, participants={"scout"})
        self.assertIsNotNone(first)
        self.assertIn(first["id"], {"quiet", "always"})
        quiet_pool = BanterPool([pool.entries[0]])
        self.assertIsNone(quiet_pool.choose(state, tick=10, participants=set()))
        self.assertEqual(quiet_pool.choose(state, tick=10, participants={"scout"})["id"], "quiet")
        self.assertIsNone(quiet_pool.choose(state, tick=12, participants={"scout"}))
        self.assertEqual(quiet_pool.choose(state, tick=15, participants={"scout"})["id"], "quiet")

    def test_missing_condition_does_not_play(self) -> None:
        pool = BanterPool([{"id": "gated", "text": "Only later.", "if": {"flags": {"later": True}}}])
        self.assertIsNone(pool.choose({}, tick=0))

    def test_loader_reads_banter_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "banter"
            folder.mkdir()
            (folder / "road.json").write_text(
                json.dumps({"id": "road", "text": "Long road."}), encoding="utf-8"
            )
            self.assertEqual(load_banter(root)[0]["id"], "road")

    def test_invalid_entry_is_rejected(self) -> None:
        with self.assertRaises(WorldError):
            BanterPool([{"id": "bad", "text": ""}])


if __name__ == "__main__":
    unittest.main()
