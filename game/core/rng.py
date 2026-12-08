"""Deterministic randomness.

Every generated asset and every procedural placement takes an explicit seed, so
the game looks identical on every machine and a build can be reproduced.

    rng = make_rng(1234)
    rng.choice(("a", "b"))
"""

from __future__ import annotations

import random

DEFAULT_SEED = 1337


def make_rng(seed: int | None = None) -> random.Random:
    """A private RNG. Pass a seed for reproducible output."""
    return random.Random(DEFAULT_SEED if seed is None else seed)
