"""Smoke tests for the generated Omnyx desktop artwork."""
from __future__ import annotations

import unittest

from game.core.ui_art import make_library_backdrop, make_world_cover
from tests.support import boot_pygame


class UiArtworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        boot_pygame()

    def test_library_backdrop_has_expected_canvas_size(self):
        image = make_library_backdrop()
        self.assertEqual(image.get_size(), (640, 360))

    def test_world_cover_is_deterministic_and_correctly_sized(self):
        first = make_world_cover()
        second = make_world_cover()
        self.assertEqual(first.get_size(), (270, 156))
        self.assertEqual(pygame_image_bytes(first), pygame_image_bytes(second))


def pygame_image_bytes(image):
    import pygame
    return pygame.image.tostring(image, "RGB")


if __name__ == "__main__":
    unittest.main()
