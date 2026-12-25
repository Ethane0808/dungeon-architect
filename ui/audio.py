"""Quiet, optional audio. Importing or constructing this module opens no device."""

import json
from pathlib import Path

import pygame


AUDIO_DIR = Path(__file__).resolve().parents[1] / "assets" / "audio"
MUSIC_VOLUME = .22
EFFECTS_VOLUME = .35

# Filename, gain, channel, minimum interval in milliseconds.
# UI, actions, discoveries and results use separate channels to avoid a pileup.
EFFECTS = {
    "click": ("click.ogg", .25, 0, 90),
    "select": ("select.ogg", .25, 0, 70),
    "rotate": ("rotate.ogg", .22, 0, 80),
    "build": ("build.ogg", .35, 1, 100),
    "step": ("step_1.ogg", .14, 1, 120),
    "step_alt": ("step_2.ogg", .14, 1, 120),
    "tool": ("tool.ogg", .23, 1, 120),
    "portal": ("portal.ogg", .22, 1, 180),
    "supply": ("supply.ogg", .20, 2, 150),
    "heal": ("heal.ogg", .32, 2, 150),
    "altar": ("altar.ogg", .30, 2, 200),
    "loop": ("loop.ogg", .30, 2, 180),
    "hurt": ("hurt.ogg", .24, 2, 180),
    "victory": ("victory.ogg", .50, 3, 300),
    "defeat": ("defeat.ogg", .32, 3, 300),
}


class AudioManager:
    def __init__(self, asset_dir=AUDIO_DIR):
        self.asset_dir = Path(asset_dir)
        self.music_enabled = True
        self.effects_enabled = True
        self.available = False
        self._started = False
        self._music_loaded = False
        self._focused = True
        self._sounds = {}
        self._channels = []
        self._last_played = {}
        self._step_index = 0
        self._preference_path = None
        self._preferences_dirty = False

    def start(self):
        if self._started:
            return self.available
        self._started = True
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=1024)
            if pygame.mixer.get_num_channels() < 4:
                pygame.mixer.set_num_channels(4)
            self._channels = [pygame.mixer.Channel(index) for index in range(4)]
        except pygame.error:
            return False  # The game also works on machines without an audio device.
        self.available = True
        for cue, (filename, gain, _, _) in EFFECTS.items():
            try:
                sound = pygame.mixer.Sound(str(self.asset_dir / "sfx" / filename))
                sound.set_volume(gain)
                self._sounds[cue] = sound
            except (OSError, pygame.error):
                continue
        for channel in self._channels:
            channel.set_volume(EFFECTS_VOLUME if self.effects_enabled else 0)
        try:
            pygame.mixer.music.load(str(self.asset_dir / "music" / "sunset_walk.ogg"))
            pygame.mixer.music.set_volume(MUSIC_VOLUME if self.music_enabled else 0)
            pygame.mixer.music.play(-1, fade_ms=1800)
            self._music_loaded = True
        except (OSError, pygame.error):
            pass
        self.set_focused(self._focused)
        return True

    def play(self, cue):
        if not (self.available and self.effects_enabled and self._focused):
            return False
        if cue not in EFFECTS:
            return False
        now = pygame.time.get_ticks()
        _, _, lane, interval = EFFECTS[cue]
        last = self._last_played.get(cue)
        if last is not None and 0 <= now - last < interval:
            return False
        selected = "step_alt" if cue == "step" and self._step_index % 2 else cue
        sound = self._sounds.get(selected)
        if sound is None:
            return False
        try:
            if lane == 3:
                self._channels[1].stop()
                self._channels[2].stop()
            self._channels[lane].play(sound)
        except pygame.error:
            return False
        self._last_played[cue] = now
        if cue == "step":
            self._step_index += 1  # Cosmetic variation never consumes the game RNG.
        return True

    def toggle_music(self):
        self.music_enabled = not self.music_enabled
        self._preferences_dirty = True
        if self._music_loaded:
            try:
                pygame.mixer.music.set_volume(MUSIC_VOLUME if self.music_enabled else 0)
            except pygame.error:
                pass

    def toggle_effects(self):
        self.effects_enabled = not self.effects_enabled
        self._preferences_dirty = True
        try:
            for channel in self._channels:
                channel.set_volume(EFFECTS_VOLUME if self.effects_enabled else 0)
                if not self.effects_enabled:
                    channel.stop()
        except pygame.error:
            pass

    def set_focused(self, focused):
        self._focused = focused
        if not self.available:
            return
        try:
            if self._music_loaded:
                if focused:
                    pygame.mixer.music.unpause()
                else:
                    pygame.mixer.music.pause()
            if not focused:
                for channel in self._channels:
                    channel.stop()
        except pygame.error:
            pass

    def stop_effects(self):
        try:
            for channel in self._channels:
                channel.stop()
        except pygame.error:
            pass
        self._last_played.clear()

    def load_preferences(self, path):
        self._preference_path = Path(path)
        try:
            settings = json.loads(self._preference_path.read_text(encoding="utf-8"))
            if not isinstance(settings, dict):
                return
            for key in ("music_enabled", "effects_enabled"):
                if type(settings.get(key)) is bool:
                    setattr(self, key, settings[key])
        except (OSError, UnicodeError, ValueError):
            pass

    def save_preferences(self):
        if self._preference_path is None or not self._preferences_dirty:
            return
        settings = {"music_enabled": self.music_enabled, "effects_enabled": self.effects_enabled}
        try:
            self._preference_path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
            self._preferences_dirty = False
        except OSError:
            pass

    def close(self):
        try:
            for channel in self._channels:
                channel.stop()
            if self._music_loaded:
                pygame.mixer.music.stop()
                pygame.mixer.music.unload()
        except pygame.error:
            pass
        self._sounds.clear()
        self._channels.clear()
        self._last_played.clear()
        self._music_loaded = False
        self._started = False
        self.available = False


def event_cue(notice):
    """Give one restrained cue to a committed event, including capped rewards."""
    if notice.category in ("altar", "treasure"):
        return "altar"
    if notice.icon == "barbed-cache" and notice.supplies_delta > 0:
        return "supply"
    if notice.hp_delta < 0 or (notice.supplies_delta < 0 and notice.category == "danger"):
        return "hurt"
    if notice.hp_delta > 0 or notice.category in ("spring", "medkit"):
        return "heal"
    if notice.loops_closed > 0:
        return "loop"
    if notice.supplies_delta > 0 or notice.category == "supply":
        return "supply"
    if notice.category in ("relic", "bell"):
        return "altar"
    if notice.category == "monster":
        return "tool"
    if notice.category in ("casino", "fog"):
        return "click"
    return None
