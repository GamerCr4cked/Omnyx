"""Logging. One logger, prefixed, to stdout.

    from game.core import log
    log.info("map loaded %s", map_id)
"""

from __future__ import annotations

import logging
import sys

_LOGGER = logging.getLogger("omnyx")

if not _LOGGER.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
    _LOGGER.addHandler(_handler)
    _LOGGER.setLevel(logging.INFO)
    _LOGGER.propagate = False


def debug(message: str, *args: object) -> None:
    _LOGGER.debug(message, *args)


def info(message: str, *args: object) -> None:
    _LOGGER.info(message, *args)


def warn(message: str, *args: object) -> None:
    _LOGGER.warning(message, *args)


def error(message: str, *args: object) -> None:
    _LOGGER.error(message, *args)
