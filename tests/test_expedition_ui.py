"""Actual inputs, extraction feedback and pure visual effects in both languages."""

import json
from unittest.mock import Mock, patch

import pygame
import pytest

from engine.expedition import COLLAPSE_LOSS_REASON, ExpeditionSession
from engine.expedition_demo import DEFAULT_DEMO_PATH
from engine.mvp import GameStatus
from tests.test_expedition import chain_level, snapshot, take_treasure
from tests.test_mvp_ui import reveal_end_panel
from tests.test_ui import screen, key, click
from ui.app import GameApp, QUAKE_MS
from ui.collapse_art import CollapseEffects
from ui.end_animation import END_PANEL_DELAY_MS
from ui.locales import translate
from ui.screens import BOARD_RECT, CELL_SIZE, WINDOW_SIZE, cell_rect, needs_event_panel


def rendered_labels(app, surface):
    with patch.object(app.renderer, "text", wraps=app.renderer.text) as texts:
        app.draw(surface)
    return [app.renderer.t(call.args[1]) for call in texts.call_args_list]


def replay_inputs(app, actions):
    for action in actions:
        if action["action"] == "build":
            key(app, pygame.K_1 + action["card"] - 1)
            for _ in range(action["turns"]):
                key(app, pygame.K_r)
        click(app, cell_rect(tuple(action["pos"])).center)


def test_full_expedition_inputs_pick_up_then_escape_before_victory(screen, monkeypatch):
    app = GameApp(ExpeditionSession(seed=159))
    now = 1000
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: now)
    app.audio.play = Mock()
    actions = json.loads(DEFAULT_DEMO_PATH.read_text(encoding="utf-8"))["actions"]
    replay_inputs(app, actions[:22])
    game = app.session
    assert game.status == GameStatus.PLAYING and game.treasure_taken
    assert game.player_pos == game.level.core.pos and game.escape_actions_left == 9
    assert app.event_feedback.category == "treasure" and not needs_event_panel(app.event_feedback)
    labels = rendered_labels(app, screen)
    assert {"TAKEN", "EXIT A4", "Actions left: 9", "6 steps to exit"} <= set(labels)
    assert "Rebuild at C4" in labels
    assert "VICTORY" not in labels
    assert not any(call.args == ("victory",) for call in app.audio.play.call_args_list)
    assert any(call.args == ("altar",) for call in app.audio.play.call_args_list)
    assert not app.move((3, 5)) and game.escape_actions_left == 9
    now += QUAKE_MS - 1
    key(app, pygame.K_LEFT)
    assert game.player_pos == game.level.core.pos and game.escape_actions_left == 9
    for action in actions[22:]:
        now += QUAKE_MS + 1
        if action["action"] == "build":
            assert {"Card 1 for C4", "Rebuild C4 · Quiet"} <= set(rendered_labels(app, screen))
        replay_inputs(app, [action])
    assert game.status == GameStatus.WON and game.player_pos == game.level.start.pos
    assert game.escape_actions_left == 3
    assert "VICTORY" not in rendered_labels(app, screen)
    ready_at = app.end_started_at + END_PANEL_DELAY_MS
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: ready_at)
    labels = rendered_labels(app, screen)
    assert "VICTORY" in labels
    assert any("treasure is safe" in label for label in labels)
    assert sum(call.args == ("victory",) for call in app.audio.play.call_args_list) == 1


def test_rebuild_instructions_in_chinese(screen, monkeypatch):
    app = GameApp(ExpeditionSession(seed=159))
    app.renderer.toggle_language()
    now = 1000
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: now)
    actions = json.loads(DEFAULT_DEMO_PATH.read_text(encoding="utf-8"))["actions"]
    for action in actions[:25]:
        now += QUAKE_MS + 1
        replay_inputs(app, [action])
    assert {"用第 1 張補 C4", "在 C4 重建 · 平靜"} <= set(rendered_labels(app, screen))


@pytest.mark.parametrize("keyboard", [True, False])
def test_walk_into_unbuilt_pit_shows_damage(screen, keyboard):
    from tests.test_expedition import staged_escape

    game = staged_escape()
    app = GameApp(game)
    pit = (3, 2)
    game._collapse((pit,))
    game.selected_index = None
    source, hp = game.player_pos, game.resources.hp
    if keyboard:
        key(app, pygame.K_RIGHT)
    else:
        click(app, cell_rect(pit).center)
    assert game.resources.hp == hp - 1 and game.player_pos == source
    assert game.board[3][2] is None and pit in game.fallen
    assert app.message == game.current_event.message


def test_collapse_defeat_explains_timeout_with_hp_remaining(screen, monkeypatch):
    game = take_treasure(minimum_escape_actions=1, escape_margin=0)
    app = GameApp(game)
    now = pygame.time.get_ticks()
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: now)
    for keycode in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_LEFT):
        now += QUAKE_MS + 1
        key(app, keycode)
    assert game.status == GameStatus.LOST and game.resources.hp > 0
    reveal_end_panel(app, screen, monkeypatch)
    labels = rendered_labels(app, screen)
    assert "DEFEAT" in labels
    assert any("ruins collapsed" in label for label in labels)
    assert not any("Your HP reached zero" in label for label in labels)


def test_build_guidance_changes_with_selection_and_event_remains_after_flash(screen, monkeypatch):
    now = 1000
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: now)
    app = GameApp(ExpeditionSession(seed=159))
    with patch.object(app.renderer, "wrapped_text", wraps=app.renderer.wrapped_text) as body:
        app.draw(screen)
        assert any("toward an altar" in call.args[1] for call in body.call_args_list)
        key(app, pygame.K_2)
        key(app, pygame.K_r)
        body.reset_mock()
        app.draw(screen)
        assert any("green cell" in call.args[1] for call in body.call_args_list)
        click(app, cell_rect((3, 1)).center)
        now += 10_000
        body.reset_mock()
        app.draw(screen)
        assert app.event_feedback is None
        assert any(call.args[1] == app.session.current_event.message for call in body.call_args_list)


def test_waiting_help_audio_and_lobby_resume_are_free(screen, monkeypatch):
    game = take_treasure()
    app = GameApp(game)
    before = snapshot(game)
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: 1000)
    app.draw(screen)
    key(app, pygame.K_h)
    key(app, pygame.K_LEFT)  # Help blocks gameplay.
    key(app, pygame.K_h)
    key(app, pygame.K_F3)
    key(app, pygame.K_F4)
    key(app, pygame.K_F2)
    app.open_lobby()
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: 600_000)
    app.draw(screen)
    key(app, pygame.K_RETURN)
    assert app.session is game and not app.in_lobby
    key(app, pygame.K_RETURN)  # Dismiss the entry animation.
    for _ in range(3):
        app.draw(screen)
    assert snapshot(game) == before


def test_collapse_effects_animate_without_altering_world_or_rng(screen):
    game = take_treasure()
    before = snapshot(game)
    effects = CollapseEffects(BOARD_RECT, CELL_SIZE)
    frames = []
    for now in (0, 700):
        frame = pygame.Surface(WINDOW_SIZE)
        effects.draw(frame, game, now)
        frames.append(pygame.image.tobytes(frame, "RGB"))
    assert frames[0] != frames[1]
    assert snapshot(game) == before


@pytest.mark.parametrize("language", ["en", "zh-TW"])
def test_escape_hud_text_fits_left_panels_and_is_translated(screen, language):
    app = GameApp(take_treasure())
    if language == "zh-TW":
        app.renderer.toggle_language()
    with patch.object(app.renderer, "text", wraps=app.renderer.text) as texts:
        app.draw(screen)
    for call in texts.call_args_list:
        _, message, pos, *style = call.args
        if 30 <= pos[0] < 190 and 100 <= pos[1] < 525:
            font = style[1] if len(style) > 1 else app.renderer.font
            width, height = (font or app.renderer.font).size(app.renderer.t(message))
            assert pos[0] + width <= 195, (language, message, width)
            assert pos[1] + height <= 525
    if language == "zh-TW":
        for message in (COLLAPSE_LOSS_REASON, "Escape route", "TREASURE", "TAKEN",
                        "Follow the lit path. Watch the guard."):
            assert translate(message, language) != message


def test_endless_from_new_expedition_keeps_core_victory(screen):
    expedition = ExpeditionSession(seed=159, level=chain_level())
    app = GameApp(expedition)
    app.open_lobby()
    key(app, pygame.K_u)
    key(app, pygame.K_RETURN)
    for _ in range(3):
        key(app, pygame.K_RIGHT)
    assert app.session.status == GameStatus.WON
    assert not getattr(app.session, "treasure_mode", False)
    assert app.active_endless.can_advance
