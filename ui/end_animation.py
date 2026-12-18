"""Time-based result effects, independent of the game and its random sequence."""

from math import cos, sin, tau
from random import Random

import pygame


END_ANIMATION_MS = 2200
END_PANEL_DELAY_MS = 1000
GOLD = (255, 210, 91)
RED = (255, 99, 108)


def end_panel_ready(outcome, elapsed_ms):
    """Give actual victory/defeat effects a moment before showing the dialog."""
    return outcome not in ("WON", "LOST") or elapsed_ms >= END_PANEL_DELAY_MS


class EndAnimation:
    def __init__(self, size):
        self.layer = pygame.Surface(size, pygame.SRCALPHA)
        # Decorative randomness must never consume the session's seeded RNG.
        rng = Random(24)
        self.particles = tuple((rng.random(), rng.random(), rng.uniform(18, 48),
                               rng.uniform(0, tau), rng.choice((2, 3, 4)))
                              for _ in range(64))
        self.badge = pygame.Surface((100, 100), pygame.SRCALPHA)

    def backdrop(self, surface, outcome, elapsed_ms, origin):
        """Let the final room radiate light or fade into falling ash."""
        if outcome not in ("WON", "LOST"):
            return
        layer = self.layer
        layer.fill((0, 0, 0, 0))
        width, height = layer.get_size()
        seconds = max(0, elapsed_ms) / 1000
        progress = min(1, max(0, elapsed_ms) / END_ANIMATION_MS)
        won = outcome == "WON"
        color = GOLD if won else RED
        # The room effect settles; slow particles continue around the result card.
        for index in range(3):
            age = progress * 1.6 - index * .18
            if 0 <= age < 1:
                radius = round(18 + (1 - (1 - age) ** 3) * 550)
                pygame.draw.circle(layer, (*color, round(150 * (1 - age))), origin,
                                   radius, 3 if won else 2)
        for x, y, speed, phase, size in self.particles:
            px = round(x * width + sin(seconds * .7 + phase) * 16)
            py = round((y * height + seconds * speed * (-1 if won else 1)) % height)
            alpha = round((95 + 80 * sin(seconds * 1.4 + phase) ** 2) * (.35 + .65 * progress))
            if won:
                pygame.draw.line(layer, (*GOLD, alpha), (px - size, py), (px + size, py))
                pygame.draw.line(layer, (255, 240, 185, alpha), (px, py - size), (px, py + size))
            else:
                pygame.draw.rect(layer, (160, 135, 149, alpha), (px, py, size, 2))
        if not won:
            # Darkness closes in without shaking the text or the controls.
            for inset in range(0, 100, 5):
                pygame.draw.rect(layer, (34, 6, 22, round((1 - inset / 100) * 55 * progress)),
                                 layer.get_rect().inflate(-inset * 2, -inset * 2), 5)
        surface.blit(layer, (0, 0))

    def emblem(self, surface, outcome, elapsed_ms, center, core):
        """An awakening core for victory; a lantern that gutters out for defeat."""
        if outcome not in ("WON", "LOST"):
            surface.blit(core, core.get_rect(center=center))
            return
        badge = self.badge
        badge.fill((0, 0, 0, 0))
        seconds = max(0, elapsed_ms) / 1000
        progress = min(1, max(0, elapsed_ms) / END_ANIMATION_MS)
        won = outcome == "WON"
        color = GOLD if won else RED
        strength = (.7 + .15 * sin(seconds * 2)) if won else (1 - progress) ** 2
        for radius in range(42, 8, -2):
            pygame.draw.circle(badge, (*color, round(65 * (1 - radius / 44) * strength)),
                               (50, 50), radius)
        # Segmented runes turn slowly around the emblem, then settle on defeat.
        angle = seconds * .25 if won else progress * .6
        for index in range(8):
            start = index * tau / 8 + angle
            pygame.draw.arc(badge, (*color, 160 if won else 65), (16, 16, 68, 68),
                            start, start + .42, 2)
        if won:
            size = round(40 + 12 * (1 - (1 - progress) ** 3) + sin(seconds * 2) * 2)
            art = pygame.transform.scale(core, (size, size))
            badge.blit(art, art.get_rect(center=(50, 50)))
            for index in range(4):
                angle = seconds * .65 + index * tau / 4
                point = (round(50 + cos(angle) * 27), round(50 + sin(angle) * 27))
                pygame.draw.circle(badge, (255, 240, 185), point, 2)
        else:
            pygame.draw.lines(badge, (168, 141, 126), False,
                              [(41, 37), (41, 28), (50, 24), (59, 28), (59, 37)], 3)
            pygame.draw.rect(badge, (87, 74, 81), (35, 36, 30, 36), border_radius=3)
            pygame.draw.rect(badge, (29, 25, 37), (40, 41, 20, 24))
            flame = max(0, (1 - progress * 1.5))
            if flame > 0:
                flicker = .8 + .2 * sin(seconds * 29)
                pygame.draw.ellipse(badge, (255, 184, 73, round(255 * flame)),
                                    (44, 45 + round(8 * (1 - flame)), 12, max(2, round(17 * flame * flicker))))
            pygame.draw.rect(badge, (176, 141, 112), (33, 36, 34, 5))
            pygame.draw.rect(badge, (129, 105, 100), (33, 69, 34, 5))
            pygame.draw.line(badge, (148, 117, 102), (49, 41), (49, 68), 2)
        surface.blit(badge, badge.get_rect(center=center))
