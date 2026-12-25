"""Chasms, falling masonry, warning cracks and the exit trail."""

from math import sin
from random import Random

import pygame


def _fissure(size, urgent):
    """Pixel-art fracture with a recessed lip, branching seams and a hot core."""
    art = pygame.Surface((42, 42), pygame.SRCALPHA)
    main = [(4, 36), (11, 29), (10, 25), (21, 20), (18, 15), (27, 12), (28, 8), (37, 3)]
    forks = [[(19, 21), (26, 23), (31, 21), (38, 25)],
             [(12, 24), (11, 18), (6, 15), (5, 10)],
             [(25, 23), (24, 29), (30, 35)]]
    if urgent:
        forks.extend([[(19, 15), (15, 9), (11, 8)], [(11, 29), (16, 32), (16, 39)]])
    for color, width in [((247, 81, 22, 35), 10), ((242, 83, 21, 70), 7),
                         ((13, 7, 20), 5), ((145, 43, 19), 3), ((255, 118, 28), 2)]:
        pygame.draw.lines(art, color, False, main[1:-1], width)
        pygame.draw.line(art, color, main[0], main[1], max(1, width // 2))
        pygame.draw.line(art, color, main[-2], main[-1], max(1, width // 2))
        for fork in forks:
            pygame.draw.lines(art, color, False, fork[:-1], max(1, width - 2))
            pygame.draw.line(art, color, fork[-2], fork[-1], max(1, width // 3))
    hot = (255, 249, 186) if urgent else (255, 202, 92)
    pygame.draw.lines(art, hot, False, main[1:-1])
    if urgent:
        pygame.draw.lines(art, hot, False, main[2:5], 2)
    for fork in forks:
        pygame.draw.lines(art, hot, False, fork[:3 if urgent else 2])
    for x, y in [(8, 22), (15, 13), (22, 27), (29, 15), (18, 26), (32, 9)]:
        pygame.draw.polygon(art, (32, 19, 24), [(x-1, y), (x+2, y-1), (x, y+2)])
        pygame.draw.line(art, (219, 110, 56), (x-1, y), (x+1, y-1))
        art.set_at((x+1, y+2), hot)
    return pygame.transform.scale(art, (size, size))


class CollapseEffects:
    def __init__(self, board_rect, cell_size):
        self.board = pygame.Rect(board_rect)
        self.cell_size = cell_size
        self.layer = pygame.Surface(self.board.size, pygame.SRCALPHA)
        self.cracks = {}
        for urgent in (False, True):
            crack = _fissure(cell_size, urgent)
            for turn in range(4):
                self.cracks[urgent, turn] = pygame.transform.rotate(crack, turn * 90)
        self.last_wave = None
        self.falling_since = {}
        self.settled_pits = {}
        self._pit_floor = None
        rng = Random("treasure-collapse-art")
        self.dust = tuple((rng.randrange(self.board.width), rng.randrange(self.board.height),
                           rng.uniform(13, 36), rng.uniform(0, 6.3)) for _ in range(40))

    def begin_frame(self, session, now_ms):
        wave = (session, session.collapse_number, session.last_collapse)
        if wave != self.last_wave:
            if self.last_wave is None or self.last_wave[0] is not session or self.last_wave[1] >= session.collapse_number:
                self.falling_since.clear()
            for pos in session.last_collapse:
                self.falling_since[pos] = now_ms
            self.last_wave = wave

    def sunken_floor(self, surface, floor, pos, now_ms):
        r, c = pos
        size = self.cell_size
        source = pygame.Rect(c * size, r * size, size, size)
        dest = source.move(self.board.topleft)
        began = self.falling_since.get(pos)
        t = 1 if began is None else min(1, max(0, (now_ms - began) / 380))
        if t == 1:
            if self._pit_floor is not floor:
                self.settled_pits.clear()
                self._pit_floor = floor
            cached = self.settled_pits.get(pos)
            if cached is not None:
                surface.blit(cached, dest)
                return
            pit = pygame.Surface((size, size))
            self._render_sunken_pit(pit, floor, r, c, source, pygame.Rect(0, 0, size, size), 1)
            self.settled_pits[pos] = pit
            surface.blit(pit, dest)
            return
        self._render_sunken_pit(surface, floor, r, c, source, dest, t)

    def _render_sunken_pit(self, surface, floor, r, c, source, dest, t):
        size = self.cell_size
        # Drop sections of the actual paving at different depths. Adjacent pits
        # share the board's texture coordinates rather than repeating a stamp.
        surface.fill((10, 12, 16), dest)
        edges = (0, size // 3 + (r % 3) * 2, 2 * size // 3 - (c % 3) * 2, size)
        for i, (left, right) in enumerate(zip(edges, edges[1:])):
            depth = 6 + (r * 7 + c * 11 + i * 9) % 15
            drop = round(depth * t * t)
            slab = pygame.Rect(source.x + left, source.y, right-left, size-drop)
            surface.blit(floor, (dest.x + left, dest.y + drop), slab)
        brightness = round(255 - 108 * t)
        surface.fill((brightness,) * 3, dest, special_flags=pygame.BLEND_RGB_MULT)
        # Split the paving into uneven ledges around a dark void.
        rng = Random(r * 97 + c)
        points = []
        for side in (-1, 1):
            xs = [0, 5, 9, 12, 18, 23, 29, 31, 37, 42]
            for x in xs if side < 0 else reversed(xs):
                depth = 10 if x in (0, 42) else rng.randrange(6, 16)
                points.append((dest.x + x * (size - 1) // 42, dest.centery + round(side * depth * t * size / 42)))
        if t > 0:
            pygame.draw.polygon(surface, (7, 7, 16), points)
            pygame.draw.lines(surface, (38, 37, 53), False, points[:10], 4)
            pygame.draw.lines(surface, (75, 68, 79), False, points[10:], 2)

    def draw(self, surface, session, now_ms):
        layer = self.layer
        layer.fill((0, 0, 0, 0))
        progress = min(1, session.collapse_progress)
        seconds = now_ms / 1000
        size = self.cell_size
        for (r, c), began in tuple(self.falling_since.items()):
            t = (now_ms - began) / 700
            if t >= 1:
                del self.falling_since[r, c]
                continue
            x, y = (c + .5) * size, (r + .5) * size
            for i in range(9):
                dx = ((i * 13) % 39 - 19) * (1 - .55*t)
                dy = ((i * 11) % 25 - 13) - 18*t + 32*t*t
                color = (168, 135, 103, round(255*(1-t)))
                pygame.draw.circle(layer, color, (round(x+dx), round(y+dy)), max(1, round((5-i%3)*(1-t))))
        urgent = session.escape_actions_used % 2 == 1
        for r, c in session.unstable:
            crack = self.cracks[urgent, (r * 3 + c) % 4]
            crack.set_alpha(round(226 + 29 * sin(seconds * (8 if urgent else 4))))
            layer.blit(crack, (c * size, r * size))
        route = session.escape_trail
        if route:
            for row, col in route[1:]:
                center = (col * size + size // 2, row * size + size // 2)
                pygame.draw.circle(layer, (12, 49, 66, 195), center, 6)
                pygame.draw.circle(layer, (109, 246, 211, 230), center, 4, 2)
        for row, tiles in enumerate(session.board):
            for col, tile in enumerate(tiles):
                if tile is None or tile.kind == "rubble":
                    continue
                threshold = ((row * 13 + col * 7) % 10) / 18
                if progress < threshold:
                    continue
                x, y = col * size, row * size
                opacity = round(45 + progress * 100)
                pygame.draw.lines(layer, (230, 182, 126, opacity), False,
                                  [(x + 10, y + 8), (x + 16, y + 15),
                                   (x + 13, y + 23), (x + 21, y + 28)], 1)
                pygame.draw.lines(layer, (23, 12, 10, opacity), False,
                                  [(x + size - 9, y + size - 10),
                                   (x + size - 17, y + size - 19),
                                   (x + size - 15, y + size - 27)], 2)
        for x, y, speed, phase in self.dust:
            px = round(x + sin(seconds * .7 + phase) * 6)
            py = round((y + seconds * speed) % self.board.height)
            pygame.draw.line(layer, (228, 201, 164, round(45 + progress * 95)), (px, py), (px, py + 3), 1)
        color = (245, 156, 91, round(35 + progress * 90))
        pygame.draw.rect(layer, color, layer.get_rect().inflate(-3, -3), 2, border_radius=5)
        surface.blit(layer, self.board)
