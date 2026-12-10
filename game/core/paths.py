"""Where bundled game data and player data live.

Source checkouts resolve data relative to the repository. PyInstaller builds
resolve bundled assets/worlds from the extraction directory (one-file) or
application directory (one-directory). Player saves remain in APPDATA.
"""

from __future__ import annotations

import sys
from pathlib import Path


def project_root() -> Path:
    if getattr(sys, "frozen", False):
        # PyInstaller one-file builds extract --add-data files into _MEIPASS.
        # One-directory builds can use the executable directory as a fallback.
        bundle_root = getattr(sys, "_MEIPASS", None)
        return Path(bundle_root) if bundle_root else Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


ROOT = project_root()
WORLDS_DIR = ROOT / "worlds"
ASSETS_DIR = ROOT / "assets"
DEFAULT_ATLAS_DIR = ASSETS_DIR / "default_atlas"
