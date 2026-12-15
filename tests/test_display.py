"""Regression tests for aspect-correct window and fullscreen scaling."""
from __future__ import annotations

import unittest

from game.core.app import CANVAS_H, CANVAS_W, fit_viewport


class ViewportFitTests(unittest.TestCase):
    def test_standard_16_by_9_fullscreen_uses_every_pixel(self):
        size, offset, scale = fit_viewport((1920, 1080))
        self.assertEqual(size, (1920, 1080))
        self.assertEqual(offset, (0, 0))
        self.assertEqual(scale, 3.0)

    def test_wide_display_preserves_aspect_ratio_and_centres(self):
        size, offset, scale = fit_viewport((2560, 1080))
        self.assertEqual(size, (1920, 1080))
        self.assertEqual(offset, (320, 0))
        self.assertEqual(scale, 3.0)

    def test_fractional_scale_fills_a_laptop_fullscreen(self):
        size, offset, scale = fit_viewport((1366, 768))
        self.assertEqual(size, (1365, 768))
        self.assertEqual(offset, (0, 0))
        self.assertGreater(scale, 2.0)
        self.assertAlmostEqual(size[0] / size[1], CANVAS_W / CANVAS_H, places=2)

    def test_tall_window_letterboxes_instead_of_stretching(self):
        size, offset, _scale = fit_viewport((1024, 768))
        self.assertEqual(size, (1024, 576))
        self.assertEqual(offset, (0, 96))
        self.assertAlmostEqual(size[0] / size[1], CANVAS_W / CANVAS_H, places=2)

    def test_zero_dimensions_are_safe(self):
        size, offset, scale = fit_viewport((0, 0))
        self.assertEqual(size, (1, 1))
        self.assertEqual(offset, (0, 0))
        self.assertGreater(scale, 0)


if __name__ == "__main__":
    unittest.main()
