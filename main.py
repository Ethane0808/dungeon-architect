"""Open the Dungeon Architect lobby with a random or specified seed."""

import argparse
from pathlib import Path
from random import randrange

import pygame

from engine.expedition import ExpeditionSession
from ui.app import GameApp
from ui.screens import WINDOW_SIZE


def main(argv=None) -> None:
    """Importing this module never initializes pygame or opens a window."""
    parser = argparse.ArgumentParser(description="Dungeon Architect: unseal the vault, recover treasure and escape")
    parser.add_argument("--seed", type=int, help="replay a map and card sequence (default: random)")
    parser.add_argument("--fullscreen", action="store_true", help="start in fullscreen mode (F11 toggles it)")
    args = parser.parse_args(argv)
    session = ExpeditionSession(seed=randrange(1_000_000) if args.seed is None else args.seed)
    pygame.mixer.pre_init(44100, -16, 2, 1024)
    pygame.init()
    try:
        flags = pygame.FULLSCREEN if args.fullscreen else 0
        screen = pygame.display.set_mode((0, 0) if args.fullscreen else WINDOW_SIZE, flags)
        pygame.display.set_caption("Dungeon Architect")
        app = GameApp(session, fullscreen=args.fullscreen)
        preference = None
        try:
            preference = Path(pygame.system.get_pref_path("Dungeon Architect", "Dungeon Architect")) / "language.txt"
            if preference.read_text(encoding="utf-8").strip() == "zh-TW":
                app.renderer.toggle_language()
        except (OSError, UnicodeError, pygame.error):
            pass  # The game also runs without a writable preferences directory.
        if preference is not None:
            app.audio.load_preferences(preference.with_name("audio.json"))
            app.load_records(preference.with_name("records.json"))
        initial_language = app.renderer.language
        app.open_lobby()
        app.run(screen)
        app.audio.save_preferences()
        if preference and app.renderer.language != initial_language:
            try:
                preference.write_text(app.renderer.language, encoding="utf-8")
            except OSError:
                pass
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
