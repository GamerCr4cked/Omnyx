from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from game.core.paths import WORLDS_DIR
from game.hub.hub_scene import HubScene
from game.runtime.save import SaveStore
from game.runtime.world_scene import WorldScene
from game.sdk.loader import World
from tests.support import FakeApp, boot_pygame


class HubApp(FakeApp):
    def __init__(self):
        super().__init__()
        self.scene = None
        self.running = True

    def set_scene(self, scene):
        if self.scene is not None:
            self.scene.on_exit()
        self.scene = scene
        scene.on_enter()


class HubFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        boot_pygame()
        cls.world = World.open(WORLDS_DIR / "_template")

    def select_template(self, hub):
        hub.selected = next(
            index for index, world in enumerate(hub.worlds)
            if world.manifest.id == "template"
        )

    def test_hub_new_game_save_quit_and_continue(self):
        with tempfile.TemporaryDirectory() as folder:
            app = HubApp()
            saves = SaveStore(Path(folder))

            hub = HubScene(app, saves)
            hub.on_enter()
            self.select_template(hub)
            hub.slot = 2
            hub._launch()
            self.assertIsInstance(app.scene, WorldScene)
            first = app.scene
            assert first.player is not None
            first.player.place_at(8, 8, "left")
            first.set_flag("hub_flow_test", True)
            first._save_game()

            # Returning to the hub flushes the manual slot and autosave.
            app.set_scene(HubScene(app, saves))
            resumed_hub = app.scene
            self.select_template(resumed_hub)
            resumed_hub.slot = 2
            resumed_hub._launch()

            resumed = app.scene
            self.assertIsInstance(resumed, WorldScene)
            self.assertEqual((resumed.player.tx, resumed.player.ty), (8, 8))
            self.assertEqual(resumed.player.facing, "left")
            self.assertTrue(resumed.get_flag("hub_flow_test"))


if __name__ == "__main__":
    unittest.main()
