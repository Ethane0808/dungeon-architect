"""Pixel art for the expedition hoard and the jewel carried on the return trip."""

from functools import lru_cache
from math import cos, sin, tau

import pygame


def _spectrum(hue):
    color = pygame.Color(0, 0, 0)
    color.hsva = (hue % 360, 70, 100, 100)
    return color


@lru_cache(maxsize=8)
def vault_grille(side, first_seal_lit):
    """Dressed stone piers around a bronze grille, oriented into the room."""
    gate = pygame.Surface((36, 15), pygame.SRCALPHA)
    iron, brass, edge = "#373441", "#b48a55", "#ebc78d"
    pygame.draw.rect(gate, (20, 16, 28, 110), (1, 9, 34, 5), border_radius=2)
    for x in (8, 13, 22, 27):
        pygame.draw.polygon(gate, iron, [(x-2,5),(x,1),(x+2,5),(x+1,12),(x-1,12)])
        pygame.draw.line(gate, brass, (x,3), (x,11))
    pygame.draw.rect(gate, "#56434a", (2,7,32,4))
    pygame.draw.line(gate, brass, (3,7), (32,7))
    for index, x in enumerate((1,29)):
        pier = [(x,4),(x+2,2),(x+5,2),(x+6,4),(x+6,12),(x,12)]
        pygame.draw.polygon(gate, "#575668", pier)
        pygame.draw.lines(gate, "#aaa2a2", False, pier[:4])
        pygame.draw.rect(gate, "#433942", (x,11,7,3))
        pygame.draw.line(gate, brass, (x,11), (x+6,11))
        rune = "#dfb3ff" if index == 0 and first_seal_lit else "#816291"
        pygame.draw.line(gate, rune, (x+3,5), (x+3,8), 2)
    pygame.draw.polygon(gate, iron, [(12,7),(18,1),(24,7),(18,14)])
    pygame.draw.lines(gate, brass, True, [(13,7),(18,2),(23,7),(18,13)])
    pygame.draw.polygon(gate, "#9067ad", [(15,7),(18,4),(21,7),(18,11)])
    pygame.draw.line(gate, edge, (16,6), (18,4))
    return pygame.transform.rotate(gate, -90 * side)


def _gem(surface, center, radius, hue):
    x, y = center
    r = radius
    crown = [(x - r, y - 1), (x - r // 2, y - r + 1),
             (x + r // 2, y - r + 1), (x + r, y - 1)]
    tip = (x, y + r)
    seam = (x - r // 3, y)
    base = _spectrum(hue)
    pygame.draw.polygon(surface, base, [*crown, tip])
    pygame.draw.polygon(surface, base.lerp("white", .57), [*crown[:3], seam])
    pygame.draw.polygon(surface, _spectrum(hue + 46).lerp("#232445", .32),
                        [seam, crown[-1], tip])
    pygame.draw.lines(surface, "#3b3047", True, [*crown, tip], 1)
    pygame.draw.line(surface, "#fff4df", crown[1], crown[2])


def _coin(surface, x, y):
    pygame.draw.ellipse(surface, "#764521", (x - 5, y - 2, 11, 7))
    pygame.draw.ellipse(surface, "#e8a739", (x - 5, y - 3, 11, 5))
    pygame.draw.line(surface, "#fff0a6", (x - 3, y - 2), (x + 2, y - 2))
    surface.set_at((x, y), "#bc7830")


@lru_cache(maxsize=3)
def _pile(unlocked, taken):
    art = pygame.Surface((60, 48), pygame.SRCALPHA)
    if taken:
        pygame.draw.ellipse(art, (37, 29, 36, 85), (10, 27, 40, 7))
        for x, y in ((17, 28), (35, 30), (43, 26)):
            _coin(art, x, y)
        return art
    pygame.draw.ellipse(art, (38, 26, 28, 155), (3, 23, 54, 15))
    for x, y, count in ((13, 25, 3), (25, 23, 5), (38, 22, 3), (47, 25, 2),
                        (17, 30, 3), (31, 31, 3), (42, 29, 2)):
        for level in range(count):
            _coin(art, x + level % 2, y - 2 * level)
    _gem(art, (29, 12), 8, 172)
    _gem(art, (13, 23), 5, 331)
    _gem(art, (42, 22), 6, 263)
    for x, y in ((7, 30), (23, 34), (48, 32)):
        _coin(art, x, y)
    if not unlocked:
        art.fill((153, 148, 169, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return art


def _glint(surface, x, y, size, color):
    pygame.draw.line(surface, color, (x - size, y), (x + size, y))
    pygame.draw.line(surface, color, (x, y - size), (x, y + size))
    if surface.get_clip().collidepoint(x, y):
        surface.set_at((x, y), "white")


def vault_treasure(surface, center, unlocked, taken, now_ms):
    pile = _pile(unlocked, taken)
    surface.blit(pile, pile.get_rect(center=center))
    if unlocked and not taken:
        for index, (dx, dy) in enumerate(((-16, 0), (-2, -15), (12, -5))):
            pulse = sin(now_ms / 290 + index * tau / 3)
            if pulse > .2:
                _glint(surface, center[0] + dx, center[1] + dy, round(1 + 2 * pulse), "#ffedab")


def pickup_effect(surface, center, age_ms):
    if not 0 <= age_ms < 950:
        return
    progress = age_ms / 950
    burst = pygame.Surface((84, 90), pygame.SRCALPHA)
    for index in range(10):
        angle = index * tau / 10
        spread = 7 + 26 * sin(progress * tau / 2)
        x = round(42 + cos(angle) * spread)
        y = round(52 + sin(angle) * spread * .43 - 28 * progress)
        if index % 2:
            _coin(burst, x, y)
        else:
            _gem(burst, (x, y), 4, index * 36 + progress * 70)
    burst.set_alpha(round(255 * (1 - progress ** 2)))
    surface.blit(burst, (center[0] - 42, center[1] - 52))


def carried_treasure(surface, center, now_ms):
    phase = now_ms / 3400 * tau
    x = center[0]
    y = center[1] - 27 + round(2 * sin(phase * 2))
    hue = now_ms * 360 / 3400
    aura = pygame.Surface((32, 32), pygame.SRCALPHA)
    for radius, alpha in ((15, 20), (12, 36), (9, 60)):
        pygame.draw.circle(aura, (*_spectrum(hue)[:3], alpha), (16, 16), radius)
    surface.blit(aura, (x - 16, y - 16))
    _gem(surface, (x, y), 7, hue)
    for index in range(3):
        angle = phase + index * tau / 3
        _glint(surface, x + round(11 * cos(angle)), y + round(6 * sin(angle)),
               1 + round(1 + sin(2 * angle)), _spectrum(hue + 75 * index))
