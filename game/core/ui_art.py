"""Small procedural pixel-art backdrops for the Omnyx desktop UI.

These are generated with pygame primitives so the platform has a coherent visual
identity without depending on remote images or adding large binary assets.
"""
from __future__ import annotations

import random
import pygame


def _lerp(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def make_library_backdrop(size: tuple[int, int] = (640, 360)) -> pygame.Surface:
    width, height = size
    surface = pygame.Surface(size)
    top, bottom = (10, 18, 31), (19, 34, 47)
    for y in range(height):
        colour = _lerp(top, bottom, y / max(1, height - 1))
        pygame.draw.line(surface, colour, (0, y), (width, y))

    glow = pygame.Surface(size, pygame.SRCALPHA)
    for radius in range(112, 0, -4):
        alpha = max(1, int(2 + (112 - radius) * 0.11))
        pygame.draw.circle(glow, (37, 172, 190, alpha), (530, 90), radius)
    for radius in range(78, 0, -4):
        alpha = max(1, int(1 + (78 - radius) * 0.10))
        pygame.draw.circle(glow, (91, 91, 170, alpha), (110, 320), radius)
    surface.blit(glow, (0, 0))

    grid = pygame.Surface(size, pygame.SRCALPHA)
    for x in range(136, width, 32):
        pygame.draw.line(grid, (112, 174, 190, 10), (x, 54), (x, height))
    for y in range(70, height, 32):
        pygame.draw.line(grid, (112, 174, 190, 8), (128, y), (width, y))
    surface.blit(grid, (0, 0))

    rng = random.Random(8241)
    for _ in range(52):
        x, y = rng.randrange(132, width), rng.randrange(58, 305)
        colour = rng.choice(((93, 177, 190), (78, 121, 150), (145, 159, 186)))
        surface.set_at((x, y), colour)
    pygame.draw.line(surface, (35, 73, 91), (0, height - 1), (width, height - 1))
    return surface


def make_world_cover(size: tuple[int, int] = (270, 156)) -> pygame.Surface:
    """A compact moonlit village illustration used when a world has no cover."""
    width, height = size
    image = pygame.Surface(size)
    sky_top, sky_bottom = (16, 27, 48), (57, 73, 91)
    for y in range(height):
        pygame.draw.line(image, _lerp(sky_top, sky_bottom, y / max(1, height - 1)), (0, y), (width, y))

    rng = random.Random(4927)
    for _ in range(34):
        x, y = rng.randrange(width), rng.randrange(5, 78)
        image.set_at((x, y), rng.choice(((168, 192, 202), (110, 157, 174), (211, 194, 153))))

    pygame.draw.circle(image, (220, 207, 169), (218, 34), 15)
    pygame.draw.circle(image, (247, 229, 188), (214, 30), 10)

    pygame.draw.polygon(image, (42, 62, 69), [(0, 96), (37, 59), (75, 92), (122, 48), (173, 95), (224, 63), (270, 96), (270, 156), (0, 156)])
    pygame.draw.polygon(image, (31, 51, 55), [(0, 117), (48, 86), (94, 117), (154, 78), (211, 119), (250, 91), (270, 110), (270, 156), (0, 156)])
    pygame.draw.rect(image, (26, 43, 43), (0, 119, width, 37))

    # Village roofs and warm windows.
    for x, y, w, h in ((34, 91, 38, 34), (94, 102, 31, 28), (190, 96, 43, 34)):
        pygame.draw.rect(image, (35, 34, 39), (x, y, w, h))
        pygame.draw.polygon(image, (66, 49, 47), [(x - 5, y + 2), (x + w // 2, y - 14), (x + w + 5, y + 2)])
        pygame.draw.line(image, (111, 77, 57), (x + 2, y + 3), (x + w - 2, y + 3), 1)
        pygame.draw.rect(image, (231, 166, 87), (x + w // 2 - 3, y + 12, 6, 8))
        image.set_at((x + w // 2 - 1, y + 14), (255, 220, 151))

    # Layered pines frame the scene.
    for x, base, scale in ((9, 145, 1), (78, 148, 1), (169, 151, 1), (254, 149, 1)):
        pygame.draw.rect(image, (40, 39, 36), (x - 1, base - 16, 3, 18))
        for tier in range(3):
            yy = base - 13 - tier * 8
            spread = 10 - tier * 2
            pygame.draw.polygon(image, (24 + tier * 4, 53 + tier * 3, 48 + tier * 2),
                                [(x, yy - 9), (x - spread, yy + 3), (x + spread, yy + 3)])
            pygame.draw.line(image, (74, 101, 79), (x, yy - 7), (x - 2, yy + 1), 1)

    # A soft foreground mist and a dark title-safe gradient.
    mist = pygame.Surface(size, pygame.SRCALPHA)
    pygame.draw.rect(mist, (130, 164, 165, 22), (0, 112, width, 22))
    pygame.draw.rect(mist, (7, 15, 25, 72), (0, 0, 122, height))
    image.blit(mist, (0, 0))
    pygame.draw.line(image, (117, 177, 184), (0, 0), (width - 1, 0), 1)
    pygame.draw.line(image, (117, 177, 184), (0, height - 1), (width - 1, height - 1), 1)
    return image
