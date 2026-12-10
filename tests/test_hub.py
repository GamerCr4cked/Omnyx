from __future__ import annotations

import tempfile
import unittest

import pygame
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

    def window_to_canvas(self, position):
        return position

    def set_scene(self, scene):
        if self.scene is not None:
            self.scene.on_exit()
        self.scene = scene
        scene.on_enter()


class HubFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        boot_pygame()
        cls.world = World.open(WORLDS_DIR / "exile")

    def select_exile(self, hub):
        hub.selected = next(
            index for index, world in enumerate(hub.worlds)
            if world.manifest.id == "exile"
        )


    def test_mouse_selects_save_slot_and_launches_in_same_app(self):
        with tempfile.TemporaryDirectory() as folder:
            app = HubApp()
            hub = HubScene(app, SaveStore(Path(folder)))
            app.scene = hub
            hub.on_enter()

            slot_rect = hub.slot_rects[1]
            hub.handle(pygame.event.Event(
                pygame.MOUSEBUTTONDOWN, button=1, pos=slot_rect.center
            ))
            self.assertEqual(hub.slot, 2)

            hub.handle(pygame.event.Event(
                pygame.MOUSEBUTTONDOWN, button=1, pos=hub.play_rect.center
            ))
            self.assertIsInstance(app.scene, WorldScene)
            self.assertIs(app.scene.app, app)
            self.assertEqual(app.scene._save_slot, 2)

    def test_hub_new_game_save_quit_and_continue(self):
        with tempfile.TemporaryDirectory() as folder:
            app = HubApp()
            saves = SaveStore(Path(folder))

            hub = HubScene(app, saves)
            hub.on_enter()
            self.select_exile(hub)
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
            self.select_exile(resumed_hub)
            resumed_hub.slot = 2
            resumed_hub._launch()

            resumed = app.scene
            self.assertIsInstance(resumed, WorldScene)
            self.assertEqual((resumed.player.tx, resumed.player.ty), (8, 8))
            self.assertEqual(resumed.player.facing, "left")
            self.assertTrue(resumed.get_flag("hub_flow_test"))


if __name__ == "__main__":
    unittest.main()
