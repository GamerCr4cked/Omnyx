"""Tests for source and frozen bundle data paths."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from game.core.paths import project_root


class ProjectRootTests(unittest.TestCase):
    def test_source_checkout_uses_repository_root(self):
        with patch.object(sys, "frozen", False, create=True):
            self.assertEqual(project_root(), Path(__file__).resolve().parents[1])

    def test_onefile_bundle_uses_pyinstaller_extraction_directory(self):
        with patch.object(sys, "frozen", True, create=True), patch.object(
            sys, "_MEIPASS", "C:/Temp/_MEI12345", create=True
        ):
            self.assertEqual(project_root(), Path("C:/Temp/_MEI12345"))

    def test_onedir_bundle_falls_back_to_executable_directory(self):
        executable = Path(sys.executable).resolve().parent / "Omnyx.exe"
        with patch.object(sys, "frozen", True, create=True), patch.object(
            sys, "_MEIPASS", None, create=True
        ), patch.object(sys, "executable", str(executable)):
            self.assertEqual(project_root(), executable.parent)


if __name__ == "__main__":
    unittest.main()
