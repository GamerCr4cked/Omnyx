"""Omnyx - a platform for playing worlds.

Entry point. Boots the application shell.

    python main.py                play
    python main.py --selftest 120 boot, render 120 frames, exit 0
"""

from __future__ import annotations

import argparse
import os


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="omnyx", description="Omnyx platform")
    parser.add_argument(
        "--selftest",
        type=int,
        default=0,
        metavar="FRAMES",
        help="run headless for N frames and exit (0 = normal play)",
    )
    parser.add_argument(
        "--screenshot",
        default="",
        metavar="PATH",
        help="with --selftest, save the final canvas to PATH",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="start with the F3 debug overlay visible",
    )
    args = parser.parse_args(argv)

    if args.selftest:
        # Must be set before pygame initialises its subsystems.
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

    from game.boot_scene import BootScene
    from game.core.app import App

    app = App(selftest_frames=args.selftest, screenshot_path=args.screenshot)
    app.debug = bool(args.debug)
    app.set_scene(BootScene(app))
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
