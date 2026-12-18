"""Bundled open audio, quiet playback, and cues from committed game actions."""

from copy import deepcopy
import hashlib
import json
from unittest.mock import Mock, patch

import pygame
import pytest

from engine.events import EventNotification
from engine.game import BuildSession
from engine.mvp import MvpSession
from engine.resources import Resources
from tests.test_mvp_ui import chain_level, remote_plan_app
from tests.test_ui import screen, key, click, select_legal
from ui.app import GameApp, display_viewport
from ui.audio import AUDIO_DIR, EFFECTS, MUSIC_VOLUME, AudioManager, event_cue
from ui.screens import MUSIC_RECT, SFX_RECT, WINDOW_SIZE, cell_rect


def test_audio_is_lazy_until_the_loop_starts(screen):
    with patch.object(pygame.mixer, "init") as init, \
         patch.object(pygame.mixer, "Sound") as sound, \
         patch.object(pygame.mixer.music, "load") as music:
        manager = AudioManager()
        assert not manager.play("click")
    init.assert_not_called()
    sound.assert_not_called()
    music.assert_not_called()


def test_bundled_audio_decodes_and_matches_cc0_source_records(screen):
    manifest = json.loads((AUDIO_DIR / "sources.json").read_text(encoding="utf-8"))
    for item in manifest["assets"]:
        path = AUDIO_DIR / item["path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"]
        assert item["license"] == "CC0-1.0" and item["author"] and item["source"].startswith("https://")
        sound = pygame.mixer.Sound(str(path))
        assert sound.get_length() > 0
        if item["path"].startswith("music/"):
            assert sound.get_length() > 60
    imported = {item["path"] for item in manifest["assets"]}
    assert {"sfx/" + effect[0] for effect in EFFECTS.values()} <= imported


def test_music_loops_once_and_toggles_independently_from_effects(screen):
    audio = AudioManager()
    try:
        with patch.object(pygame.mixer.music, "play", wraps=pygame.mixer.music.play) as play:
            assert audio.start() and audio.start()
        play.assert_called_once_with(-1, fade_ms=1800)
        assert pygame.mixer.music.get_busy()
        assert pygame.mixer.music.get_volume() == pytest.approx(MUSIC_VOLUME, abs=.01)
        assert set(audio._sounds) == set(EFFECTS)
        audio.toggle_music()
        assert pygame.mixer.music.get_volume() == 0
        assert audio.effects_enabled and audio.play("click")
        audio.toggle_effects()
        assert not audio.play("heal") and pygame.mixer.music.get_busy()
        audio.toggle_music()
        assert pygame.mixer.music.get_volume() > 0 and not audio.effects_enabled
    finally:
        audio.close()
    assert not pygame.mixer.music.get_busy()


def test_focus_pauses_audio_and_resumes_without_restarting_track(screen):
    audio = AudioManager()
    try:
        audio.start()
        with patch.object(pygame.mixer.music, "pause", wraps=pygame.mixer.music.pause) as pause, \
             patch.object(pygame.mixer.music, "unpause", wraps=pygame.mixer.music.unpause) as resume, \
             patch.object(pygame.mixer.music, "play") as restart:
            audio.set_focused(False)
            assert not audio.play("click")
            audio.set_focused(True)
            assert audio.play("click")
        pause.assert_called_once()
        resume.assert_called_once()
        restart.assert_not_called()
    finally:
        audio.close()


def test_missing_audio_device_is_nonfatal(screen):
    audio = AudioManager()
    with patch.object(pygame.mixer, "get_init", return_value=None), \
         patch.object(pygame.mixer, "init", side_effect=pygame.error("no audio device")):
        assert not audio.start()
    audio.toggle_music()
    audio.toggle_effects()
    audio.set_focused(False)
    assert not audio.play("build")
    audio.close()


def test_missing_assets_are_nonfatal(screen, tmp_path):
    audio = AudioManager(asset_dir=tmp_path)
    try:
        assert audio.start()
        assert not audio.play("build")
        assert not audio._music_loaded
    finally:
        audio.close()


def test_effects_are_throttled_and_footsteps_alternate_without_rng(screen, monkeypatch):
    audio = AudioManager()
    now = 0
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: now)
    try:
        audio.start()
        real_channels = audio._channels
        audio._channels = [Mock() for _ in real_channels]
        assert audio.play("click")
        assert not audio.play("click")
        assert audio._channels[0].play.call_count == 1
        assert audio.play("step")
        now = 50
        assert not audio.play("step")
        now = 150
        assert audio.play("step")
        calls = audio._channels[1].play.call_args_list
        assert calls[0].args[0] is not calls[1].args[0]
        now = 300
        assert audio.play("click")
        assert audio._channels[0].play.call_count == 2
        audio._channels = real_channels
    finally:
        audio.close()


@pytest.mark.parametrize("contents", ["broken", "[]", '{"music_enabled":"false","effects_enabled":0}'])
def test_bad_preferences_keep_safe_defaults(tmp_path, contents):
    path = tmp_path / "audio.json"
    path.write_text(contents, encoding="utf-8")
    audio = AudioManager()
    audio.load_preferences(path)
    assert audio.music_enabled and audio.effects_enabled


def test_preferences_round_trip_and_main_restores_them(screen, tmp_path, monkeypatch):
    import main

    monkeypatch.setattr(pygame.system, "get_pref_path", lambda *args: str(tmp_path))
    settings = []

    def visit(app, surface):
        settings.append((app.audio.music_enabled, app.audio.effects_enabled))
        key(app, pygame.K_F3)
        key(app, pygame.K_F4)

    monkeypatch.setattr(GameApp, "run", visit)
    main.main(["--seed", "159"])
    main.main(["--seed", "159"])
    assert settings == [(True, True), (False, False)]
    assert json.loads((tmp_path / "audio.json").read_text(encoding="utf-8")) == {
        "music_enabled": True, "effects_enabled": True}


@pytest.mark.parametrize("context", ["game", "lobby", "help", "entry", "terminal"])
def test_audio_keys_and_scaled_clicks_work_in_every_context_without_game_changes(screen, monkeypatch, context):
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: 1000)
    app = GameApp(MvpSession(seed=159))
    app.display_surface = pygame.Surface((1920, 1080))
    if context == "lobby":
        app.open_lobby()
    elif context == "help":
        app.help_open = True
    elif context == "entry":
        app.entry_started_at = 1000
    elif context == "terminal":
        app.session.status = "WON"
    before = deepcopy((app.session.board, app.session.resources, app.session.player_pos,
                       app.session.draw_result, app.session.rng.getstate(), app.session.status))
    key(app, pygame.K_F3)
    app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F3, repeat=True))
    key(app, pygame.K_F4)
    assert not app.audio.music_enabled and not app.audio.effects_enabled
    viewport = display_viewport(app.display_surface.get_size())
    for rect in (MUSIC_RECT, SFX_RECT):
        pos = (viewport.x + rect.centerx * viewport.w // WINDOW_SIZE[0],
               viewport.y + rect.centery * viewport.h // WINDOW_SIZE[1])
        click(app, pos)
    assert app.audio.music_enabled and app.audio.effects_enabled
    assert (app.session.board, app.session.resources, app.session.player_pos,
            app.session.draw_result, app.session.rng.getstate(), app.session.status) == before
    if context == "entry":
        assert app.entry_started_at == 1000
    app.renderer.toggle_language()
    app.draw(app.display_surface)


def test_build_audio_only_plays_for_a_committed_build(screen):
    app = GameApp(BuildSession(seed=42))
    app.audio.play = Mock()
    option = select_legal(app)
    app.audio.play.reset_mock()
    app.hovered_pos = option.pos
    app.draw(screen)
    click(app, cell_rect(app.session.player_pos).center)
    app.audio.play.assert_not_called()
    click(app, cell_rect(option.pos).center)
    assert [call.args[0] for call in app.audio.play.call_args_list].count("build") == 1
    calls = list(app.audio.play.call_args_list)
    before = app.session.build_turn, app.session.rng.getstate()
    for _ in range(3):
        app.draw(screen)
        click(app, cell_rect(option.pos).center)
    assert app.audio.play.call_args_list == calls
    assert (app.session.build_turn, app.session.rng.getstate()) == before


def test_navigation_plays_one_step_per_committed_move(screen):
    app, target = remote_plan_app(screen, distance=2)
    app.audio.play = Mock()
    assert app.set_plan(target)
    app.start_or_pause_auto_walk()
    tick = app.next_nav_step_ms
    app.advance_auto_walk(tick)
    app.advance_auto_walk(tick)
    app.draw(screen)
    assert [call.args[0] for call in app.audio.play.call_args_list].count("step") == 1


@pytest.mark.parametrize("won", [True, False])
def test_results_play_once_per_result_and_music_continues_between_scenes(screen, won):
    app = GameApp(MvpSession(seed=0, level=chain_level(),
                             resources=Resources(5 if won else 1, 5, 2, 5)))
    app.audio.play = Mock()
    try:
        with patch.object(pygame.mixer.music, "play", wraps=pygame.mixer.music.play) as music:
            app.audio.start()
            for _ in range(2):
                for _ in range(3 if won else 1):
                    key(app, pygame.K_RIGHT)
                for _ in range(3):
                    app.draw(screen)
                app.restart()
            app.open_lobby()
            app.enter_expedition()
        assert music.call_count == 1
        cue = "victory" if won else "defeat"
        assert [call.args[0] for call in app.audio.play.call_args_list].count(cue) == 2
    finally:
        app.audio.close()


@pytest.mark.parametrize("notice,cue", [
    (EventNotification((0, 0), "danger", "Trap", -1, 0), "hurt"),
    (EventNotification((0, 0), "medkit", "Heal", 1, -2), "heal"),
    (EventNotification((0, 0), "altar", "Altar", 0, 1), "altar"),
    (EventNotification((0, 0), "danger", "Chest", -1, 2, icon="barbed-cache"), "supply"),
    (EventNotification((0, 0), "construction", "Loop", 0, 1, loops_closed=1), "loop"),
    (EventNotification((0, 0), "neutral", "Quiet", 0, 0), None),
])
def test_event_cues_match_the_actual_outcome(notice, cue):
    assert event_cue(notice) == cue
