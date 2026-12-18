"""Cached stonework, brass details and ground lighting for the ruin."""

from functools import lru_cache
from random import Random

import pygame


def dress_floor(pavement, cell_size):
    """Quiet deterministic variation; room exits remain the strongest shapes."""
    floor = pavement.copy()
    dressing = pygame.Surface(floor.get_size(), pygame.SRCALPHA)
    rng = Random("ruin-floor-dressing")
    for row in range(floor.get_height() // cell_size):
        for col in range(floor.get_width() // cell_size):
            rect = pygame.Rect(col * cell_size, row * cell_size, cell_size, cell_size)
            tint = ((92, 121, 143, 12), (5, 15, 24, 22), (68, 94, 100, 16))[(row * 2 + col) % 3]
            pygame.draw.rect(dressing, tint, rect)
            # Wear gathers at corners, leaving the center and thresholds open.
            for _ in range(9):
                x = rect.x + rng.choice((rng.randrange(4, 18), rng.randrange(cell_size - 18, cell_size - 4)))
                y = rect.y + rng.choice((rng.randrange(4, 18), rng.randrange(cell_size - 18, cell_size - 4)))
                pygame.draw.line(dressing, (108, 125, 113, rng.randrange(18, 36)),
                                 (x, y), (x + rng.randrange(2, 5), y))
            if (row + col) % 4 == 0:
                x, y = rect.x + 8, rect.y + cell_size - 12
                pygame.draw.lines(dressing, (4, 10, 17, 70), False,
                                  [(x, y), (x + 5, y - 3), (x + 9, y - 2), (x + 13, y - 7)])
    floor.blit(dressing, (0, 0))
    return floor


@lru_cache(maxsize=8)
def ground_shadow(size):
    shadow = pygame.Surface(size, pygame.SRCALPHA)
    for inset in range(size[1] // 2):
        bounds = shadow.get_rect().inflate(-inset * 4, -inset * 2)
        if bounds.width > 0 and bounds.height > 0:
            pygame.draw.ellipse(shadow, (3, 8, 14, 10 + inset * 14), bounds)
    return shadow


@lru_cache(maxsize=8)
def ground_glow(size, color):
    glow = pygame.Surface(size, pygame.SRCALPHA)
    for inset in range(0, min(size) // 2, 2):
        opacity = round(4 + 24 * inset / (min(size) // 2))
        pygame.draw.ellipse(glow, (*color, opacity), glow.get_rect().inflate(-inset * 2, -inset * 2))
    return glow


@lru_cache(maxsize=96)
def panel_slab(size, fill, edge, cut, highlight):
    """A reusable beveled slab with quiet grain and brass corner inlays."""
    slab = pygame.Surface(size, pygame.SRCALPHA)
    width, height = size
    right, bottom = width - 1, height - 1
    points = [(cut, 0), (right - cut, 0), (right, cut), (right, bottom - cut),
              (right - cut, bottom), (cut, bottom), (0, bottom - cut), (0, cut)]
    pygame.draw.polygon(slab, fill, points)
    grain = tuple(min(255, value + 5) for value in fill)
    for y in range(9, height - 5, 7):
        for x in range(12 + y % 13, width - 8, 29):
            pygame.draw.line(slab, grain, (x, y), (x + 2, y))
    pygame.draw.polygon(slab, edge, points, 1)
    shadow = tuple(value * 2 // 3 for value in fill)
    pygame.draw.lines(slab, shadow, False, [(cut, bottom - 1), (right - cut, bottom - 1),
                                          (right - 1, bottom - cut), (right - 1, cut)])
    pygame.draw.line(slab, highlight, (cut, 0), (right - cut, 0))
    if width >= 140 and height >= 42:
        for x in (cut + 3, right - cut - 3):
            pygame.draw.line(slab, (153, 125, 83), (x - 2, 4), (x + 2, 4))
            slab.set_at((x, 3), (210, 178, 119))
        pygame.draw.line(slab, shadow, (cut + 9, bottom - 4), (right - cut - 9, bottom - 4))
    return slab
