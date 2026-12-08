from __future__ import annotations

import unittest

from game.core.camera import Camera
from game.runtime.grid import (
    OPPOSITE,
    TILE,
    facing_from_delta,
    step_from,
    tile_to_world,
    world_to_tile,
)


class GridMathTests(unittest.TestCase):
    def test_tile_to_world(self) -> None:
        self.assertEqual(tile_to_world(0, 0), (0, 0))
        self.assertEqual(tile_to_world(3, 4), (3 * TILE, 4 * TILE))

    def test_world_to_tile_round_trip(self) -> None:
        for tx, ty in ((0, 0), (1, 2), (17, 9)):
            self.assertEqual(world_to_tile(*tile_to_world(tx, ty)), (tx, ty))

    def test_world_to_tile_floors_negatives(self) -> None:
        self.assertEqual(world_to_tile(-1, -1), (-1, -1))
        self.assertEqual(world_to_tile(-TILE, -TILE), (-1, -1))
        self.assertEqual(world_to_tile(-TILE - 1, 0), (-2, 0))

    def test_step_and_opposite(self) -> None:
        self.assertEqual(step_from(5, 5, "up"), (5, 4))
        self.assertEqual(step_from(5, 5, "right"), (6, 5))
        for direction, opposite in OPPOSITE.items():
            dx, dy = step_from(0, 0, direction)
            ox, oy = step_from(0, 0, opposite)
            self.assertEqual((dx + ox, dy + oy), (0, 0))

    def test_facing_from_delta(self) -> None:
        self.assertEqual(facing_from_delta(0, 1), "down")
        self.assertEqual(facing_from_delta(-1, 0), "left")
        self.assertEqual(facing_from_delta(0, 0, "up"), "up")


class CameraTests(unittest.TestCase):
    def test_clamps_to_large_map(self) -> None:
        cam = Camera(640, 360)
        cam.set_bounds(1920, 1280)
        cam.snap(100, 100)
        self.assertEqual((cam.pixel_x, cam.pixel_y), (0, 0))
        cam.snap(1800, 1200)
        self.assertEqual((cam.pixel_x, cam.pixel_y), (1920 - 640, 1280 - 360))

    def test_centres_small_map(self) -> None:
        cam = Camera(640, 360)
        cam.set_bounds(576, 352)
        cam.snap(288, 176)
        self.assertEqual((cam.pixel_x, cam.pixel_y), ((576 - 640) // 2, (352 - 360) // 2))

    def test_follow_converges(self) -> None:
        cam = Camera(640, 360)
        cam.set_bounds(1920, 1280)
        cam.snap(320, 180)
        for _ in range(120):
            cam.follow(1200, 800, 1 / 60)
        self.assertAlmostEqual(cam.x, 1200 - 320, delta=1.0)
        self.assertAlmostEqual(cam.y, 800 - 180, delta=1.0)


if __name__ == "__main__":
    unittest.main()
