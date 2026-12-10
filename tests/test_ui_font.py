"""Smoke tests for the desktop UI font wrapper."""
from __future__ import annotations

import unittest
import pygame

from game.core.ui_font import UiFont
from tests.support import boot_pygame


class UiFontTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        boot_pygame()

    def test_font_measures_and_draws_text(self):
        font = UiFont((240, 245, 250), 14, bold=True)
        surface = pygame.Surface((240, 40), pygame.SRCALPHA)
        width, height = font.measure("Omnyx Library")
        self.assertGreater(width, 0)
        self.assertGreater(height, 0)
        self.assertGreater(font.draw(surface, "Omnyx Library", 4, 4), 4)
        self.assertGreater(font.render("Omnyx").get_width(), 0)


if __name__ == "__main__":
    unittest.main()
