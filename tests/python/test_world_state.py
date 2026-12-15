from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from game.core.paths import WORLDS_DIR
from game.runtime.save import SaveStore
from game.runtime.world_scene import WorldScene
from game.sdk.loader import World
from tests.support import FakeApp, boot_pygame


class WorldStatePersistenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        boot_pygame()
        cls.world = World.open(WORLDS_DIR / "_template")

    def test_flags_inventory_quests_party_and_map_mutations_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            store = SaveStore(Path(folder))
            scene = WorldScene(FakeApp(), self.world, save_store=store, save_slot=2)
            scene.on_enter()

            scene.set_flag("guide_met", True)
            scene.set_flag("accepted_guidance", True)
            self.assertTrue(scene.start_quest("first_steps"))
            self.assertEqual(scene.quest_journal.current_step("first_steps")["id"], "find_path")
            self.assertTrue(scene.complete_quest_step("first_steps"))
            self.assertTrue(scene.complete_quest_step("first_steps", "forest"))
            self.assertEqual(scene.quest_journal.status("first_steps"), "done")

            self.assertTrue(scene.give_item("rope", 3))
            self.assertTrue(scene.remove_item("rope", 1))
            self.assertFalse(scene.give_item("missing_item", 1))
            scene.party.joined.add("fen")
            scene.party.moods["fen"]["trust"] = 8

            assert scene.game_map is not None
            changed_index = 1 * scene.game_map.width + 1
            original = scene.game_map.collision[changed_index]
            scene.game_map.collision[changed_index] = 1
            scene._save_game()

            saved = store.load("template", 2)
            resumed = WorldScene(
                FakeApp(), self.world, save_data=saved,
                save_store=store, save_slot=2,
            )
            resumed.on_enter()

            self.assertTrue(resumed.get_flag("first_steps_complete"))
            self.assertEqual(resumed.quest_journal.status("first_steps"), "done")
            self.assertEqual(resumed.quest_journal.state["items"]["rope"], 2)
            self.assertIn("fen", resumed.party.joined)
            self.assertEqual(resumed.party.moods["fen"]["trust"], 8)
            self.assertEqual(resumed.game_map.collision[changed_index], 1)
            self.assertEqual(resumed.map_id, scene.map_id)
            scene.game_map.collision[changed_index] = original


if __name__ == "__main__":
    unittest.main()
