"""Ambient magic for the active hall, confined to the illustration panel."""

from math import sin, tau

import pygame

from ui.scene_art import ground_glow


LOBBY_GATE_RECT = pygame.Rect(310, 302, 140, 180)
LOBBY_ART_RECT = pygame.Rect(142, 150, 480, 440)
CRYSTAL_CENTERS = (222, 538)


def _halo(size, color):
    halo = pygame.Surface((size, size), pygame.SRCALPHA)
    center = size // 2
    for radius in range(center, 0, -3):
        opacity = round(48 * (1 - radius / center) ** 1.5)
        pygame.draw.circle(halo, (*color, opacity), (center, center), radius)
    return halo


class LobbyEffects:
    def __init__(self, crystal):
        self.layer = pygame.Surface(LOBBY_ART_RECT.size, pygame.SRCALPHA)
        self.portal = pygame.Surface(LOBBY_GATE_RECT.size, pygame.SRCALPHA)
        self.portal_mask = self.portal.copy()
        opening = [(12, 34), (12, 16), (15, 11), (22, 7), (29, 11), (32, 16), (32, 34)]
        points = [(round(x * 140 / 44), round(y * 180 / 44)) for x, y in opening]
        pygame.draw.polygon(self.portal_mask, "white", points)
        self.portal_halo = _halo(250, (68, 235, 160))
        self.crystal_halo = _halo(174, (172, 118, 248))
        self.portal_pool = ground_glow((284, 76), (71, 231, 163)).copy()
        self.crystal_pool = ground_glow((142, 48), (174, 113, 248)).copy()
        art = pygame.transform.scale2x(crystal)
        self.crystal_mask = pygame.mask.from_surface(art).to_surface(
            setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0))
        self.crystal_mask.fill((0, 0, 0, 0), (0, 66, 88, 22))
        self.sheen = pygame.Surface((88, 88), pygame.SRCALPHA)

    @staticmethod
    def _local(point):
        return point[0] - LOBBY_ART_RECT.x, point[1] - LOBBY_ART_RECT.y

    def _blit_center(self, art, center):
        self.layer.blit(art, art.get_rect(center=self._local(center)))

    def draw(self, surface, now_ms):
        seconds = max(0, now_ms) / 1000
        layer = self.layer
        layer.fill((0, 0, 0, 0))
        pulse = .5 + .5 * sin(seconds * tau / 3.6)
        self.portal_halo.set_alpha(round(170 + 65 * pulse))
        self._blit_center(self.portal_halo, (380, 392))
        self.portal_pool.set_alpha(round(155 + 75 * pulse))
        self._blit_center(self.portal_pool, (380, 514))

        # All moving energy stays inside the carved portal's opening.
        portal = self.portal
        portal.fill((0, 0, 0, 0))
        pygame.draw.ellipse(portal, (31, 171, 116, 105), (39, 28, 62, 116))
        for index in range(6):
            age = (seconds * .32 + index / 6) % 1
            width, height = round(14 + 58 * age), round(24 + 108 * age)
            ring = pygame.Rect(0, 0, width, height)
            ring.center = (70 + round(sin(seconds + index) * 3), 91)
            angle = seconds * .6 + index * .8
            pygame.draw.arc(portal, (132, 255, 204, round(155 * (1 - age))), ring,
                            angle, angle + tau * .78, 2)
        for index in range(12):
            age = (seconds / 2.8 + index / 12) % 1
            x = round(70 + sin(age * tau + index * 1.7) * 23)
            y = round(142 - age * 113)
            opacity = round(220 * sin(age * tau / 2))
            pygame.draw.line(portal, (194, 255, 224, opacity), (x, y), (x, y + 4), 2)
        portal.blit(self.portal_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        layer.blit(portal, self._local(LOBBY_GATE_RECT.topleft))

        for index, x in enumerate(CRYSTAL_CENTERS):
            phase = seconds * tau / 3.2 + index * .8
            self.crystal_halo.set_alpha(round(170 + 65 * (.5 + .5 * sin(phase))))
            self._blit_center(self.crystal_halo, (x, 440))
            self.crystal_pool.set_alpha(round(175 + 45 * sin(phase)))
            self._blit_center(self.crystal_pool, (x, 486))
            sheen = self.sheen
            sheen.fill((0, 0, 0, 0))
            sweep = round((seconds / 3 + index * .35) % 1 * 132) - 28
            pygame.draw.polygon(sheen, (235, 214, 255, 115),
                                [(sweep - 10, 0), (sweep + 1, 0), (sweep + 33, 66), (sweep + 22, 66)])
            pygame.draw.polygon(sheen, (201, 163, 255, round(25 + 20 * sin(phase))),
                                [(44, 5), (52, 30), (44, 67), (36, 30)])
            sheen.blit(self.crystal_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            layer.blit(sheen, self._local((x - 44, 400)))
            for mote in range(9):
                age = (seconds / 3.6 + mote / 9 + index * .3) % 1
                px = x + round(sin(mote * 2.3 + age * 4) * (12 + age * 17))
                py = round(457 - age * 132)
                opacity = round(200 * sin(age * tau / 2))
                point = self._local((px, py))
                pygame.draw.circle(layer, (220, 185, 255, opacity), point, 1 + mote % 2)
            # A small moving spark carries the crystal's power toward the gate.
            path = []
            start = pygame.Vector2(x, 435)
            control = pygame.Vector2((x + 380) / 2, 350)
            end = pygame.Vector2(380, 399)
            for step in range(25):
                t = step / 24
                point = (1 - t) ** 2 * start + 2 * (1 - t) * t * control + t * t * end
                path.append(self._local(point))
            pygame.draw.lines(layer, (168, 140, 240, 40), False, path, 1)
            t = (seconds / 2.4 + index * .5) % 1
            spark = (1 - t) ** 2 * start + 2 * (1 - t) * t * control + t * t * end
            pygame.draw.circle(layer, (204, 239, 244, 180), self._local(spark), 2)

        sigil = pygame.Rect(0, 0, 220, 40)
        sigil.center = self._local((380, 522))
        for index in range(4):
            angle = seconds * .22 + index * tau / 4
            pygame.draw.arc(layer, (122, 239, 191, 105), sigil, angle, angle + .9, 2)
        surface.blit(layer, LOBBY_ART_RECT)
