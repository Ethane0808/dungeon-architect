"""Tests for persistent records, lobby seed controls, dodge feedback, and render caching."""

from unittest.mock import patch

import pygame

from engine.events import EventNotification
from engine.expedition import ExpeditionSession
from engine.mvp import MvpSession
from engine.records import GameRecords, load_records, save_records
from tests.test_encounters import at_room
from tests.test_mvp_ui import chain_level, click, key, labels, reveal_end_panel, screen
from ui.app import GameApp
from ui.audio import event_cue
from ui.collapse_art import CollapseEffects
from ui.locales import ZH_TW, translate
from ui.screens import (
    BOARD_RECT, CELL_SIZE, ENDLESS_RECT, GUIDE_PAGES, SEED_DEMO_RECT, SEED_INPUT_RECT,
    SEED_RANDOM_RECT,
)


def test_records_round_trip_and_invalid_inputs_default_cleanly(tmp_path):
    missing = tmp_path / "records.json"
    assert load_records(missing) == GameRecords()

    missing.write_text("{broken json", encoding="utf-8")
    assert load_records(missing) == GameRecords()

    missing.write_text('{"expeditions_won": true, "best_escape_left": -3, "endless_best_floor": "x"}', encoding="utf-8")
    assert load_records(missing) == GameRecords()

    records = GameRecords()
    records, new_best = records.record_expedition_win(4)
    assert new_best and records.expeditions_won == 1 and records.best_escape_left == 4
    records, new_best = records.record_expedition_win(2)
    assert not new_best and records.expeditions_won == 2 and records.best_escape_left == 4
    records, new_floor = records.record_endless_progress(3)
    assert new_floor and records.endless_best_floor == 3
    records = records.record_tutorial_win()
    assert records.tutorial_completed

    assert save_records(missing, records)
    assert load_records(missing) == records


def test_lobby_seed_controls_custom_random_and_demo_159(screen):
    app = GameApp(ExpeditionSession(seed=42))
    app.open_lobby()
    app.draw(screen)

    # Clicking seed input lets the user type a seed, Esc cancels without exiting.
    click(app, SEED_INPUT_RECT.center)
    assert app.seed_editing and app.running
    key(app, pygame.K_7)
    key(app, pygame.K_ESCAPE)
    assert not app.seed_editing and app.running and app.session.seed == 42

    click(app, SEED_INPUT_RECT.center)
    for code in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_BACKSPACE, pygame.K_9):
        key(app, code)
    assert app.seed_draft == "129"
    key(app, pygame.K_RETURN)
    assert not app.seed_editing and app.in_lobby and app.session.seed == 129

    # Random button [S] and preset 159 both reset cleanly without lingering endless runs.
    key(app, pygame.K_u)
    assert app.active_endless is not None
    app.open_lobby()
    click(app, SEED_RANDOM_RECT.center)
    assert app.endless_run is None
    with patch("ui.app.randrange", return_value=777):
        key(app, pygame.K_s)
    assert app.session.seed == 777
    click(app, SEED_DEMO_RECT.center)
    assert app.session.seed == 159
    app.draw(screen)
    assert "Seed 159" in labels(app, screen)


def test_dodge_cancellation_informs_player_and_translates(screen):
    game = at_room("monster", supplies=0)
    app = GameApp(game)
    key(app, pygame.K_k)
    assert app.dodge_started is not None
    key(app, pygame.K_h)
    assert app.dodge_started is None and app.message == "Block cancelled. Press K when ready."
    assert translate(app.message, "zh-TW") != app.message

    key(app, pygame.K_h)
    key(app, pygame.K_k)
    assert app.dodge_started is not None
    app.handle_event(pygame.event.Event(pygame.WINDOWFOCUSLOST))
    assert app.dodge_started is None and app.message == "Block cancelled. Press K when ready."


def test_records_persist_across_wins_and_show_endless_next_floor_preview(screen, monkeypatch, tmp_path):
    rec_path = tmp_path / "records.json"
    app = GameApp(MvpSession(seed=159, level=chain_level()))
    app.load_records(rec_path)
    app.open_lobby()
    click(app, ENDLESS_RECT.center)
    for _ in range(3):
        key(app, pygame.K_RIGHT)
    reveal_end_panel(app, screen, monkeypatch)
    shown = labels(app, screen)
    assert "New best!" in shown
    assert any(line.startswith("Next floor 2:") for line in shown)
    assert load_records(rec_path).endless_best_floor == 1

    app.open_lobby()
    app.draw(screen)
    assert any("Endless best: F1" in line for line in labels(app, screen))


def test_expanded_audio_cues_and_guide_page_four_translations(screen):
    assert event_cue(EventNotification((0, 0), "monster", "Blocked", 0, 0)) == "tool"
    assert event_cue(EventNotification((0, 0), "casino", "No payout", 0, 0)) == "click"
    assert event_cue(EventNotification((0, 0), "fog", "Mist", 0, 0)) == "click"

    app = GameApp(ExpeditionSession(seed=159))
    app.renderer.toggle_language()
    for title, entries in GUIDE_PAGES:
        assert translate(title, "zh-TW") != title
        for heading, desc in entries:
            assert heading in ZH_TW and translate(desc, "zh-TW") != desc
    app.in_lobby = True
    app.help_open = True
    app.help_page = len(GUIDE_PAGES) - 1
    app.draw(screen)


def test_settled_pit_cache_matches_fresh_draw(screen):
    floor = pygame.Surface(BOARD_RECT.size)
    floor.fill((45, 58, 72))
    cached = CollapseEffects(BOARD_RECT, CELL_SIZE)
    fresh = CollapseEffects(BOARD_RECT, CELL_SIZE)
    surf_a = pygame.Surface((800, 800))
    surf_b = pygame.Surface((800, 800))
    cached.sunken_floor(surf_a, floor, (3, 2), 1000)
    cached.sunken_floor(surf_a, floor, (3, 2), 2000)
    fresh._render_sunken_pit(surf_b, floor, 3, 2, pygame.Rect(2 * CELL_SIZE, 3 * CELL_SIZE, CELL_SIZE, CELL_SIZE),
                             pygame.Rect(BOARD_RECT.left + 2 * CELL_SIZE, BOARD_RECT.top + 3 * CELL_SIZE, CELL_SIZE, CELL_SIZE), 1)
    assert pygame.image.tobytes(surf_a, "RGB") == pygame.image.tobytes(surf_b, "RGB")
