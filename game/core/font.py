"""A 5x7 bitmap font, drawn from code. No TTF at runtime, no anti-aliasing.

Each glyph is seven rows of five bits (`1` = ink). Lowercase currently falls
back to uppercase; real lowercase glyphs land with the dialogue system in M1.

    font = Font(rgb("bone"), scale=1)
    font.draw(canvas, "HELLO", 10, 10)
    font.draw_centred(canvas, "OMNYX", 320, 40)
"""

from __future__ import annotations

import pygame

BASE_W = 5
BASE_H = 7
TRACKING = 1
LINE_GAP = 2

_SPACE = "00000 00000 00000 00000 00000 00000 00000"

GLYPHS: dict[str, str] = {
    " ": _SPACE,
    # --- digits ---------------------------------------------------------------
    "0": "01110 10001 10011 10101 11001 10001 01110",
    "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00010 00100 01000 11111",
    "3": "11111 00010 00100 00010 00001 10001 01110",
    "4": "00010 00110 01010 10010 11111 00010 00010",
    "5": "11111 10000 11110 00001 00001 10001 01110",
    "6": "00110 01000 10000 11110 10001 10001 01110",
    "7": "11111 00001 00010 00100 01000 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110",
    "9": "01110 10001 10001 01111 00001 00010 01100",
    # --- uppercase ------------------------------------------------------------
    "A": "01110 10001 10001 11111 10001 10001 10001",
    "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01110 10001 10000 10000 10000 10001 01110",
    "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111",
    "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01110 10001 10000 10111 10001 10001 01111",
    "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "01110 00100 00100 00100 00100 00100 01110",
    "J": "00111 00010 00010 00010 00010 10010 01100",
    "K": "10001 10010 10100 11000 10100 10010 10001",
    "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001",
    "N": "10001 11001 10101 10011 10001 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110",
    "P": "11110 10001 10001 11110 10000 10000 10000",
    "Q": "01110 10001 10001 10001 10101 10010 01101",
    "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110",
    "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110",
    "V": "10001 10001 10001 10001 10001 01010 00100",
    "W": "10001 10001 10001 10101 10101 11011 10001",
    "X": "10001 10001 01010 00100 01010 10001 10001",
    "Y": "10001 10001 01010 00100 00100 00100 00100",
    "Z": "11111 00001 00010 00100 01000 10000 11111",
    # --- punctuation ----------------------------------------------------------
    "!": "00100 00100 00100 00100 00100 00000 00100",
    '"': "01010 01010 00000 00000 00000 00000 00000",
    "#": "01010 01010 11111 01010 11111 01010 01010",
    "$": "00100 01111 10100 01110 00101 11110 00100",
    "%": "11001 11010 00010 00100 01000 01011 10011",
    "&": "01100 10010 10100 01000 10101 10010 01101",
    "'": "00100 00100 00000 00000 00000 00000 00000",
    "(": "00010 00100 01000 01000 01000 00100 00010",
    ")": "01000 00100 00010 00010 00010 00100 01000",
    "*": "00000 00100 10101 01110 10101 00100 00000",
    "+": "00000 00100 00100 11111 00100 00100 00000",
    ",": "00000 00000 00000 00000 00110 00100 01000",
    "-": "00000 00000 00000 11111 00000 00000 00000",
    ".": "00000 00000 00000 00000 00000 01100 01100",
    "/": "00001 00010 00010 00100 01000 01000 10000",
    ":": "00000 01100 01100 00000 01100 01100 00000",
    ";": "00000 01100 01100 00000 00110 00100 01000",
    "<": "00010 00100 01000 10000 01000 00100 00010",
    "=": "00000 00000 11111 00000 11111 00000 00000",
    ">": "01000 00100 00010 00001 00010 00100 01000",
    "?": "01110 10001 00001 00010 00100 00000 00100",
    "@": "01110 10001 10111 10101 10111 10000 01110",
    "\\": "10000 01000 01000 00100 00010 00010 00001",
    "^": "00100 01010 10001 00000 00000 00000 00000",
    "_": "00000 00000 00000 00000 00000 00000 11111",
    "`": "01000 00100 00000 00000 00000 00000 00000",
    "{": "00010 00100 00100 01000 00100 00100 00010",
    "|": "00100 00100 00100 00100 00100 00100 00100",
    "}": "01000 00100 00100 00010 00100 00100 01000",
    "~": "00000 00000 01001 10110 00000 00000 00000",
}

_MISSING = GLYPHS["?"]


class Font:
    """A single-colour bitmap font at one integer scale."""

    __slots__ = ("colour", "scale", "advance", "line_height", "_cache")

    def __init__(self, colour: tuple[int, int, int], scale: int = 1) -> None:
        self.colour = colour
        self.scale = max(1, int(scale))
        self.advance = (BASE_W + TRACKING) * self.scale
        self.line_height = (BASE_H + LINE_GAP) * self.scale
        self._cache: dict[str, pygame.Surface] = {}

    # -- glyph building --------------------------------------------------------
    def _glyph(self, ch: str) -> pygame.Surface:
        surface = self._cache.get(ch)
        if surface is not None:
            return surface

        pattern = GLYPHS.get(ch)
        if pattern is None:
            pattern = GLYPHS.get(ch.upper(), _MISSING)

        s = self.scale
        surface = pygame.Surface((BASE_W * s, BASE_H * s), pygame.SRCALPHA)
        for row, bits in enumerate(pattern.split()):
            for col, bit in enumerate(bits):
                if bit == "1":
                    surface.fill(
                        self.colour,
                        pygame.Rect(col * s, row * s, s, s),
                    )
        self._cache[ch] = surface
        return surface

    # -- measuring -------------------------------------------------------------
    def measure(self, text: str) -> tuple[int, int]:
        """Pixel size of a single line."""
        if not text:
            return (0, BASE_H * self.scale)
        width = len(text) * self.advance - TRACKING * self.scale
        return (width, BASE_H * self.scale)

    # -- drawing ---------------------------------------------------------------
    def draw(self, surface: pygame.Surface, text: str, x: int, y: int) -> int:
        """Draw left-aligned. Returns the x cursor after the last glyph."""
        cursor = x
        for ch in text:
            if ch != " ":
                surface.blit(self._glyph(ch), (cursor, y))
            cursor += self.advance
        return cursor

    def draw_centred(self, surface: pygame.Surface, text: str, cx: int, y: int) -> None:
        width, _ = self.measure(text)
        self.draw(surface, text, cx - width // 2, y)

    def draw_right(self, surface: pygame.Surface, text: str, right: int, y: int) -> None:
        width, _ = self.measure(text)
        self.draw(surface, text, right - width, y)
