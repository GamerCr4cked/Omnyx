"""Generate the placeholder atlas and the player sheet.

Everything is drawn from the game palette and saved as PNG. The game never runs
Pillow; this is a development tool.

    python tools/make_art.py
"""

from __future__ import annotations

import json
import random
import sys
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
    ("rock", t_rock),
    ("flower", t_flower),
    ("fence_h", t_fence_h),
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


def _ren_body(d: ImageDraw.ImageDraw, frame: int) -> None:
    """Shared robe, shoulders and feet for every facing."""
    boot_left = 25 if frame == 1 else 26
    boot_right = 26 if frame == 1 else 25
    _rect(d, 11, boot_left, 4, 3, shade("bark", "ink", 0.35))
    _rect(d, 17, boot_right, 4, 3, shade("bark", "ink", 0.35))
    d.point((11, boot_left), fill=solid("bark"))
    d.point((17, boot_right), fill=solid("bark"))

    spans = (
        (13, 11, 10), (14, 11, 10), (15, 10, 12), (16, 10, 12), (17, 10, 12),
        (18, 9, 14), (19, 9, 14), (20, 9, 14), (21, 9, 14),
        (22, 8, 16), (23, 8, 16), (24, 8, 16), (25, 7, 18),
    )
    _spans(d, spans, solid("sea"))
    for y, x, w in spans:
        d.point((x, y), fill=solid("night"))
        d.point((x + w - 1, y), fill=solid("night"))
    _rect(d, 13, 15, 6, 10, shade("sea", "night", 0.45))
    _rect(d, 10, 18, 12, 1, solid("gold"))
    _rect(d, 15, 18, 2, 1, solid("ember"))
    _rect(d, 7, 25, 18, 1, solid("gold"))
    _rect(d, 9, 12, 14, 3, shade("sea", "night", 0.2))
    _rect(d, 15, 13, 2, 2, solid("gold"))
    d.point((15, 13), fill=solid("honey"))


def _ren_down(frame: int) -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    d.ellipse([9, 27, 22, 31], fill=solid("ink", 70))
    _ren_body(d, frame)

    hood = (
        (1, 15, 2), (2, 14, 4), (3, 13, 6), (4, 12, 8), (5, 12, 8),
        (6, 11, 10), (7, 11, 10), (8, 11, 10), (9, 11, 10), (10, 11, 10),
        (11, 11, 10), (12, 12, 8), (13, 12, 8),
    )
    _spans(d, hood, solid("sea"))
    _rect(d, 11, 6, 1, 6, shade("sea", "night", 0.35))
    _rect(d, 20, 6, 1, 6, shade("sea", "night", 0.35))
    _rect(d, 12, 4, 8, 1, shade("sea", "mist", 0.2))

    face = (
        (6, 13, 6), (7, 12, 8), (8, 12, 8), (9, 12, 8),
        (10, 12, 8), (11, 13, 6), (12, 14, 4),
    )
    _spans(d, face, solid("skin"))
    _rect(d, 12, 5, 8, 1, solid("bark"))
    _rect(d, 12, 6, 2, 1, solid("bark"))
    _rect(d, 18, 6, 2, 1, solid("bark"))
    d.point((14, 8), fill=solid("ink"))
    d.point((17, 8), fill=solid("ink"))
    d.point((15, 10), fill=shade("skin", "skin_shade", 0.5))
    _rect(d, 15, 11, 2, 1, shade("skin_shade", "ink", 0.35))
    _rect(d, 14, 12, 4, 1, solid("skin_shade"))
    return img


def _ren_up(frame: int) -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    d.ellipse([9, 27, 22, 31], fill=solid("ink", 70))
    _ren_body(d, frame)

    hood = (
        (1, 15, 2), (2, 14, 4), (3, 13, 6), (4, 12, 8), (5, 12, 8),
        (6, 11, 10), (7, 11, 10), (8, 11, 10), (9, 11, 10), (10, 11, 10),
        (11, 11, 10), (12, 12, 8), (13, 12, 8),
    )
    _spans(d, hood, solid("sea"))
    _rect(d, 12, 4, 8, 1, shade("sea", "mist", 0.2))
    _rect(d, 15, 5, 2, 7, shade("sea", "night", 0.4))
    _rect(d, 11, 5, 1, 7, shade("sea", "night", 0.3))
    _rect(d, 20, 5, 1, 7, shade("sea", "night", 0.3))
    _rect(d, 12, 12, 8, 1, solid("gold"))
    _rect(d, 15, 12, 2, 1, solid("ember"))
    return img


def _ren_left(frame: int) -> Image.Image:
    img = new_tile()
    d = ImageDraw.Draw(img)
    d.ellipse([9, 27, 22, 31], fill=solid("ink", 70))

    front_boot = 25 if frame == 1 else 26
    back_boot = 26 if frame == 1 else 25
    _rect(d, 8, front_boot, 4, 3, shade("bark", "ink", 0.35))
    _rect(d, 16, back_boot, 4, 3, shade("bark", "ink", 0.35))

    spans = (
        (13, 12, 9), (14, 11, 11), (15, 11, 10), (16, 11, 10), (17, 11, 10),
        (18, 10, 12), (19, 10, 12), (20, 10, 12), (21, 10, 12), (22, 10, 12),
        (23, 9, 14), (24, 9, 14), (25, 9, 14),
    )
    _spans(d, spans, solid("sea"))
    for y, x, w in spans:
        d.point((x, y), fill=solid("night"))
        d.point((x + w - 1, y), fill=solid("night"))
    _rect(d, 9, 25, 14, 1, solid("gold"))
    _rect(d, 10, 18, 12, 1, solid("gold"))
    d.point((14, 18), fill=solid("ember"))
    _rect(d, 11, 12, 11, 3, shade("sea", "night", 0.2))
    _rect(d, 8, 16, 4, 5, shade("sea", "night", 0.05))
    _rect(d, 8, 20, 3, 2, solid("skin"))
    _rect(d, 8, 21, 3, 1, solid("skin_shade"))

    hood = (
        (1, 17, 2), (2, 16, 3), (3, 15, 5), (4, 14, 7), (5, 13, 8),
        (6, 12, 9), (7, 12, 9), (8, 12, 9), (9, 12, 9), (10, 12, 9),
        (11, 12, 9), (12, 13, 7), (13, 13, 7),
    )
    _spans(d, hood, solid("sea"))
    d.point((18, 4), fill=shade("sea", "mist", 0.25))
    _rect(d, 12, 5, 6, 1, shade("sea", "night", 0.35))

    face = (
        (6, 12, 4), (7, 11, 5), (8, 10, 6), (9, 10, 6),
        (10, 11, 5), (11, 12, 4),
    )
    _spans(d, face, solid("skin"))
    d.point((9, 9), fill=solid("skin"))
    _rect(d, 13, 5, 3, 1, solid("bark"))
    _rect(d, 12, 6, 3, 1, solid("bark"))
    d.point((11, 8), fill=solid("ink"))
    d.point((14, 10), fill=shade("skin_shade", "ink", 0.3))
    _rect(d, 12, 11, 2, 1, solid("skin_shade"))
    return img


def make_ren_sheet() -> Image.Image:
    sheet = Image.new("RGBA", (TILE * 3, TILE * 4), (0, 0, 0, 0))
    rows = (
        [_ren_down(0), _ren_down(1), _ren_down(2)],
        [_ren_left(0), _ren_left(1), _ren_left(2)],
        [
            _ren_left(0).transpose(Image.Transpose.FLIP_LEFT_RIGHT),
            _ren_left(1).transpose(Image.Transpose.FLIP_LEFT_RIGHT),
            _ren_left(2).transpose(Image.Transpose.FLIP_LEFT_RIGHT),
        ],
        [_ren_up(0), _ren_up(1), _ren_up(2)],
    )
    for row, frames in enumerate(rows):
        for column, frame in enumerate(frames):
            sheet.paste(frame, (column * TILE, row * TILE))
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

    sheet = make_ren_sheet()
    sheet.save(OUT_DIR / "ren.png")
    (OUT_DIR / "ren.json").write_text(
        json.dumps(
            {
                "frame": [TILE, TILE],
                "columns": 3,
                "rows": 4,
                "directions": ["down", "left", "right", "up"],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    print(f"atlas: {len(TILES)} tiles, {COLUMNS}x{rows} grid -> {OUT_DIR / 'atlas.png'}")
    print(f"ren:   3x4 frames -> {OUT_DIR / 'ren.png'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
