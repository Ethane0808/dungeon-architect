"""English UI text with subpixel letter spacing at small sizes."""

from functools import lru_cache

import pygame


class EnglishFont:
    """Lay out a whole line at 4x so glyph advances round to quarter pixels."""

    _SCALE = 4

    def __init__(self, pixels):
        self._font = pygame.font.Font(pygame.font.get_default_font(), pixels * self._SCALE)
        # The HUD reuses most labels each frame. Treat cached surfaces as read-only.
        self.render = lru_cache(maxsize=128)(self._render)

    def get_height(self):
        return self._font.get_height() // self._SCALE

    def get_linesize(self):
        return (self._font.get_linesize() + self._SCALE - 1) // self._SCALE

    def size(self, text):
        width = self._font.size(text)[0]
        # Use a fixed line height so letters with descenders never resize a row.
        return (width + self._SCALE // 2) // self._SCALE, self.get_linesize()

    def _render(self, text, antialias, color, background=None):
        line = self._font.render(text, antialias, color, background)
        # SDL_ttf uses an indexed palette for text with a solid background.
        if line.get_bitsize() < 24:
            line = line.convert(32)
        return pygame.transform.smoothscale(line, self.size(text))
