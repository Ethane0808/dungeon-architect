"""Chasms, falling masonry, warning cracks and the exit trail."""

from math import sin
from random import Random

import pygame


class CollapseEffects:
    def __init__(self, board_rect, cell_size):
        self.board = pygame.Rect(board_rect)
        self.cell_size = cell_size
        self.layer = pygame.Surface(self.board.size, pygame.SRCALPHA)
        self.last_wave = None
        self.falling_since = {}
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
        for r, c in session.unstable:
            x, y = c * size, r * size
            color = (255, 146, 61, round(188 + 55*sin(seconds*5)))
            pygame.draw.lines(layer, color, False, [(x+9,y+15),(x+27,y+29),(x+24,y+39),
                                                    (x+45,y+43),(x+size-9,y+size-12)], 3)
            pygame.draw.lines(layer, color, False, [(x+27,y+29),(x+40,y+22),(x+44,y+10)], 2)
        route = session.escape_route
        if route:
            for row, col in route[1:]:
                center = (col * size + size // 2, row * size + size // 2)
                pygame.draw.circle(layer, (91, 231, 207, 100), center, 5, 1)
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
