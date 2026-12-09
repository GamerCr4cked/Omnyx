"""Generate the placeholder atlas and the player sheet.

Everything is drawn from the game palette and saved as PNG. The game never runs
Pillow; this is a development tool.

    python tools/make_art.py
"""

from __future__ import annotations

import json
import random
import sys
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from game.core.palette import mix, rgb  # noqa: E402

TILE = 32
COLUMNS = 8
OUT_DIR = ROOT / "assets" / "default_atlas"


# ---------------------------------------------------------------- helpers ----

def solid(name: str, alpha: int = 255) -> tuple[int, int, int, int]:
    r, g, b = rgb(name)
    return (r, g, b, alpha)


def shade(a: str, b: str, t: float, alpha: int = 255) -> tuple[int, int, int, int]:
    r, g, b = mix(a, b, t)
    return (r, g, b, alpha)


def new_tile() -> Image.Image:
    return Image.new("RGBA", (TILE, TILE), (0, 0, 0, 0))


def fill(draw: ImageDraw.ImageDraw, colour: tuple[int, int, int, int]) -> None:
    draw.rectangle([0, 0, TILE - 1, TILE - 1], fill=colour)


def speckle(
    draw: ImageDraw.ImageDraw,
    rng: random.Random,
    colours: tuple[tuple[int, int, int, int], ...],
    count: int,
) -> None:
    for _ in range(count):
        draw.point(
            (rng.randrange(TILE), rng.randrange(TILE)),
            fill=rng.choice(colours),
        )


# ------------------------------------------------------------------ tiles ----

def t_grass() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    fill(d, shade("moss", "fern", 0.68))
    rng = random.Random("grass")
    speckle(d, rng, (shade("moss", "fern", 0.2), shade("fern", "leaf", 0.42)), 46)
    for _ in range(3):
        x, y = rng.randrange(3, 28), rng.randrange(6, 28)
        d.line([(x, y), (x, y - 3)], fill=shade("fern", "leaf", 0.55))
        d.point((x + 1, y - 2), fill=shade("fern", "leaf", 0.25))
    return img


def t_grass_tall() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    fill(d, shade("moss", "fern", 0.68))
    rng = random.Random("grass_tall")
    speckle(d, rng, (shade("moss", "fern", 0.25), shade("fern", "leaf", 0.45)), 26)
    for _ in range(8):
        x, y = rng.randrange(2, 29), rng.randrange(8, 29)
        height = rng.choice((4, 5, 6, 7))
        d.line([(x, y), (x, y - height)], fill=shade("fern", "leaf", 0.6))
        d.line([(x + 1, y - 1), (x + 2, y - height + 1)], fill=shade("moss", "fern", 0.75))
        d.point((x - 1, y - 3), fill=shade("fern", "leaf", 0.35))
    return img


def t_dirt() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    fill(d, shade("soil", "bark", 0.2))
    rng = random.Random("dirt")
    speckle(d, rng, (shade("soil", "bark", 0.45), shade("soil", "sand", 0.3)), 60)
    for _ in range(4):
        x, y = rng.randrange(2, 29), rng.randrange(2, 29)
        d.rectangle([x, y, x + 1, y], fill=shade("stone", "sand", 0.4))
    return img


def t_path() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    fill(d, shade("soil", "sand", 0.35))
    rng = random.Random("path")
    speckle(d, rng, (shade("soil", "sand", 0.55), shade("soil", "bark", 0.3)), 34)

    # Loose cobbles, deliberately off-grid so the tile does not read as brick.
    for _ in range(14):
        x, y = rng.randrange(1, 29), rng.randrange(1, 29)
        w, h = rng.choice(((2, 1), (3, 2), (3, 1), (2, 2), (4, 2)))
        base = shade("sand", "soil", rng.uniform(0.35, 0.6))
        d.rectangle([x, y, x + w - 1, y + h - 1], fill=base)
        d.line([(x, y), (x + w - 1, y)], fill=shade("sand", "bone", 0.35))
        if h > 1:
            d.line([(x, y + h - 1), (x + w - 1, y + h - 1)], fill=shade("soil", "bark", 0.4))
    return img


def t_sand() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    fill(d, shade("sand", "soil", 0.18))
    rng = random.Random("sand")
    speckle(d, rng, (shade("sand", "plank", 0.25), shade("sand", "honey", 0.3)), 58)
    for _ in range(3):
        x, y = rng.randrange(3, 28), rng.randrange(3, 28)
        d.line([(x, y), (x + 3, y - 1)], fill=shade("sand", "soil", 0.45))
    return img


def t_stone_floor() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    fill(d, shade("slate", "ink", 0.15))
    for gy in range(0, TILE, 16):
        for gx in range(0, TILE, 16):
            d.rectangle(
                [gx + 1, gy + 1, gx + 15, gy + 15],
                fill=shade("stone", "slate", 0.3),
            )
            d.line(
                [(gx + 1, gy + 1), (gx + 15, gy + 1)],
                fill=shade("stone", "silver", 0.18),
            )
            d.line(
                [(gx + 1, gy + 2), (gx + 1, gy + 15)],
                fill=shade("stone", "silver", 0.1),
            )
            d.line(
                [(gx + 4, gy + 5), (gx + 8, gy + 8), (gx + 7, gy + 12)],
                fill=shade("slate", "ink", 0.2),
            )
    return img


def t_wood_floor() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    fill(d, shade("wood", "plank", 0.45))
    for row, y in enumerate(range(0, TILE, 8)):
        d.line([(0, y), (TILE - 1, y)], fill=shade("bark", "wood", 0.55))
        d.line([(0, y + 1), (TILE - 1, y + 1)], fill=shade("wood", "plank", 0.75))
        joint = 8 if row % 2 == 0 else 24
        d.line([(joint, y + 2), (joint, y + 7)], fill=shade("bark", "wood", 0.6))
        d.point((joint + 1, y + 3), fill=shade("bark", "wood", 0.45))
    return img


def t_water() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    fill(d, shade("sea", "night", 0.28))
    rng = random.Random("water")
    for row, y in enumerate((6, 14, 22, 30)):
        x = 2 if row % 2 == 0 else 8
        while x < TILE:
            length = rng.randrange(3, 7)
            d.line(
                [(x, y), (min(TILE - 1, x + length), y)],
                fill=shade("sea", "ice", 0.42),
            )
            d.point((x, y + 1), fill=shade("sea", "ink", 0.2))
            x += length + rng.randrange(4, 9)
    return img


def t_tree() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    d.ellipse([7, 26, 25, 31], fill=solid("ink", 80))
    d.rectangle([14, 19, 17, 30], fill=solid("bark"))
    d.line([(17, 20), (17, 30)], fill=shade("bark", "ink", 0.35))
    d.rectangle([12, 29, 19, 30], fill=shade("bark", "ink", 0.4))

    d.ellipse([0, 0, 31, 25], fill=shade("moss", "ink", 0.2))
    d.ellipse([2, 1, 29, 23], fill=solid("moss"))
    d.ellipse([4, 3, 27, 20], fill=solid("fern"))
    d.ellipse([8, 4, 23, 16], fill=shade("fern", "leaf", 0.55))

    rng = random.Random("tree")
    for _ in range(26):
        x, y = rng.randrange(4, 27), rng.randrange(3, 22)
        d.point((x, y), fill=shade("fern", "leaf", rng.uniform(0.4, 0.95)))
    for _ in range(5):
        x, y = rng.randrange(7, 24), rng.randrange(5, 20)
        d.point((x, y), fill=shade("moss", "ink", 0.25))
    return img


def t_bush() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    d.ellipse([5, 23, 26, 30], fill=solid("ink", 70))
    d.ellipse([4, 14, 27, 29], fill=shade("moss", "ink", 0.1))
    d.ellipse([6, 13, 25, 27], fill=solid("fern"))
    d.ellipse([9, 15, 21, 24], fill=shade("fern", "leaf", 0.45))
    rng = random.Random("bush")
    for _ in range(10):
        d.point(
            (rng.randrange(7, 24), rng.randrange(15, 27)),
            fill=shade("fern", "leaf", 0.8),
        )
    return img


def t_bramble() -> Image.Image:
    """A thorny mass that only a spell or a strong arm can clear."""
    img = new_tile()
    d = ImageDraw.Draw(img)
    d.ellipse([2, 24, 30, 31], fill=solid("ink", 70))
    d.ellipse([3, 11, 29, 30], fill=shade("moss", "ink", 0.25))
    d.ellipse([6, 13, 26, 28], fill=shade("moss", "fern", 0.25))
    rng = random.Random("bramble")
    for _ in range(26):
        x, y = rng.randrange(5, 27), rng.randrange(10, 28)
        if (x - 16) ** 2 + (y - 19) ** 2 < 95:
            d.point((x, y), fill=shade("fern", "leaf", 0.5))
    for x1, y1, x2, y2 in (
        (6, 18, 2, 13), (11, 12, 8, 6), (19, 11, 22, 5),
        (25, 17, 30, 12), (27, 24, 31, 22), (8, 26, 3, 28),
    ):
        d.line([(x1, y1), (x2, y2)], fill=shade("bark", "bone", 0.35))
        d.point((x2, y2), fill=shade("bark", "bone", 0.55))
    for x, y in ((11, 21), (20, 18), (16, 25)):
        d.rectangle([x, y, x + 1, y + 1], fill=solid("blood"))
        d.point((x, y), fill=solid("rose"))
    return img


def t_rock() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    d.ellipse([6, 25, 27, 30], fill=solid("ink", 70))
    d.polygon(
        [(5, 26), (4, 20), (9, 14), (20, 12), (27, 18), (28, 26)],
        fill=shade("stone", "slate", 0.25),
    )
    d.polygon(
        [(8, 16), (18, 14), (23, 18), (20, 22), (9, 22)],
        fill=shade("stone", "mist", 0.25),
    )
    d.line([(9, 14), (20, 12)], fill=shade("stone", "silver", 0.3))
    d.line([(5, 25), (27, 25)], fill=shade("slate", "ink", 0.35))
    return img


def t_flower() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    rng = random.Random("flower")
    colours = ("gold", "rose", "ice")
    for _ in range(4):
        x, y = rng.randrange(3, 28), rng.randrange(9, 28)
        d.line([(x, y + 5), (x, y)], fill=shade("fern", "leaf", 0.4))
        d.point((x + 1, y + 3), fill=shade("fern", "leaf", 0.7))
        petal = colours[rng.randrange(len(colours))]
        d.point((x - 1, y - 1), fill=solid(petal))
        d.point((x + 1, y - 1), fill=solid(petal))
        d.point((x, y - 1), fill=solid(petal))
        d.point((x, y), fill=solid("honey"))
    return img


def t_fence_h() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    for y in (15, 23):
        d.rectangle([0, y, TILE - 1, y + 2], fill=solid("wood"))
        d.line([(0, y), (TILE - 1, y)], fill=solid("plank"))
        d.line([(0, y + 2), (TILE - 1, y + 2)], fill=shade("bark", "ink", 0.25))
    for x in (2, 26):
        d.rectangle([x, 11, x + 3, 30], fill=solid("bark"))
        d.line([(x, 12), (x, 29)], fill=solid("wood"))
        d.line([(x, 11), (x + 3, 11)], fill=solid("plank"))
    return img


def t_fence_broken() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    for y in (15, 23):
        d.rectangle([0, y, 10, y + 2], fill=solid("wood"))
        d.line([(0, y), (10, y)], fill=solid("plank"))
        d.line([(0, y + 2), (10, y + 2)], fill=shade("bark", "ink", 0.25))
        d.rectangle([21, y, TILE - 1, y + 2], fill=solid("wood"))
        d.line([(21, y), (TILE - 1, y)], fill=solid("plank"))
        d.line([(21, y + 2), (TILE - 1, y + 2)], fill=shade("bark", "ink", 0.25))
        d.line([(10, y), (13, y - 2)], fill=solid("bark"))
        d.line([(18, y - 2), (21, y)], fill=solid("bark"))
    for x in (2, 26):
        d.rectangle([x, 11, x + 3, 30], fill=solid("bark"))
        d.line([(x, 12), (x, 29)], fill=solid("wood"))
        d.line([(x, 11), (x + 3, 11)], fill=solid("plank"))
    for x, y in ((13, 29), (17, 28), (15, 31)):
        d.line([(x, y), (x + 2, y - 2)], fill=shade("wood", "plank", 0.4))
    return img


def t_wall_ext() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    plaster = shade("sand", "stone", 0.5)
    fill(d, plaster)

    # Stone foundation along the bottom.
    d.rectangle([0, 26, TILE - 1, TILE - 1], fill=shade("stone", "slate", 0.2))
    for x in range(0, TILE, 11):
        d.line([(x, 27), (x, 31)], fill=shade("slate", "ink", 0.25))
    d.line([(0, 26), (TILE - 1, 26)], fill=shade("stone", "mist", 0.3))

    # Timber frame: posts at both edges, a beam under the roof.
    d.rectangle([0, 0, 2, TILE - 1], fill=solid("bark"))
    d.rectangle([TILE - 3, 0, TILE - 1, TILE - 1], fill=shade("bark", "ink", 0.25))
    d.rectangle([0, 0, TILE - 1, 2], fill=solid("bark"))
    d.line([(0, 3), (TILE - 1, 3)], fill=shade("bark", "ink", 0.3))
    d.line([(3, 1), (TILE - 4, 1)], fill=solid("wood"))

    # A couple of pegs and plaster texture.
    rng = random.Random("wall_ext")
    for _ in range(14):
        d.point(
            (rng.randrange(4, 28), rng.randrange(6, 24)),
            fill=shade("sand", "stone", 0.25),
        )
    d.point((1, 12), fill=solid("wood"))
    d.point((30, 12), fill=shade("wood", "ink", 0.3))
    return img


def t_roof() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    fill(d, shade("slate", "sea", 0.35))
    for row, y in enumerate(range(0, TILE, 6)):
        offset = 4 if row % 2 else 0
        for x in range(-8 + offset, TILE + 8, 8):
            d.rectangle(
                [x, y, x + 7, y + 5],
                fill=shade("stone", "slate", 0.55),
                outline=shade("slate", "ink", 0.3),
            )
            d.line([(x + 1, y + 1), (x + 6, y + 1)], fill=shade("stone", "ice", 0.3))
            d.line([(x + 1, y + 4), (x + 6, y + 4)], fill=shade("slate", "sea", 0.4))
    return img


def t_wall_int() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    fill(d, shade("sand", "plank", 0.38))
    rng = random.Random("wall_int")
    speckle(d, rng, (shade("sand", "plank", 0.5), shade("sand", "bone", 0.25)), 40)
    d.rectangle([0, 0, TILE - 1, 1], fill=shade("sand", "slate", 0.35))
    d.rectangle([0, 26, TILE - 1, TILE - 1], fill=shade("bark", "ink", 0.25))
    d.line([(0, 26), (TILE - 1, 26)], fill=solid("plank"))
    for x in (5, 21):
        d.point((x, 27), fill=shade("bark", "ink", 0.5))
    return img


def t_wall_side() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    fill(d, shade("sand", "plank", 0.38))
    rng = random.Random("wall_side")
    speckle(d, rng, (shade("sand", "plank", 0.5), shade("sand", "bone", 0.25)), 42)
    d.rectangle([0, 0, 1, TILE - 1], fill=shade("sand", "slate", 0.3))
    d.rectangle([TILE - 2, 0, TILE - 1, TILE - 1], fill=shade("sand", "slate", 0.38))
    d.line([(2, 4), (2, TILE - 4)], fill=shade("sand", "bone", 0.2))
    return img


def t_wall_bottom() -> Image.Image:
    return t_wall_int().transpose(Image.Transpose.FLIP_TOP_BOTTOM)


def t_window() -> Image.Image:
    img = t_wall_int()
    d = ImageDraw.Draw(img)
    d.rectangle([6, 5, 25, 24], fill=solid("bark"))
    d.rectangle([8, 7, 23, 22], fill=shade("sea", "ice", 0.15))
    d.rectangle([8, 7, 23, 13], fill=shade("ice", "sea", 0.25))
    d.line([(8, 8), (23, 8)], fill=shade("ice", "white", 0.35))
    d.line([(15, 7), (16, 22)], fill=solid("bark"))
    d.line([(8, 14), (23, 15)], fill=solid("bark"))
    d.rectangle([6, 5, 25, 24], outline=shade("bark", "ink", 0.3))
    return img


def t_door() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    fill(d, solid("ink"))
    d.rectangle([2, 1, 29, 31], fill=solid("bark"))
    d.rectangle([4, 3, 27, 31], fill=solid("wood"))
    for x in (10, 18):
        d.line([(x, 4), (x, 30)], fill=shade("bark", "ink", 0.25))
        d.line([(x + 1, 4), (x + 1, 30)], fill=shade("wood", "plank", 0.45))
    d.rectangle([6, 6, 25, 14], outline=shade("bark", "ink", 0.35))
    d.rectangle([6, 18, 25, 27], outline=shade("bark", "ink", 0.35))
    d.rectangle([21, 16, 23, 18], fill=solid("gold"))
    d.point((21, 16), fill=solid("honey"))
    d.rectangle([2, 29, 29, 31], fill=shade("stone", "slate", 0.3))
    d.line([(2, 29), (29, 29)], fill=shade("stone", "mist", 0.2))
    return img


def t_bed() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    d.rectangle([2, 4, 29, 29], fill=solid("bark"))
    d.rectangle([4, 6, 27, 27], fill=solid("bone"))
    d.rectangle([4, 14, 27, 27], fill=shade("sea", "night", 0.15))
    d.line([(5, 18), (26, 18)], fill=shade("sea", "ice", 0.3))
    d.line([(5, 23), (26, 23)], fill=shade("sea", "ice", 0.2))
    d.rectangle([6, 7, 14, 13], fill=solid("white"))
    d.rectangle([6, 7, 14, 13], outline=shade("bone", "mist", 0.3))
    d.line([(2, 29), (29, 29)], fill=shade("bark", "ink", 0.4))
    return img


def t_table() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    d.ellipse([5, 23, 27, 29], fill=solid("ink", 60))
    d.ellipse([3, 7, 28, 26], fill=solid("bark"))
    d.ellipse([5, 9, 26, 24], fill=solid("wood"))
    d.ellipse([7, 10, 24, 21], fill=shade("wood", "plank", 0.45))
    d.line([(9, 13), (22, 13)], fill=shade("plank", "wood", 0.2))
    d.line([(9, 17), (22, 17)], fill=shade("plank", "wood", 0.2))
    d.rectangle([18, 11, 20, 12], fill=solid("honey"))
    return img


def t_rug() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    fill(d, shade("rose", "blood", 0.32))
    lattice = shade("gold", "rose", 0.45)
    d.line([(0, 0), (TILE - 1, TILE - 1)], fill=lattice)
    d.line([(TILE - 1, 0), (0, TILE - 1)], fill=lattice)
    d.line([(0, 16), (TILE - 1, 16)], fill=shade("blood", "ink", 0.25))
    d.line([(16, 0), (16, TILE - 1)], fill=shade("blood", "ink", 0.25))
    d.polygon(
        [(15, 12), (20, 16), (15, 20), (10, 16)],
        fill=shade("rose", "gold", 0.32),
    )
    d.point((15, 16), fill=solid("honey"))
    return img


def t_shelf() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    d.rectangle([1, 1, 30, 30], fill=solid("bark"))
    d.rectangle([3, 3, 28, 28], fill=solid("night"))
    for y in (10, 19, 28):
        d.rectangle([3, y, 28, y + 1], fill=solid("wood"))
    rng = random.Random("shelf")
    book_colours = ("sea", "ember", "gold", "rose", "moss", "mist")
    for row, y in enumerate((4, 13, 22)):
        x = 4
        while x < 26:
            width = rng.choice((2, 2, 3))
            height = rng.choice((4, 5, 6))
            d.rectangle(
                [x, y + (6 - height), x + width, y + 5],
                fill=solid(book_colours[rng.randrange(len(book_colours))]),
            )
            x += width + 1
    return img


def t_well() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    d.ellipse([2, 24, 29, 31], fill=solid("ink", 70))
    d.ellipse([2, 6, 29, 30], fill=shade("stone", "sand", 0.35))
    d.ellipse([5, 9, 26, 27], fill=shade("stone", "mist", 0.35))
    d.ellipse([8, 12, 23, 24], fill=shade("sea", "ink", 0.45))
    d.ellipse([10, 15, 21, 21], fill=shade("sea", "night", 0.1))

    for x, y in ((6, 11), (11, 7), (18, 7), (23, 11), (25, 17), (23, 24), (16, 26), (8, 24)):
        d.rectangle([x, y, x + 2, y + 1], fill=shade("stone", "bone", 0.35))

    # A beam across the rim, with a rope and bucket over the water.
    d.rectangle([3, 10, 28, 12], fill=solid("wood"))
    d.line([(3, 10), (28, 10)], fill=solid("plank"))
    d.line([(3, 12), (28, 12)], fill=shade("bark", "ink", 0.3))
    d.line([(16, 13), (16, 17)], fill=shade("bone", "mist", 0.45))
    d.rectangle([14, 17, 18, 20], fill=solid("wood"))
    d.line([(14, 17), (18, 17)], fill=solid("plank"))
    return img


def t_sign() -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    d.rectangle([15, 16, 17, 31], fill=solid("bark"))
    d.rectangle([4, 6, 27, 20], fill=solid("bark"))
    d.rectangle([6, 8, 25, 18], fill=solid("wood"))
    for y in (10, 13, 16):
        d.line([(8, y), (23, y)], fill=shade("bark", "ink", 0.2))
    d.line([(6, 8), (25, 8)], fill=solid("plank"))
    return img


TILES = (
    ("grass", t_grass),
    ("grass_tall", t_grass_tall),
    ("dirt", t_dirt),
    ("path", t_path),
    ("sand", t_sand),
    ("stone_floor", t_stone_floor),
    ("wood_floor", t_wood_floor),
    ("water", t_water),
    ("tree", t_tree),
    ("bush", t_bush),
    ("bramble", t_bramble),
    ("rock", t_rock),
    ("flower", t_flower),
    ("fence_h", t_fence_h),
    ("fence_broken", t_fence_broken),
    ("wall_ext", t_wall_ext),
    ("roof", t_roof),
    ("wall_int", t_wall_int),
    ("wall_side", t_wall_side),
    ("wall_bottom", t_wall_bottom),
    ("window", t_window),
    ("door", t_door),
    ("bed", t_bed),
    ("table", t_table),
    ("rug", t_rug),
    ("shelf", t_shelf),
    ("well", t_well),
    ("sign", t_sign),
)


# ------------------------------------------------------------------ ren ------

def _rect(d: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int, colour) -> None:
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=colour)


def _spans(d, spans, colour) -> None:
    for y, x, w in spans:
        _rect(d, x, y, w, 1, colour)


@dataclass(frozen=True)
class Look:
    """Everything that makes one generated character read as themselves."""

    cloak: str
    dark: str
    trim: str
    accent: str
    hair: str
    highlight: str
    detail: str


LOOKS: dict[str, Look] = {
    "ren": Look("sea", "night", "gold", "ember", "bark", "mist", "hood"),
    "fen": Look("fern", "moss", "leaf", "honey", "bark", "leaf", "feather"),
    "mira": Look("rose", "blood", "gold", "honey", "flame", "honey", "ears"),
    "ysolde": Look("mist", "stone", "ice", "white", "silver", "ice", "longhair"),
    "bram": Look("stone", "slate", "ember", "flame", "bark", "mist", "beard"),
}


def _ren_body(d: ImageDraw.ImageDraw, frame: int, look: Look) -> None:
    """Shared robe, shoulders and feet for every facing."""
    boot_left = 25 if frame == 1 else 26
    boot_right = 26 if frame == 1 else 25
    _rect(d, 11, boot_left, 4, 3, shade(look.hair, "ink", 0.35))
    _rect(d, 17, boot_right, 4, 3, shade(look.hair, "ink", 0.35))
    d.point((11, boot_left), fill=solid(look.hair))
    d.point((17, boot_right), fill=solid(look.hair))

    spans = (
        (13, 11, 10), (14, 11, 10), (15, 10, 12), (16, 10, 12), (17, 10, 12),
        (18, 9, 14), (19, 9, 14), (20, 9, 14), (21, 9, 14),
        (22, 8, 16), (23, 8, 16), (24, 8, 16), (25, 7, 18),
    )
    _spans(d, spans, solid(look.cloak))
    for y, x, w in spans:
        d.point((x, y), fill=solid(look.dark))
        d.point((x + w - 1, y), fill=solid(look.dark))
    _rect(d, 13, 15, 6, 10, shade(look.cloak, look.dark, 0.45))
    _rect(d, 10, 18, 12, 1, solid(look.trim))
    _rect(d, 15, 18, 2, 1, solid(look.accent))
    _rect(d, 7, 25, 18, 1, solid(look.trim))
    _rect(d, 9, 12, 14, 3, shade(look.cloak, look.dark, 0.2))
    _rect(d, 15, 13, 2, 2, solid(look.trim))
    d.point((15, 13), fill=solid(look.accent))


def _accessory_down(d: ImageDraw.ImageDraw, look: Look) -> None:
    if look.detail == "feather":
        d.polygon([(21, 2), (24, 4), (21, 7)], fill=solid(look.trim))
        d.line([(21, 3), (23, 4)], fill=solid(look.accent))
    elif look.detail == "ears":
        d.polygon([(11, 5), (12, 1), (15, 4)], fill=solid(look.hair))
        d.polygon([(17, 4), (20, 1), (21, 5)], fill=solid(look.hair))
        d.point((13, 3), fill=solid(look.accent))
        d.point((19, 3), fill=solid(look.accent))
    elif look.detail == "longhair":
        _rect(d, 9, 6, 2, 7, solid(look.hair))
        _rect(d, 21, 6, 2, 7, solid(look.hair))
        d.point((10, 8), fill=solid(look.highlight))
        d.point((21, 9), fill=solid(look.highlight))
    elif look.detail == "beard":
        _rect(d, 13, 11, 6, 2, solid(look.hair))
        _rect(d, 12, 12, 1, 1, solid(look.hair))
        _rect(d, 19, 12, 1, 1, solid(look.hair))
        _rect(d, 7, 14, 3, 2, solid(look.trim))
        _rect(d, 22, 14, 3, 2, solid(look.trim))


def _accessory_up(d: ImageDraw.ImageDraw, look: Look) -> None:
    if look.detail == "feather":
        d.polygon([(21, 2), (24, 4), (21, 7)], fill=solid(look.trim))
    elif look.detail == "ears":
        d.polygon([(11, 5), (12, 1), (15, 4)], fill=solid(look.hair))
        d.polygon([(17, 4), (20, 1), (21, 5)], fill=solid(look.hair))
    elif look.detail == "longhair":
        _rect(d, 10, 5, 12, 8, solid(look.hair))
        _rect(d, 14, 6, 4, 6, shade(look.hair, look.cloak, 0.3))
    elif look.detail == "beard":
        _rect(d, 12, 11, 8, 2, solid(look.hair))
        _rect(d, 7, 14, 3, 2, solid(look.trim))
        _rect(d, 22, 14, 3, 2, solid(look.trim))


def _accessory_left(d: ImageDraw.ImageDraw, look: Look) -> None:
    if look.detail == "feather":
        d.polygon([(17, 2), (20, 4), (17, 7)], fill=solid(look.trim))
    elif look.detail == "ears":
        d.polygon([(12, 5), (13, 1), (16, 4)], fill=solid(look.hair))
    elif look.detail == "longhair":
        _rect(d, 12, 6, 2, 8, solid(look.hair))
    elif look.detail == "beard":
        _rect(d, 10, 11, 4, 2, solid(look.hair))
        _rect(d, 8, 14, 3, 2, solid(look.trim))


def _ren_down(frame: int, look: Look) -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    d.ellipse([9, 27, 22, 31], fill=solid("ink", 70))
    _ren_body(d, frame, look)

    hood = (
        (1, 15, 2), (2, 14, 4), (3, 13, 6), (4, 12, 8), (5, 12, 8),
        (6, 11, 10), (7, 11, 10), (8, 11, 10), (9, 11, 10), (10, 11, 10),
        (11, 11, 10), (12, 12, 8), (13, 12, 8),
    )
    _spans(d, hood, solid(look.cloak))
    _rect(d, 11, 6, 1, 6, shade(look.cloak, look.dark, 0.35))
    _rect(d, 20, 6, 1, 6, shade(look.cloak, look.dark, 0.35))
    _rect(d, 12, 4, 8, 1, shade(look.cloak, look.highlight, 0.2))

    face = (
        (6, 13, 6), (7, 12, 8), (8, 12, 8), (9, 12, 8),
        (10, 12, 8), (11, 13, 6), (12, 14, 4),
    )
    _spans(d, face, solid("skin"))
    _rect(d, 12, 5, 8, 1, solid(look.hair))
    _rect(d, 12, 6, 2, 1, solid(look.hair))
    _rect(d, 18, 6, 2, 1, solid(look.hair))
    d.point((14, 8), fill=solid("ink"))
    d.point((17, 8), fill=solid("ink"))
    d.point((15, 10), fill=shade("skin", "skin_shade", 0.5))
    _rect(d, 15, 11, 2, 1, shade("skin_shade", "ink", 0.35))
    _rect(d, 14, 12, 4, 1, solid("skin_shade"))

    if look.detail == "beard":
        _rect(d, 13, 12, 6, 1, shade(look.hair, "ink", 0.15))
        _rect(d, 14, 13, 4, 1, solid(look.hair))
    _accessory_down(d, look)
    return img


def _ren_up(frame: int, look: Look) -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    d.ellipse([9, 27, 22, 31], fill=solid("ink", 70))
    _ren_body(d, frame, look)

    hood = (
        (1, 15, 2), (2, 14, 4), (3, 13, 6), (4, 12, 8), (5, 12, 8),
        (6, 11, 10), (7, 11, 10), (8, 11, 10), (9, 11, 10), (10, 11, 10),
        (11, 11, 10), (12, 12, 8), (13, 12, 8),
    )
    _spans(d, hood, solid(look.cloak))
    _rect(d, 12, 4, 8, 1, shade(look.cloak, look.highlight, 0.2))
    _rect(d, 15, 5, 2, 7, shade(look.cloak, look.dark, 0.4))
    _rect(d, 11, 5, 1, 7, shade(look.cloak, look.dark, 0.3))
    _rect(d, 20, 5, 1, 7, shade(look.cloak, look.dark, 0.3))
    _rect(d, 12, 12, 8, 1, solid(look.trim))
    _rect(d, 15, 12, 2, 1, solid(look.accent))
    _accessory_up(d, look)
    return img


def _ren_left(frame: int, look: Look) -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    d.ellipse([9, 27, 22, 31], fill=solid("ink", 70))

    front_boot = 25 if frame == 1 else 26
    back_boot = 26 if frame == 1 else 25
    _rect(d, 8, front_boot, 4, 3, shade(look.hair, "ink", 0.35))
    _rect(d, 16, back_boot, 4, 3, shade(look.hair, "ink", 0.35))

    spans = (
        (13, 12, 9), (14, 11, 11), (15, 11, 10), (16, 11, 10), (17, 11, 10),
        (18, 10, 12), (19, 10, 12), (20, 10, 12), (21, 10, 12), (22, 10, 12),
        (23, 9, 14), (24, 9, 14), (25, 9, 14),
    )
    _spans(d, spans, solid(look.cloak))
    for y, x, w in spans:
        d.point((x, y), fill=solid(look.dark))
        d.point((x + w - 1, y), fill=solid(look.dark))
    _rect(d, 9, 25, 14, 1, solid(look.trim))
    _rect(d, 10, 18, 12, 1, solid(look.trim))
    d.point((14, 18), fill=solid(look.accent))
    _rect(d, 11, 12, 11, 3, shade(look.cloak, look.dark, 0.2))
    _rect(d, 8, 16, 4, 5, shade(look.cloak, look.dark, 0.05))
    _rect(d, 8, 20, 3, 2, solid("skin"))
    _rect(d, 8, 21, 3, 1, solid("skin_shade"))

    hood = (
        (1, 17, 2), (2, 16, 3), (3, 15, 5), (4, 14, 7), (5, 13, 8),
        (6, 12, 9), (7, 12, 9), (8, 12, 9), (9, 12, 9), (10, 12, 9),
        (11, 12, 9), (12, 13, 7), (13, 13, 7),
    )
    _spans(d, hood, solid(look.cloak))
    d.point((18, 4), fill=shade(look.cloak, look.highlight, 0.25))
    _rect(d, 12, 5, 6, 1, shade(look.cloak, look.dark, 0.35))

    face = (
        (6, 12, 4), (7, 11, 5), (8, 10, 6), (9, 10, 6),
        (10, 11, 5), (11, 12, 4),
    )
    _spans(d, face, solid("skin"))
    d.point((9, 9), fill=solid("skin"))
    _rect(d, 13, 5, 3, 1, solid(look.hair))
    _rect(d, 12, 6, 3, 1, solid(look.hair))
    d.point((11, 8), fill=solid("ink"))
    d.point((14, 10), fill=shade("skin_shade", "ink", 0.3))
    _rect(d, 12, 11, 2, 1, solid("skin_shade"))
    _accessory_left(d, look)
    return img


def make_character_sheet(look: Look) -> Image.Image:
    sheet = Image.new("RGBA", (TILE * 3, TILE * 4), (0, 0, 0, 0))
    rows = (
        [_ren_down(0, look), _ren_down(1, look), _ren_down(2, look)],
        [_ren_left(0, look), _ren_left(1, look), _ren_left(2, look)],
        [
            _ren_left(0, look).transpose(Image.Transpose.FLIP_LEFT_RIGHT),
            _ren_left(1, look).transpose(Image.Transpose.FLIP_LEFT_RIGHT),
            _ren_left(2, look).transpose(Image.Transpose.FLIP_LEFT_RIGHT),
        ],
        [_ren_up(0, look), _ren_up(1, look), _ren_up(2, look)],
    )
    for row, frames in enumerate(rows):
        for column, frame in enumerate(frames):
            sheet.paste(frame, (column * TILE, row * TILE))
    return sheet


# ----------------------------------------------------------------- icons -----

ICON = 16


def new_icon() -> Image.Image:
    return Image.new("RGBA", (ICON, ICON), (0, 0, 0, 0))


def icon_climb() -> Image.Image:
    img = new_icon()
    d = ImageDraw.Draw(img)
    for x, y in ((1, 11), (6, 8), (11, 5)):
        d.rectangle([x, y, x + 4, 14], fill=shade("stone", "silver", 0.2))
        d.line([(x, y), (x + 4, y)], fill=shade("stone", "mist", 0.35))
        d.line([(x, y + 1), (x, 14)], fill=shade("stone", "slate", 0.35))
    d.line([(8, 6), (8, 2)], fill=solid("leaf"))
    d.line([(8, 2), (6, 4)], fill=solid("leaf"))
    d.line([(8, 2), (10, 4)], fill=solid("leaf"))
    return img


def icon_scent() -> Image.Image:
    img = new_icon()
    d = ImageDraw.Draw(img)
    d.ellipse([1, 6, 4, 9], fill=solid("leaf"))
    for radius, colour in ((3, "fern"), (5, "leaf"), (7, "honey")):
        d.arc([4 - radius, 8 - radius, 4 + radius, 8 + radius], -55, 55, fill=solid(colour))
    d.point((3, 5), fill=solid("bone"))
    return img


def icon_illusion() -> Image.Image:
    img = new_icon()
    d = ImageDraw.Draw(img)
    d.polygon([(1, 8), (8, 3), (15, 8), (8, 13)], fill=shade("sea", "ice", 0.25))
    d.polygon([(3, 8), (8, 5), (13, 8), (8, 11)], fill=solid("ice"))
    d.ellipse([6, 6, 10, 10], fill=solid("night"))
    d.point((7, 7), fill=solid("white"))
    d.point((2, 4), fill=solid("silver"))
    return img


def icon_force() -> Image.Image:
    img = new_icon()
    d = ImageDraw.Draw(img)
    for x0, y0, x1, y1 in (
        (8, 1, 8, 6), (8, 10, 8, 15), (1, 8, 6, 8), (10, 8, 15, 8),
        (3, 3, 6, 6), (10, 10, 13, 13), (13, 3, 10, 6), (6, 10, 3, 13),
    ):
        d.line([(x0, y0), (x1, y1)], fill=solid("ember"))
    d.rectangle([6, 6, 9, 9], fill=solid("flame"))
    d.point((8, 7), fill=solid("honey"))
    return img


def icon_magic() -> Image.Image:
    img = new_icon()
    d = ImageDraw.Draw(img)
    d.polygon([(8, 1), (10, 6), (15, 8), (10, 10), (8, 15), (6, 10), (1, 8), (6, 6)],
              fill=solid("gold"))
    d.polygon([(8, 4), (9, 7), (12, 8), (9, 9), (8, 12), (7, 9), (4, 8), (7, 7)],
              fill=solid("honey"))
    d.point((13, 3), fill=solid("ice"))
    d.point((3, 12), fill=solid("rose"))
    return img


ICONS = (
    ("climb", icon_climb),
    ("scent", icon_scent),
    ("illusion", icon_illusion),
    ("force", icon_force),
    ("magic", icon_magic),
)


# ---------------------------------------------------------------- enemies -----

def _shadow(d: ImageDraw.ImageDraw, y: int = 27) -> None:
    d.ellipse([8, y, 24, y + 4], fill=solid("ink", 70))


def _wolf_down(d, frame: int, body: str, dark: str, light: str, eye: str) -> None:
    _shadow(d)
    bob = 1 if frame != 0 else 0
    # Tail behind the body.
    d.polygon([(14, 8 + bob), (18, 2 + bob), (20, 9 + bob)], fill=solid(dark))
    d.polygon([(15, 8 + bob), (18, 4 + bob), (19, 9 + bob)], fill=solid(body))
    # Body and haunches.
    d.ellipse([9, 9 + bob, 23, 25 + bob], fill=solid(body))
    d.ellipse([10, 14 + bob, 22, 25 + bob], fill=shade(body, dark, 0.15))
    # Head.
    d.ellipse([10, 17 + bob, 22, 28 + bob], fill=solid(body))
    d.polygon([(10, 18 + bob), (11, 12 + bob), (15, 18 + bob)], fill=solid(dark))
    d.polygon([(17, 18 + bob), (21, 12 + bob), (22, 18 + bob)], fill=solid(dark))
    d.point((12, 16 + bob), fill=solid(light))
    d.point((20, 16 + bob), fill=solid(light))
    # Muzzle and eyes.
    _rect(d, 14, 23 + bob, 4, 2, solid(light))
    d.point((13, 21 + bob), fill=solid(eye))
    d.point((18, 21 + bob), fill=solid(eye))
    d.point((13, 22 + bob), fill=solid("ink"))
    d.point((18, 22 + bob), fill=solid("ink"))
    # Legs: alternate the stride.
    left = 10 if frame == 1 else 11
    right = 18 if frame == 2 else 19
    _rect(d, left, 25, 3, 5, solid(dark))
    _rect(d, right, 25, 3, 5, solid(dark))


def _wolf_up(d, frame: int, body: str, dark: str, light: str, eye: str) -> None:
    _shadow(d)
    bob = 1 if frame != 0 else 0
    d.ellipse([9, 8 + bob, 23, 24 + bob], fill=solid(body))
    d.ellipse([10, 13 + bob, 22, 25 + bob], fill=shade(body, dark, 0.2))
    d.polygon([(11, 9 + bob), (12, 4 + bob), (16, 9 + bob)], fill=solid(dark))
    d.polygon([(17, 9 + bob), (20, 4 + bob), (21, 9 + bob)], fill=solid(dark))
    # Tail hanging down the back.
    d.polygon([(15, 22 + bob), (18, 29), (20, 23 + bob)], fill=solid(dark))
    left = 10 if frame == 1 else 11
    right = 18 if frame == 2 else 19
    _rect(d, left, 25, 3, 5, solid(dark))
    _rect(d, right, 25, 3, 5, solid(dark))


def _wolf_side(d, frame: int, body: str, dark: str, light: str, eye: str) -> None:
    _shadow(d)
    bob = 1 if frame != 0 else 0
    # Tail right.
    d.polygon([(24, 12 + bob), (30, 8 + bob), (26, 17 + bob)], fill=solid(dark))
    # Body.
    d.ellipse([7, 10 + bob, 26, 23 + bob], fill=solid(body))
    d.ellipse([9, 15 + bob, 24, 23 + bob], fill=shade(body, dark, 0.12))
    # Head left.
    d.ellipse([3, 10 + bob, 13, 21 + bob], fill=solid(body))
    d.polygon([(5, 12 + bob), (6, 6 + bob), (10, 12 + bob)], fill=solid(dark))
    _rect(d, 2, 16 + bob, 4, 2, solid(light))
    d.point((6, 14 + bob), fill=solid(eye))
    d.point((7, 14 + bob), fill=solid("ink"))
    # Legs.
    front = 8 if frame == 1 else 9
    back = 20 if frame == 2 else 19
    _rect(d, front, 21, 3, 8, solid(dark))
    _rect(d, back, 21, 3, 8, solid(dark))
    _rect(d, back + 1, 27, 4, 2, shade(dark, "ink", 0.3))
    _rect(d, front, 27, 4, 2, shade(dark, "ink", 0.3))


def _wisp(d, frame: int, direction: str, body: str, dark: str, light: str, eye: str) -> None:
    bob = (0, -2, -1)[frame]
    d.ellipse([11, 26, 21, 30], fill=solid("ink", 55))
    # Trail.
    for index in range(3):
        y = 20 + index * 3 + bob
        width = 3 - index
        d.ellipse([16 - width, y, 16 + width, y + 3], fill=shade(body, dark, 0.2 + index * 0.2))
    # Body.
    d.ellipse([9, 7 + bob, 23, 22 + bob], fill=shade(body, dark, 0.15))
    d.ellipse([11, 9 + bob, 21, 20 + bob], fill=solid(body))
    d.ellipse([13, 11 + bob, 19, 18 + bob], fill=solid(light))
    # Face.
    dx = -1 if direction == "left" else (1 if direction == "right" else 0)
    d.point((14 + dx, 14 + bob), fill=solid(eye))
    d.point((17 + dx, 14 + bob), fill=solid(eye))
    d.point((14 + dx, 15 + bob), fill=solid("ink"))
    d.point((17 + dx, 15 + bob), fill=solid("ink"))
    if frame == 1:
        d.point((7, 10 + bob), fill=solid(light))
    elif frame == 2:
        d.point((24, 12 + bob), fill=solid(light))


def _brambleling(d, frame: int, direction: str, body: str, dark: str, light: str, eye: str) -> None:
    _shadow(d)
    bob = 1 if frame != 0 else 0
    # Root mound.
    d.ellipse([5, 16 + bob, 27, 30 + bob], fill=shade(dark, "ink", 0.2))
    d.ellipse([7, 13 + bob, 25, 28 + bob], fill=solid(dark))
    d.ellipse([9, 15 + bob, 23, 26 + bob], fill=solid(body))
    # Leaf spikes.
    for x, y, tx, ty in ((8, 16, 3, 9), (13, 13, 11, 5), (20, 13, 23, 4), (24, 17, 29, 10)):
        d.polygon([(x, y + bob), (tx, ty + bob), (x + 3, y + 3 + bob)], fill=solid(light))
    # Face (always toward the viewer; plants are not subtle).
    d.point((13, 20 + bob), fill=solid(eye))
    d.point((17, 20 + bob), fill=solid(eye))
    d.point((13, 21 + bob), fill=solid("ink"))
    d.point((17, 21 + bob), fill=solid("ink"))
    d.line([(14, 24 + bob), (18, 24 + bob)], fill=solid("ink"))
    # Little arms.
    d.line([(9, 22 + bob), (6, 24 + bob)], fill=solid(dark))
    d.line([(22, 22 + bob), (25, 24 + bob)], fill=solid(dark))


def _warden(d, frame: int, direction: str, body: str, dark: str, light: str, eye: str) -> None:
    _shadow(d, 27)
    bob = 1 if frame != 0 else 0
    # Legs.
    _rect(d, 10, 23, 4, 8, solid(dark))
    _rect(d, 18, 23, 4, 8, solid(dark))
    # Torso.
    d.polygon([(8, 24 + bob), (9, 10 + bob), (23, 10 + bob), (24, 24 + bob)], fill=solid(dark))
    d.polygon([(10, 22 + bob), (11, 12 + bob), (21, 12 + bob), (22, 22 + bob)], fill=solid(body))
    # Shoulders and arms.
    d.ellipse([4, 10 + bob, 12, 18 + bob], fill=solid(dark))
    d.ellipse([20, 10 + bob, 28, 18 + bob], fill=solid(dark))
    d.line([(6, 16 + bob), (5, 25 + bob)], fill=solid(body))
    d.line([(26, 16 + bob), (27, 25 + bob)], fill=solid(body))
    # Horns.
    d.polygon([(10, 10 + bob), (7, 3 + bob), (13, 8 + bob)], fill=solid(light))
    d.polygon([(19, 8 + bob), (25, 3 + bob), (22, 10 + bob)], fill=solid(light))
    if direction != "up":
        dx = -1 if direction == "left" else (1 if direction == "right" else 0)
        d.rectangle([13 + dx, 15 + bob, 15 + dx, 17 + bob], fill=solid(eye))
        d.rectangle([17 + dx, 15 + bob, 19 + dx, 17 + bob], fill=solid(eye))
        d.point((14 + dx, 15 + bob), fill=solid("bone"))
        d.point((18 + dx, 15 + bob), fill=solid("bone"))
    # Vine cracks.
    d.line([(12, 19 + bob), (14, 21 + bob), (12, 23 + bob)], fill=shade(body, "ink", 0.35))


ENEMY_LOOKS: dict[str, tuple[str, str, str, str]] = {
    "wolf": ("stone", "slate", "mist", "ember"),
    "wisp": ("sea", "night", "ice", "bone"),
    "brambleling": ("moss", "fern", "leaf", "rose"),
    "warden": ("slate", "stone", "bark", "flame"),
}

ENEMY_PAINTERS = {
    "wolf": {
        "down": _wolf_down, "up": _wolf_up,
        "left": _wolf_side, "right": _wolf_side,
    },
    "wisp": _wisp,
    "brambleling": _brambleling,
    "warden": _warden,
}


def make_enemy_sheet(kind: str) -> Image.Image:
    body, dark, light, eye = ENEMY_LOOKS[kind]
    sheet = Image.new("RGBA", (TILE * 3, TILE * 4), (0, 0, 0, 0))
    order = ("down", "left", "right", "up")
    for row, direction in enumerate(order):
        for frame in range(3):
            img = new_tile()
            d = ImageDraw.Draw(img)
            painter = ENEMY_PAINTERS[kind]
            if isinstance(painter, dict):
                painter[direction](d, frame, body, dark, light, eye)
                if direction == "right":
                    img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            else:
                painter(d, frame, direction, body, dark, light, eye)
            sheet.paste(img, (frame * TILE, row * TILE))
    return sheet


# ------------------------------------------------------------------ build ----

def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    rows = (len(TILES) + COLUMNS - 1) // COLUMNS
    atlas = Image.new("RGBA", (COLUMNS * TILE, rows * TILE), (0, 0, 0, 0))
    names: dict[str, int] = {}

    for index, (name, painter) in enumerate(TILES):
        names[name] = index
        atlas.paste(painter(), ((index % COLUMNS) * TILE, (index // COLUMNS) * TILE))

    atlas.save(OUT_DIR / "atlas.png")
    (OUT_DIR / "atlas.json").write_text(
        json.dumps(
            {"tile": TILE, "columns": COLUMNS, "rows": rows, "tiles": names},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    for name, look in LOOKS.items():
        make_character_sheet(look).save(OUT_DIR / f"{name}.png")

    for kind in ENEMY_LOOKS:
        make_enemy_sheet(kind).save(OUT_DIR / f"{kind}.png")

    sheet_meta = {
        "frame": [TILE, TILE],
        "columns": 3,
        "rows": 4,
        "directions": ["down", "left", "right", "up"],
    }
    for name in LOOKS:
        (OUT_DIR / f"{name}.json").write_text(
            json.dumps(sheet_meta, indent=2) + "\n", encoding="utf-8"
        )
    for kind in ENEMY_LOOKS:
        (OUT_DIR / f"{kind}.json").write_text(
            json.dumps(sheet_meta, indent=2) + "\n", encoding="utf-8"
        )

    icon_sheet = Image.new("RGBA", (ICON * len(ICONS), ICON), (0, 0, 0, 0))
    icon_index: dict[str, int] = {}
    for index, (name, painter) in enumerate(ICONS):
        icon_index[name] = index
        icon_sheet.paste(painter(), (index * ICON, 0))
    icon_sheet.save(OUT_DIR / "icons.png")
    (OUT_DIR / "icons.json").write_text(
        json.dumps(
            {"size": ICON, "columns": len(ICONS), "rows": 1, "icons": icon_index},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    print(f"atlas: {len(TILES)} tiles, {COLUMNS}x{rows} grid -> {OUT_DIR / 'atlas.png'}")
    print(f"chars: {len(LOOKS)} sheets -> {', '.join(LOOKS)}")
    print(f"enemies: {len(ENEMY_LOOKS)} sheets -> {', '.join(ENEMY_LOOKS)}")
    print(f"icons: {len(ICONS)} instinct icons -> {OUT_DIR / 'icons.png'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
