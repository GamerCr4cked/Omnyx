from __future__ import annotations

import unittest

from game.core.paths import WORLDS_DIR
from game.runtime.actors.player import BUMP_TIME, Player, STEP_TIME
from game.runtime.map_loader import GameMap
from game.runtime.world_scene import WorldScene
from game.sdk.loader import World
from tests.support import FakeApp, boot_pygame


def advance(scene: WorldScene, frames: int) -> None:
    for _ in range(frames):
        scene.update(1 / 60)


class PlayerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        boot_pygame()
        cls.world = World.open(WORLDS_DIR / "_template")
        cls.cottage = GameMap(cls.world.load_map("cottage"))

    def test_step_updates_tile_at_start(self) -> None:
        player = Player(9, 8, "down", None)
        player.update(1 / 60, (0, 1), self.cottage)
        self.assertEqual((player.tx, player.ty), (9, 9))
        self.assertTrue(player.stepping)

        frames = int(STEP_TIME * 60) + 1
        for _ in range(frames):
            player.update(1 / 60, (0, 0), self.cottage)
        self.assertFalse(player.stepping)
        self.assertEqual((player.tx, player.ty), (9, 9))
        self.assertTrue(player.consume_arrival())
        self.assertFalse(player.consume_arrival())

    def test_wall_bumps_without_moving(self) -> None:
        player = Player(1, 5, "down", None)
        player.update(1 / 60, (-1, 0), self.cottage)
        self.assertEqual((player.tx, player.ty), (1, 5))
        self.assertEqual(player.facing, "left")
        for _ in range(3):
            player.update(1 / 60, (-1, 0), self.cottage)
        self.assertNotEqual(player.offset_x, 0.0)

        frames = int(BUMP_TIME * 60) + 2
        for _ in range(frames):
            player.update(1 / 60, (0, 0), self.cottage)
        self.assertEqual(player.offset_x, 0.0)

    def test_held_direction_repeats(self) -> None:
        player = Player(9, 5, "down", None)
        for _ in range(60):
            player.update(1 / 60, (0, 1), self.cottage)
        self.assertGreaterEqual(player.ty, 8)


class DoorTravelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        boot_pygame()
        cls.world = World.open(WORLDS_DIR / "_template")

    def _run_until(self, scene: WorldScene, axis: tuple[int, int], goal, seconds: float = 4.0) -> bool:
        scene.app.input.axis_value = axis
        for _ in range(int(seconds * 60)):
            scene.update(1 / 60)
            if scene.fade.busy:
                scene.app.input.axis_value = (0, 0)
            if goal():
                return True
        return False

    def test_enter_and_leave_the_cottage(self) -> None:
        app = FakeApp()
        scene = WorldScene(
            app,
            self.world,
            start_map="village",
            start_x=14,
            start_y=11,
            start_facing="up",
        )
        scene.on_enter()
        self.assertEqual(scene.map_id, "village")

        entered = self._run_until(
            scene,
            (0, -1),
            lambda: scene.map_id == "cottage" and not scene.fade.busy,
        )
        self.assertTrue(entered, "did not enter the cottage")
        assert scene.player is not None
        self.assertEqual((scene.player.tx, scene.player.ty), (9, 8))
        self.assertEqual(len(scene.return_stack), 1)
        self.assertEqual(scene.return_stack[0], ("village", 14, 10, "down"))

        left = self._run_until(
            scene,
            (0, 1),
            lambda: scene.map_id == "village" and not scene.fade.busy,
        )
        self.assertTrue(left, "did not return to the village")
        assert scene.player is not None
        self.assertEqual((scene.player.tx, scene.player.ty), (14, 10))
        self.assertEqual(scene.player.facing, "down")
        self.assertEqual(scene.return_stack, [])


if __name__ == "__main__":
    unittest.main()
