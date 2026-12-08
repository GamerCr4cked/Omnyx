"""Where things live on disk.

One place decides the project root, so a source checkout and a packaged build
both resolve `worlds/` and `assets/` the same way.
"""

from __future__ import annotations

import sys
from pathlib import Path


def project_root() -> Path:
    if getattr(sys, "frozen", False):  # PyInstaller onedir
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


ROOT = project_root()
WORLDS_DIR = ROOT / "worlds"
ASSETS_DIR = ROOT / "assets"
DEFAULT_ATLAS_DIR = ASSETS_DIR / "default_atlas"
